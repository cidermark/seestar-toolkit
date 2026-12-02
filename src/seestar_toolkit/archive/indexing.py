"""Derived, deterministic archive index generation."""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from seestar_toolkit.fits import FitsError, FitsInspection, inspect_fits

from .execution_models import ArchiveExecutionResult, ArchiveFileOutcome
from .index_models import ArchiveIndexOutcome, ArchiveIndexResult
from .planning_models import ArchivePlan, ObservationArchiveMetadata, PlannedArchiveObservation

_ESTABLISHED = frozenset(
    {
        ArchiveFileOutcome.COPIED,
        ArchiveFileOutcome.MOVED,
        ArchiveFileOutcome.SKIPPED_IDENTICAL,
    }
)
_FITS_SUFFIXES = frozenset({".fit", ".fits"})
_STACK_COUNT = re.compile(r"^stacked_(?P<count>\d+)_", re.IGNORECASE)
_MARKDOWN_SPECIAL = re.compile(r"([\\`*_[\]<>#|])")


@dataclass(frozen=True, slots=True)
class _IndexObservation:
    target: str
    archive_path: str
    location: str
    session_date: str
    observation_name: str
    telescope: str | None
    first_light: datetime | None
    last_light: datetime | None
    exposure: float | None
    filter_name: str | None
    light_count: int
    stack_filename: str | None
    reported_stack_count: int | None
    eq_mode: int | None
    latitude: float | None
    longitude: float | None


@dataclass(frozen=True, slots=True)
class IndexGenerationRequest:
    """Known index destinations and metadata, independent of archive execution."""

    archive_root: Path
    hierarchy_template: str
    index_paths: tuple[Path, ...]
    observation_metadata: dict[Path, ObservationArchiveMetadata]
    file_outcomes: dict[Path, ArchiveFileOutcome]
    observation_directories: tuple[Path, ...] | None = None
    observation_errors: dict[Path, str] = field(default_factory=dict)
    inspections: dict[Path, FitsInspection] = field(default_factory=dict)
    observation_files: dict[Path, tuple[Path, ...]] = field(default_factory=dict)
    dry_run: bool = False


class _HistoricalTargetLookup:
    """Recover one historical target from the generated root-index record format."""

    def __init__(self, index_path: Path) -> None:
        self._index_path = index_path
        self._content: str | None = None

    def target_for(self, archive_path: str) -> str:
        content = self._read(archive_path)
        if not content.startswith("# "):
            self._fail(archive_path, "index is malformed: missing archive heading")
        headings = tuple(re.finditer(r"^### Observation .+$", content, re.MULTILINE))
        if not headings:
            self._fail(archive_path, "index is malformed: no observation records")

        records: dict[str, list[str]] = {}
        for position, heading in enumerate(headings):
            end = headings[position + 1].start() if position + 1 < len(headings) else len(content)
            lines = content[heading.end() : end].splitlines()
            targets = [
                line.removeprefix("- Target: ") for line in lines if line.startswith("- Target: ")
            ]
            paths = [
                line.removeprefix("- Archive path: ")
                for line in lines
                if line.startswith("- Archive path: ")
            ]
            if len(paths) != 1 or len(targets) != 1 or not targets[0].strip():
                self._fail(archive_path, "index is malformed: incomplete observation record")
            records.setdefault(paths[0], []).append(targets[0])

        matches = records.get(archive_path, [])
        if not matches:
            self._fail(archive_path, "index has no exact matching record")
        unique_targets = set(matches)
        if len(matches) > 1:
            reason = (
                "index has ambiguous duplicate records"
                if len(unique_targets) == 1
                else "index has inconsistent targets for the same archive path"
            )
            self._fail(archive_path, reason)
        return matches[0]

    def _read(self, archive_path: str) -> str:
        if self._content is not None:
            return self._content
        try:
            if self._index_path.is_symlink():
                self._fail(archive_path, "index must not be a symbolic link")
            self._content = self._index_path.read_text()
        except FileNotFoundError:
            self._fail(archive_path, "archive-root INDEX.md is missing")
        except (OSError, UnicodeError) as error:
            self._fail(archive_path, f"archive-root INDEX.md is unreadable: {error}")
        return self._content

    @staticmethod
    def _fail(archive_path: str, reason: str) -> None:
        raise ValueError(f"Historical target recovery failed for {archive_path}: {reason}")


def planned_index_paths(plan: ArchivePlan) -> tuple[Path, ...]:
    """Return deterministic first-level index paths without I/O."""
    paths = {_index_directory(plan, observation) / "INDEX.md" for observation in plan.observations}
    return tuple(sorted(paths, key=lambda path: path.as_posix()))


def generate_archive_indexes(
    plan: ArchivePlan, execution: ArchiveExecutionResult
) -> tuple[ArchiveIndexResult, ...]:
    """Safely generate all target indexes represented by an executed plan."""
    return generate_indexes(
        IndexGenerationRequest(
            archive_root=plan.config.archive_root,
            hierarchy_template=plan.config.hierarchy_template,
            index_paths=planned_index_paths(plan),
            observation_metadata={
                item.observation_directory: item.metadata for item in plan.observations
            },
            file_outcomes={result.destination_path: result.outcome for result in execution.files},
        )
    )


def generate_indexes(request: IndexGenerationRequest) -> tuple[ArchiveIndexResult, ...]:
    """Generate known indexes using shared extraction, rendering and publication."""
    results = []
    for index_path in sorted(set(request.index_paths)):
        try:
            _require_safe_path(request.archive_root, index_path)
            if index_path.parent.parent != request.archive_root or index_path.name != "INDEX.md":
                raise ValueError("Index destination must be at the first hierarchy level")
            records, failures = _records_for_index(request, index_path, request.file_outcomes)
            if not records and not failures:
                continue
            first_token = request.hierarchy_template.split("/")[0]
            heading = index_path.parent.name
            if first_token == "{session_end_date}":
                heading = _display_date(heading)
            rendered = _render(
                records,
                archive_root_index=first_token != "{target}",
                heading=heading,
                failures=failures,
            )
            published = (
                _write_index(request.archive_root, index_path, rendered, dry_run=True)
                if request.dry_run
                else _write_index(request.archive_root, index_path, rendered)
            )
            published = replace(
                published,
                observations_indexed=len(records),
                observations_not_indexed=len(failures),
                published=not request.dry_run,
                content_outcome=published.outcome,
            )
            if failures:
                published = replace(
                    published,
                    outcome=ArchiveIndexOutcome.FAILED,
                    diagnostic="Observations not indexed: "
                    + "; ".join(f"{path}: {reason}" for path, reason in failures),
                )
            results.append(published)
        except (FitsError, OSError, ValueError) as error:
            results.append(
                ArchiveIndexResult(
                    index_path=index_path,
                    outcome=ArchiveIndexOutcome.FAILED,
                    diagnostic=f"Index generation failed: {error}",
                    filesystem_failure=isinstance(error, OSError),
                )
            )
    return tuple(results)


def _index_directory(plan: ArchivePlan, observation: PlannedArchiveObservation) -> Path:
    relative = observation.hierarchy_directory.relative_to(plan.config.archive_root)
    index_directory = plan.config.archive_root / relative.parts[0]
    _require_safe_path(plan.config.archive_root, index_directory / "INDEX.md")
    return index_directory


def _records_for_index(
    plan: IndexGenerationRequest,
    index_path: Path,
    current_outcomes: dict[Path, ArchiveFileOutcome],
) -> tuple[tuple[_IndexObservation, ...], tuple[tuple[str, str], ...]]:
    index_directory = index_path.parent
    if not index_directory.exists():
        return (), ()
    archive_root_index = plan.hierarchy_template.split("/")[0] != "{target}"
    recovery_path = index_path if index_path.exists() else plan.archive_root / "INDEX.md"
    historical_targets = _HistoricalTargetLookup(recovery_path) if archive_root_index else None
    records = []
    failures = []
    directories = plan.observation_directories
    if directories is None:
        directories = tuple(
            path
            for path in index_directory.rglob("observation_*")
            if path.is_dir()
            and not any(part.is_symlink() for part in (path, *path.parents))
            and ((path / "fits_images" / "lights").is_dir() or (path / "seestar_stacked").is_dir())
        )
    for observation_directory in sorted(directories):
        if not observation_directory.is_relative_to(index_directory):
            continue
        try:
            if observation_directory in plan.observation_errors:
                raise ValueError(plan.observation_errors[observation_directory])
            record = _record_from_directory(
                plan,
                index_directory,
                observation_directory,
                current_outcomes,
                historical_targets=historical_targets,
            )
        except (FitsError, OSError, ValueError) as error:
            failures.append(
                (observation_directory.relative_to(plan.archive_root).as_posix(), str(error))
            )
            continue
        if record is not None:
            records.append(record)
    return tuple(
        sorted(
            records,
            key=lambda item: (
                *((item.target.casefold(),) if archive_root_index else ()),
                item.location.casefold(),
                item.session_date,
                item.observation_name,
                *((item.archive_path,) if archive_root_index else ()),
            ),
        )
    ), tuple(failures)


def _record_from_directory(
    plan: IndexGenerationRequest,
    index_directory: Path,
    observation_directory: Path,
    current_outcomes: dict[Path, ArchiveFileOutcome],
    *,
    historical_targets: _HistoricalTargetLookup | None = None,
) -> _IndexObservation | None:
    hierarchy_directory = observation_directory.parent
    relative = hierarchy_directory.relative_to(plan.archive_root)
    tokens = plan.hierarchy_template.split("/")
    if len(relative.parts) != len(tokens):
        return None
    values = dict(zip(tokens, relative.parts, strict=True))
    expected_index_directory = plan.archive_root / relative.parts[0]
    if index_directory != expected_index_directory:
        return None
    archive_path = observation_directory.relative_to(plan.archive_root).as_posix()
    if historical_targets is not None and _has_current_collision(
        observation_directory, current_outcomes
    ):
        raise ValueError(
            f"Root index publication is unsafe for {archive_path}: "
            "a current archive collision prevents reliable record regeneration"
        )
    if observation_directory in plan.observation_files:
        files = plan.observation_files[observation_directory]
        light_paths = tuple(path for path in files if path.parent.name == "lights")
        stack_paths = tuple(path for path in files if path.parent.name == "seestar_stacked")
    else:
        light_paths = _established_fits(
            observation_directory / "fits_images" / "lights", current_outcomes
        )
        if plan.observation_directories is not None:
            light_paths = tuple(
                sorted(
                    set(
                        (
                            *light_paths,
                            *_established_fits(observation_directory / "lights", current_outcomes),
                        )
                    ),
                    key=lambda path: path.name.casefold(),
                )
            )
        stack_paths = _established_fits(observation_directory / "seestar_stacked", current_outcomes)
    if not light_paths and not stack_paths:
        if plan.observation_directories is not None:
            raise ValueError("Observation contains no usable FITS files")
        return None
    light_inspections = tuple(
        plan.inspections[path] if path in plan.inspections else inspect_fits(path)
        for path in light_paths
    )
    stack_path = stack_paths[0] if stack_paths else None
    stack_inspection = (
        (
            plan.inspections[stack_path]
            if stack_path in plan.inspections
            else inspect_fits(stack_path)
        )
        if stack_path
        else None
    )
    evidence = (*light_inspections, *((stack_inspection,) if stack_inspection else ()))
    first_light = _minimum(item.captured_at for item in light_inspections)
    last_light = _maximum(item.captured_at for item in light_inspections)
    planned = plan.observation_metadata.get(observation_directory)
    target = planned.logical_target if planned is not None else _fits_target(evidence)
    if target is None:
        target = values.get("{target}")
    if target is None:
        if historical_targets is None:
            target = "unknown"
        else:
            target = historical_targets.target_for(archive_path)
    return _IndexObservation(
        target=target,
        archive_path=archive_path,
        location=(
            values.get("{location}")
            or (planned.logical_location if planned is not None else "unknown")
        ),
        session_date=(
            values.get("{session_end_date}")
            or (planned.session_end_date if planned is not None else "unknown")
        ),
        observation_name=observation_directory.name,
        telescope=_first(item.telescope for item in evidence),
        first_light=first_light,
        last_light=last_light,
        exposure=_first(item.exposure_seconds for item in evidence),
        filter_name=_first(item.filter_name for item in evidence),
        light_count=len(light_paths),
        stack_filename=stack_path.name if stack_path else None,
        reported_stack_count=_reported_stack_count(stack_path),
        eq_mode=_first(item.eq_mode for item in evidence),
        latitude=_first(item.site_latitude for item in evidence),
        longitude=_first(item.site_longitude for item in evidence),
    )


def _has_current_collision(
    observation_directory: Path,
    current_outcomes: dict[Path, ArchiveFileOutcome],
) -> bool:
    return any(
        outcome is ArchiveFileOutcome.COLLISION
        and destination.is_relative_to(observation_directory)
        for destination, outcome in current_outcomes.items()
    )


def _fits_target(inspections) -> str | None:
    """Return the first usable target from ordered light-before-stack evidence."""
    for inspection in inspections:
        value = inspection.object_name
        if value is not None and value.strip():
            return value
    return None


def _established_fits(
    directory: Path, current_outcomes: dict[Path, ArchiveFileOutcome]
) -> tuple[Path, ...]:
    if not directory.is_dir() or any(part.is_symlink() for part in (directory, *directory.parents)):
        return ()
    return tuple(
        path
        for path in sorted(directory.iterdir(), key=lambda item: item.name.casefold())
        if path.is_file()
        and not path.is_symlink()
        and path.suffix.casefold() in _FITS_SUFFIXES
        and current_outcomes.get(path, ArchiveFileOutcome.SKIPPED_IDENTICAL) in _ESTABLISHED
    )


def _render(
    records: tuple[_IndexObservation, ...],
    *,
    archive_root_index: bool = False,
    heading: str,
    failures: tuple[tuple[str, str], ...] = (),
) -> str:
    lines = [f"# {_escape(heading)}", ""]
    current_group = None
    for record in records:
        group = (
            (record.target, record.location, record.session_date)
            if archive_root_index
            else (record.location, record.session_date)
        )
        if group != current_group:
            heading = (
                f"## {_escape(record.target)} — {_escape(record.location)} — "
                f"{_display_date(record.session_date)}"
                if archive_root_index
                else f"## {_escape(record.location)} — {_display_date(record.session_date)}"
            )
            lines.extend([heading, ""])
            current_group = group
        number = record.observation_name.removeprefix("observation_")
        details = [
            f"### Observation {_escape(number)}",
            "",
        ]
        if archive_root_index:
            details.append(f"- Target: {_value(record.target)}")
            details.append(f"- Archive path: {record.archive_path}")
        details.extend(
            [
                f"- Telescope: {_value(record.telescope)}",
                f"- First light: {_datetime(record.first_light)}",
                f"- Last light: {_datetime(record.last_light)}",
                f"- Exposure: {_exposure(record.exposure)}",
                f"- Filter: {_value(record.filter_name)}",
                f"- Light subs: {record.light_count}",
                f"- Seestar stack: {_value(record.stack_filename, missing='none')}",
                f"- Seestar stack count: {_value(record.reported_stack_count)}",
                f"- Capture mode: {_capture_mode(record.eq_mode)}",
                f"- GPS: {_gps(record.latitude, record.longitude)}",
                "",
            ]
        )
        lines.extend(details)
    if failures:
        lines.extend(["## Observations not indexed", ""])
        lines.extend(f"- {_escape(path)}: {_escape(reason)}" for path, reason in failures)
        lines.append("")
    return "\n".join(lines)


def _write_index(
    archive_root: Path, index_path: Path, content: str, *, dry_run: bool = False
) -> ArchiveIndexResult:
    _require_safe_path(archive_root, index_path)
    if index_path.is_symlink():
        raise OSError(f"Index path must not be a symlink: {index_path}")
    previous = index_path.read_text() if index_path.exists() else None
    if previous == content:
        return ArchiveIndexResult(index_path, ArchiveIndexOutcome.UNCHANGED)
    if not index_path.parent.is_dir():
        raise OSError(f"Index target directory does not exist: {index_path.parent}")
    outcome = ArchiveIndexOutcome.CREATED if previous is None else ArchiveIndexOutcome.UPDATED
    if dry_run:
        return ArchiveIndexResult(index_path, outcome)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".INDEX.md.", suffix=".tmp", dir=index_path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, index_path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return ArchiveIndexResult(index_path, outcome)


def _require_safe_path(archive_root: Path, path: Path) -> None:
    if not archive_root.is_absolute() or not path.is_absolute() or ".." in path.parts:
        raise OSError("Index path is not an absolute safe path")
    root_real = archive_root.resolve(strict=False)
    path_real = path.resolve(strict=False)
    if path_real == root_real:
        raise OSError("Index path must be beneath archive root")
    try:
        path_real.relative_to(root_real)
    except ValueError as error:
        raise OSError(f"Index path escapes archive root: {path}") from error


def _first(values):
    return next((value for value in values if value is not None), None)


def _minimum(values):
    present = tuple(value for value in values if value is not None)
    return min(present) if present else None


def _maximum(values):
    present = tuple(value for value in values if value is not None)
    return max(present) if present else None


def _reported_stack_count(path: Path | None) -> int | None:
    if path is None:
        return None
    match = _STACK_COUNT.match(path.name)
    return int(match.group("count")) if match else None


def _escape(value: object) -> str:
    return _MARKDOWN_SPECIAL.sub(r"\\\1", str(value).replace("\n", " ").replace("\r", " "))


def _value(value: object | None, *, missing: str = "unknown") -> str:
    return missing if value is None else str(value).replace("\n", " ").replace("\r", " ")


def _datetime(value: datetime | None) -> str:
    return "unknown" if value is None else value.isoformat(sep=" ", timespec="seconds")


def _exposure(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.1f} s"


def _capture_mode(value: int | None) -> str:
    return {0: "Alt-Az", 1: "Equatorial"}.get(value, "unknown")


def _gps(latitude: float | None, longitude: float | None) -> str:
    if latitude is None or longitude is None:
        return "unknown"
    return f"{latitude:.6f}, {longitude:.6f}"


def _display_date(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y%m%d").date().isoformat()
    except ValueError:
        return _escape(value)
