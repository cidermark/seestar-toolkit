"""Standalone archive index rebuilding without observation reconstruction or relocation.

Discovery and hierarchy validation finish before publication. Cleanup dependencies
are scoped to first-level indexes, so a failed branch cannot remove its old indexes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from itertools import permutations
from pathlib import Path

from seestar_toolkit.fits import FitsError, inspect_fits

from .config import ArchiveConfig
from .exceptions import ArchivePlanningConfigurationError
from .index_models import ArchiveIndexResult
from .indexing import (
    IndexGenerationRequest,
    _established_fits,
    _first,
    _fits_target,
    _HistoricalTargetLookup,
    _require_safe_path,
    generate_indexes,
)
from .planning import (
    _resolve_location,
    _template_tokens,
    canonical_telescope_component,
    normalize_archive_component,
    session_end_date,
)
from .planning_models import ObservationArchiveMetadata
from .recognition import _is_observation_name

_TOKENS = ("target", "location", "session_end_date", "telescope")
_TELESCOPE = re.compile(r"S50(?:_Pro)?_[0-9a-f]{8}", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class IndexRebuildFailure:
    """One discovery, hierarchy, observation, publication or cleanup diagnostic."""

    path: Path
    reason: str
    filesystem: bool = False


@dataclass(frozen=True, slots=True)
class IndexRebuildResult:
    """Reusable rebuild evidence; no CLI or global configuration is required."""

    archive_root: Path
    hierarchy_template: str | None
    observations_discovered: int = 0
    observations_indexed: int = 0
    observations_not_indexed: int = 0
    indexes: tuple[ArchiveIndexResult, ...] = ()
    removed_indexes: tuple[Path, ...] = ()
    failures: tuple[IndexRebuildFailure, ...] = ()
    dry_run: bool = False

    @property
    def filesystem_failures(self) -> int:
        """Number of reported failures caused by filesystem operations."""
        return sum(failure.filesystem for failure in self.failures)


@dataclass(slots=True)
class _Inventory:
    directories: list[Path]
    observations: list[Path]
    indexes: list[Path]
    failures: list[IndexRebuildFailure]


def rebuild_archive_indexes(
    archive_root: str | Path,
    *,
    hierarchy_template: str | None = None,
    config: ArchiveConfig | None = None,
    dry_run: bool = False,
) -> IndexRebuildResult:
    """Identify an existing archive and rebuild its indexes using current settings.

    ``hierarchy_template`` validates an explicit override when automatic inference
    is ambiguous. ``config.hierarchy`` never influences identification. Settings
    default to built-in values; callers may supply a loaded ``ArchiveConfig``.
    Failures are returned with paths, and independent first-level scopes continue.
    No observations or non-index files are modified, and links are ignored.
    With ``dry_run``, render and compare normally but only propose publication
    and removal. No write probes are made; write-time failures cannot be predicted.
    """
    root = Path(archive_root).absolute()
    settings = config if config is not None else ArchiveConfig()
    inventory = None
    read_failures = []
    try:
        if ".." in root.parts or any(p.is_symlink() for p in (root, *root.parents)):
            raise ValueError("Archive root must not traverse symbolic links or '..'")
        if not root.is_dir():
            raise ValueError("Archive root is not an existing directory")
        inventory = _discover(root)
        inspections, errors, evidence, selected, files, read_failures = _inspect_observations(
            inventory
        )
        tokens, observations = _identify(root, inventory, evidence, hierarchy_template)
    except (OSError, ValueError, ArchivePlanningConfigurationError) as error:
        discovery_failures = tuple(inventory.failures) if inventory is not None else ()
        return IndexRebuildResult(
            root,
            None,
            observations_discovered=len(inventory.observations) if inventory is not None else 0,
            observations_not_indexed=len(inventory.observations) if inventory is not None else 0,
            failures=(
                *discovery_failures,
                *read_failures,
                IndexRebuildFailure(root, str(error), isinstance(error, OSError)),
            ),
            dry_run=dry_run,
        )

    template = "/".join("{" + token + "}" for token in tokens)
    failures = [*inventory.failures, *read_failures]
    conforming = {
        path for path in inventory.directories if _conforms(path.relative_to(root).parts, tokens)
    }
    first_levels = {root / path.relative_to(root).parts[0] for path in conforming}
    metadata = {}
    # Recover all permitted historical targets before changing any index.
    for observation in observations:
        if observation in errors:
            continue
        try:
            metadata[observation] = _metadata(
                root, observation, tokens, selected[observation], settings, inventory.indexes
            )
        except ValueError as error:
            errors[observation] = str(error)

    results = []
    published = set()
    blocked = {
        first
        for first in first_levels
        if any(_overlaps(first, failure.path) for failure in inventory.failures)
    }
    for first in sorted(first_levels):
        if first in blocked:
            continue
        members = tuple(path for path in observations if path.is_relative_to(first))
        if not members:
            continue
        generated = generate_indexes(
            IndexGenerationRequest(
                archive_root=root,
                hierarchy_template=template,
                index_paths=(first / "INDEX.md",),
                observation_metadata=metadata,
                file_outcomes={},
                observation_directories=members,
                observation_errors=errors,
                inspections=inspections,
                observation_files=files,
                dry_run=dry_run,
            )
        )
        results.extend(generated)
        for result in generated:
            if result.published or (dry_run and result.content_outcome is not None):
                published.add(first)
            if result.diagnostic:
                failures.append(
                    IndexRebuildFailure(
                        result.index_path, result.diagnostic, result.filesystem_failure
                    )
                )

    removed = []
    for index in sorted(inventory.indexes):
        relative = index.parent.relative_to(root).parts
        if relative and index.parent not in conforming and index.parent not in observations:
            continue
        scope_observations = [p for p in observations if p.is_relative_to(index.parent)]
        if len(relative) == 1 and scope_observations:
            continue  # Correct destination already handled by shared publication.
        dependencies = {root / p.relative_to(root).parts[0] for p in scope_observations}
        if dependencies - published or any(
            _overlaps(index.parent, failure.path) for failure in inventory.failures
        ):
            continue
        # A legacy root index depends on every observation's replacement.
        try:
            _require_safe_path(root, index)
            if any(p.is_symlink() for p in (index, *index.parents)):
                continue
            if not dry_run:
                index.unlink()
            removed.append(index)
        except OSError as error:
            failures.append(IndexRebuildFailure(index, f"Index removal failed: {error}", True))

    return IndexRebuildResult(
        root,
        template,
        len(observations),
        sum(r.observations_indexed for r in results),
        len(observations) - sum(r.observations_indexed for r in results),
        tuple(results),
        tuple(removed),
        tuple(failures),
        dry_run,
    )


def _overlaps(first: Path, second: Path) -> bool:
    return first.is_relative_to(second) or second.is_relative_to(first)


def _discover(root: Path) -> _Inventory:
    inventory = _Inventory([], [], [], [])

    def visit(directory: Path, depth: int) -> None:
        try:
            children = sorted(directory.iterdir())
            for child in children:
                if child.is_symlink():
                    continue
                if child.name == "INDEX.md" and child.is_file():
                    inventory.indexes.append(child)
                elif child.is_dir():
                    if _is_observation_name(child.name):
                        inventory.observations.append(child)
                        markers = (
                            child / name
                            for name in ("fits_images", "lights", "seestar_stacked", "tiff_images")
                        )
                        if depth == 4 or any(p.is_symlink() or p.exists() for p in markers):
                            index = child / "INDEX.md"
                            if not index.is_symlink() and index.is_file():
                                inventory.indexes.append(index)
                            continue
                        # A hierarchy value can itself be named observation_NN.
                        # Without structural evidence, also explore it as hierarchy.
                    if depth < 4:
                        inventory.directories.append(child)
                        visit(child, depth + 1)
        except OSError as error:
            inventory.failures.append(
                IndexRebuildFailure(directory, f"Discovery failed: {error}", True)
            )

    visit(root, 0)
    return inventory


def _inspect_observations(inventory):
    inspections, errors, evidence, selected, files = {}, {}, {}, {}, {}
    read_failures = []
    for observation in inventory.observations:
        found = []
        primary = []
        try:
            lights = tuple(
                sorted(
                    set(
                        (
                            *_established_fits(observation / "fits_images/lights", {}),
                            *_established_fits(observation / "lights", {}),
                        )
                    ),
                    key=lambda p: p.name.casefold(),
                )
            )
            stacks = _established_fits(observation / "seestar_stacked", {})
            files[observation] = (*lights, *stacks)
            for path in files[observation]:
                try:
                    inspections[path] = inspect_fits(path)
                    found.append(inspections[path])
                    if path in lights or path == stacks[0]:
                        primary.append(inspections[path])
                except (FitsError, OSError, ValueError) as error:
                    errors[observation] = f"Cannot inspect {path.name}: {error}"
                    # The FITS reader wraps OS errors. Astropy also uses OSError
                    # for malformed FITS, without an errno; those are data failures.
                    cause = error.__cause__
                    if isinstance(error, OSError) or (
                        isinstance(cause, OSError) and cause.errno is not None
                    ):
                        read_failures.append(IndexRebuildFailure(path, str(error), True))
            if not lights and not stacks:
                errors[observation] = "Observation contains no usable FITS files"
        except OSError as error:
            # Incomplete enumeration is distinct from an identifiable damaged FITS.
            errors[observation] = f"Observation discovery failed: {error}"
            inventory.failures.append(IndexRebuildFailure(observation, errors[observation], True))
        evidence[observation] = tuple(found)
        selected[observation] = tuple(primary)
    return inspections, errors, evidence, selected, files, read_failures


def _conforms(parts: tuple[str, ...], tokens: tuple[str, ...]) -> bool:
    if not parts or len(parts) > len(tokens):
        return False
    for part, token in zip(parts, tokens, strict=False):
        if normalize_archive_component(part) != part:
            return False
        if token == "session_end_date":
            try:
                if len(part) != 8 or not part.isdecimal():
                    return False
                datetime.strptime(part, "%Y%m%d")
            except ValueError:
                return False
        if token == "telescope" and part != "unidentified" and not _TELESCOPE.fullmatch(part):
            return False
    return True


def _matches(root, observation, tokens, evidence):
    parts = observation.parent.relative_to(root).parts
    if len(parts) != len(tokens) or not _conforms(parts, tokens):
        return None
    score = 0
    target = _fits_target(evidence)
    telescopes = {canonical_telescope_component(i.telescope) for i in evidence}
    telescopes.discard("unidentified")
    dates = {
        session_end_date(i.captured_at, policy)
        for i in evidence
        if i.captured_at is not None
        for policy in ("start", "end")
    }
    for token, part in zip(tokens, parts, strict=True):
        choices = {
            "target": {normalize_archive_component(target)} if target else set(),
            "telescope": telescopes,
            "session_end_date": dates,
        }.get(token, set())
        if choices:
            if part.casefold() not in {value.casefold() for value in choices}:
                return None
            score += 1
    return score


def _identify(root, inventory, evidence, explicit):
    candidates = (
        (tuple(_template_tokens(explicit)),)
        if explicit is not None
        else tuple(p for n in range(1, 5) for p in permutations(_TOKENS, n))
    )
    matches = []
    for tokens in candidates:
        observations, score = [], 0
        for observation in inventory.observations:
            weight = _matches(root, observation, tokens, evidence[observation])
            if weight is not None:
                observations.append(observation)
                score += weight
        if observations:
            matches.append(((len(observations), score), tokens, tuple(observations)))
        elif (
            explicit is not None
            and not any(
                len(p.parent.relative_to(root).parts) == len(tokens)
                and _conforms(p.parent.relative_to(root).parts, tokens)
                for p in inventory.observations
            )
            and any(
                len(p.relative_to(root).parts) == len(tokens)
                and _conforms(p.relative_to(root).parts, tokens)
                for p in inventory.directories
            )
        ):
            matches.append(((0, 0), tokens, ()))
    if not matches:
        raise ValueError("Archive hierarchy cannot be identified or explicit hierarchy is invalid")
    best = max(item[0] for item in matches)
    selected = [item for item in matches if item[0] == best]
    if len(selected) != 1:
        raise ValueError("Archive hierarchy is ambiguous; supply an explicit hierarchy_template")
    tokens = selected[0][1]
    # Metadata helped identify the hierarchy; it must never make an existing
    # structurally conforming observation look like an empty cleanup scope.
    observations = tuple(
        p
        for p in inventory.observations
        if len(p.parent.relative_to(root).parts) == len(tokens)
        and _conforms(p.parent.relative_to(root).parts, tokens)
    )
    return tokens, observations


def _metadata(root, observation, tokens, evidence, config, indexes):
    values = dict(zip(tokens, observation.parent.relative_to(root).parts, strict=True))
    target = values.get("target") or _fits_target(evidence)
    if target is None:
        archive_path = observation.relative_to(root).as_posix()
        recovered = set()
        for index in indexes:
            if observation.is_relative_to(index.parent):
                try:
                    recovered.add(_HistoricalTargetLookup(index).target_for(archive_path))
                except ValueError:
                    continue
        if len(recovered) != 1:
            raise ValueError(
                f"Historical target recovery failed for {archive_path}: "
                "no unambiguous exact observation path match"
            )
        target = recovered.pop()
    latitude = _first(i.site_latitude for i in evidence)
    longitude = _first(i.site_longitude for i in evidence)
    location = values.get("location") or _resolve_location(
        explicit=None,
        latitude=latitude,
        longitude=longitude,
        saved_locations=config.saved_locations,
    )
    capture = _first(i.captured_at for i in evidence)
    date = values.get("session_end_date") or (
        session_end_date(capture, config.observation_date_policy) if capture else "unknown"
    )
    return ObservationArchiveMetadata(
        target,
        normalize_archive_component(target),
        location,
        normalize_archive_component(location),
        latitude,
        longitude,
        date,
        _first(i.telescope for i in evidence),
        (),
    )
