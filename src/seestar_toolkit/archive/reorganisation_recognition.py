"""Strict existing-archive recognition for reorganisation, separate from ingestion."""

from __future__ import annotations

import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from seestar_toolkit.fits import FitsError, FitsInspection, inspect_fits

from .config import ArchiveConfig
from .index_rebuilding import _conforms, _identify, _Inventory, _matches, _metadata
from .indexing import _first
from .models import DiscoveryClassification, SeestarDiscoveryItem, SourceDirectoryContext
from .planning import (
    _resolve_location,
    _template_tokens,
    canonical_telescope_component,
    normalize_archive_component,
    session_end_date,
)
from .recognition import _is_observation_name
from .reconstruction import _timestamp_evidence
from .reorganisation_inventory import inventory_observation, original_key, require_plain_path
from .reorganisation_models import ObservationInventory, ReorganisationFailure


def _inventory_stamp(path: Path) -> tuple | None:
    """Rejection evidence only: never establishes current content identity.

    Include the entire namespace (without following links) and ancestor identity
    so additions, removals, replacement and observed mutations prevent reuse.
    Failure to acquire this optional guard falls back to normal inventorying.
    Access times are excluded because our own reads can change them.
    """
    entries = []

    def record(entry: Path) -> int:
        info = entry.lstat()
        entries.append(
            (
                entry,
                info.st_dev,
                info.st_ino,
                info.st_mode,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )
        )
        return info.st_mode

    def visit(entry: Path) -> None:
        if stat.S_ISDIR(record(entry)):
            for child in sorted(entry.iterdir()):
                visit(child)

    try:
        require_plain_path(path)
        for parent in reversed(path.parents):
            record(parent)
        if not stat.S_ISDIR(path.lstat().st_mode):
            return None
        visit(path)
    except (OSError, ValueError):
        return None
    return tuple(entries)


class _RecognitionContext:
    """Successful immutable inventories owned by one synchronous source call.

    Matching guards permit reuse of the *same analytical snapshot*, not a new
    claim that filesystem content is current. Mandatory content verification is
    still performed by inventory_observation on every acquisition. No candidate
    decisions or FITS inspections are shared. Nothing escapes into revalidation
    or recovery; the owner clears this context on both return and exception.
    """

    def __init__(self) -> None:
        self._inventories: dict[Path, tuple[tuple, ObservationInventory]] = {}

    def inventory(self, path: Path) -> ObservationInventory:
        # Do not resolve: aliases and different lexical paths cannot share evidence.
        if not path.is_absolute():
            return inventory_observation(path)
        before = _inventory_stamp(path)
        previous = self._inventories.pop(path, None)
        if before is not None and previous is not None and previous[0] == before:
            self._inventories[path] = previous
            return previous[1]
        inventory = inventory_observation(path)
        if not inventory.failures and before is not None and before == _inventory_stamp(path):
            self._inventories[path] = (before, inventory)
        return inventory

    def clear(self) -> None:
        self._inventories.clear()


def is_observation_name(name: str) -> bool:
    """Use the shared archive observation-name rules, including copy markers."""
    return _is_observation_name(name)


@dataclass(frozen=True, slots=True)
class RecognisedObservation:
    path: Path
    inventory: ObservationInventory
    evidence: tuple[FitsInspection, ...]
    hierarchy_evidence: tuple[FitsInspection, ...]
    captured_at: datetime | None
    failures: tuple[ReorganisationFailure, ...]


@dataclass(frozen=True, slots=True)
class RecognisedArchive:
    root: Path
    tokens: tuple[str, ...]
    observations: tuple[RecognisedObservation, ...]
    indexes: tuple[Path, ...]

    @property
    def hierarchy(self) -> str:
        return "/".join("{" + token + "}" for token in self.tokens)


def discover_archive(
    root: Path,
    observation_depth: int | None = None,
) -> tuple[list[Path], list[Path], list[Path]]:
    """Exhaustive hierarchy scan; observation contents belong solely to their owner.

    Unlike index cleanup, a nested or incompatible observation cannot be ignored.
    No symlink is followed, including dangling links used as hierarchy entries.
    """
    require_plain_path(root)
    directories, observations, indexes = [], [], []

    def visit(directory: Path, depth: int) -> None:
        markers = False
        if is_observation_name(directory.name):
            for name in ("fits_images", "lights", "seestar_stacked", "tiff_images"):
                try:
                    (directory / name).lstat()
                except FileNotFoundError:
                    continue
                markers = True
                break
        if is_observation_name(directory.name) and (
            observation_depth is None or depth >= observation_depth or markers
        ):
            observations.append(directory)
            return
        for child in sorted(directory.iterdir()):
            mode = child.lstat().st_mode
            if stat.S_ISLNK(mode):
                if is_observation_name(child.name):
                    raise ValueError(f"Symbolic link cannot establish an observation: {child}")
                continue
            if stat.S_ISDIR(mode):
                directories.append(child)
                visit(child, depth + 1)
            elif child.name == "INDEX.md" and stat.S_ISREG(mode):
                indexes.append(child)

    visit(root, 0)
    return directories, observations, indexes


def inspect_observation(
    path: Path, *, _context: _RecognitionContext | None = None
) -> RecognisedObservation:
    inventory = _context.inventory(path) if _context is not None else inventory_observation(path)
    failures = list(inventory.failures)
    lights, stacks, times = [], [], {"lights": [], "stacks": []}
    for item in sorted(
        inventory.items, key=lambda i: (i.relative_path.name.casefold(), i.relative_path.as_posix())
    ):
        key = original_key(item.relative_path)
        if key is None or item.kind != "file" or item.failure:
            continue
        fits_path = path / item.relative_path
        try:
            inspection = inspect_fits(fits_path)
        except (FitsError, OSError, ValueError) as error:
            failures.append(ReorganisationFailure(fits_path, f"Cannot inspect FITS: {error}"))
            continue
        light = key.startswith("lights/")
        (lights if light else stacks).append(inspection)
        discovery_item = SeestarDiscoveryItem(
            fits_path,
            DiscoveryClassification.LIGHT_FITS
            if light
            else DiscoveryClassification.SEESTAR_STACK_FITS,
            fits_path.parent,
            SourceDirectoryContext.ROOT,
            None,
            inspection.object_name,
            inspection,
        )
        selected = _timestamp_evidence(discovery_item).selected_at
        if selected is not None:
            times["lights" if light else "stacks"].append(selected)
    # Existing metadata precedence: ordered lights, then first stack.
    evidence = (*lights, *stacks[:1])
    captures = times["lights"] or times["stacks"]
    captured_at = min(captures) if captures else None
    if captured_at is None:
        failures.append(ReorganisationFailure(path, "No usable Toolkit capture timestamp"))
    return RecognisedObservation(
        path, inventory, evidence, (*lights, *stacks), captured_at, tuple(failures)
    )


def recognise_archive(
    root: Path, explicit: str | None = None, *, _context: _RecognitionContext | None = None
) -> RecognisedArchive:
    depth = len(_template_tokens(explicit)) + 1 if explicit is not None else None
    directories, paths, indexes = discover_archive(root, depth)
    if not paths:
        raise ValueError(f"No recognised Toolkit observations under {root}")
    observations = tuple(inspect_observation(path, _context=_context) for path in paths)
    evidence = {item.path: item.hierarchy_evidence for item in observations}
    tokens, _ = _identify(root, _Inventory(directories, paths, indexes, []), evidence, explicit)
    for item in observations:
        parts = item.path.parent.relative_to(root).parts
        if len(parts) != len(tokens) or not _conforms(parts, tokens):
            raise ValueError(f"Nested archive or incompatible hierarchy at {item.path}")
        # An inferred hierarchy must explain every observation, not just a best subset.
        if explicit is None and _matches(root, item.path, tokens, item.hierarchy_evidence) is None:
            raise ValueError(f"Inconsistent archive hierarchy at {item.path}")
    return RecognisedArchive(root, tokens, observations, tuple(indexes))


def recognise_source(selection: Path, root: Path | None, explicit: str | None) -> RecognisedArchive:
    context = _RecognitionContext()
    try:
        return _recognise_source(selection, root, explicit, context)
    finally:
        context.clear()


def _recognise_source(
    selection: Path, root: Path | None, explicit: str | None, context: _RecognitionContext
) -> RecognisedArchive:
    require_plain_path(selection)
    if not selection.is_dir():
        raise ValueError(f"Source selection is not an existing directory: {selection}")
    # Missing structural markers do not remove an observation boundary. Only
    # an explicit, validated root and hierarchy can disambiguate such names.
    possible_boundaries = tuple(p for p in selection.parents if is_observation_name(p.name))
    validated = None
    if possible_boundaries:
        if root is None or explicit is None:
            raise ValueError(
                "Selection has an ambiguous observation ancestor; supply an "
                "explicit source archive root and hierarchy"
            )
        validated = recognise_archive(root, explicit, _context=context)
        hierarchy_paths = {root}
        for item in validated.observations:
            hierarchy_paths.update(p for p in item.path.parents if p.is_relative_to(root))
        for parent in possible_boundaries:
            if parent not in hierarchy_paths:
                raise ValueError(f"Selection is inside an observation: {parent}")
    if root is not None:
        if not selection.is_relative_to(root):
            raise ValueError("Source selection is outside the source archive root")
        archive = (
            validated
            if validated is not None
            else recognise_archive(root, explicit, _context=context)
        )
    else:
        # Before the root is established, every observation-like name is a
        # boundary, including damaged observations lacking structural markers.
        # An observation-like hierarchy value needs an explicit root to resolve it.
        _, observations, _ = discover_archive(selection)
        if not observations:
            raise ValueError("Source selection contains no recognised observations")
        first = observations[0]
        if explicit is not None:
            depth = len(_template_tokens(explicit))
            if depth >= len(first.parents):
                raise ValueError("Source hierarchy exceeds available archive path depth")
            root = first.parents[depth]
            if not selection.is_relative_to(root):
                raise ValueError("Selected parent contains nested Toolkit archives")
            archive = recognise_archive(root, explicit, _context=context)
        else:
            candidates = []
            for depth in range(1, 5):
                if depth >= len(first.parents):
                    break
                candidate = first.parents[depth]
                if not selection.is_relative_to(candidate):
                    continue
                try:
                    identified = recognise_archive(candidate, _context=context)
                except ValueError:
                    continue
                score = sum(
                    _matches(identified.root, item.path, identified.tokens, item.hierarchy_evidence)
                    for item in identified.observations
                )
                candidates.append((score, identified))
            best = max((score for score, _ in candidates), default=None)
            supported = [archive for score, archive in candidates if score == best]
            if len(supported) != 1:
                raise ValueError(
                    "Source archive root is ambiguous; supply source_archive_root "
                    "and, where needed, source_hierarchy"
                )
            archive = supported[0]
    if not any(
        item.path == selection or item.path.is_relative_to(selection)
        for item in archive.observations
    ):
        raise ValueError("Source selection is inside an observation or has no observations")
    return archive


def destination_group(
    archive: RecognisedArchive,
    item: RecognisedObservation,
    tokens: tuple[str, ...],
    config: ArchiveConfig,
) -> tuple[str, ...]:
    """Resolve omitted fields by the established metadata rules, preserving path values."""
    values = dict(
        zip(
            archive.tokens,
            item.path.parent.relative_to(archive.root).parts,
            strict=True,
        )
    )
    # Target recovery is only required when the destination actually needs target.
    # The existing metadata helper retains its established exact-index fallback.
    if "target" in tokens and "target" not in values:
        metadata = _metadata(
            archive.root, item.path, archive.tokens, item.evidence, config, archive.indexes
        )
        values["target"] = metadata.target_component
    if "location" in tokens and "location" not in values:
        location = _resolve_location(
            explicit=None,
            latitude=_first(i.site_latitude for i in item.evidence),
            longitude=_first(i.site_longitude for i in item.evidence),
            saved_locations=config.saved_locations,
        )
        values["location"] = normalize_archive_component(location)
    values.setdefault(
        "session_end_date",
        session_end_date(item.captured_at, config.observation_date_policy)
        if item.captured_at
        else "unknown",
    )
    telescopes = {canonical_telescope_component(i.telescope) for i in item.hierarchy_evidence}
    telescopes.discard("unidentified")
    if "telescope" not in values and "telescope" in tokens and len(telescopes) > 1:
        raise ValueError("Conflicting recognised telescope identities")
    values.setdefault("telescope", next(iter(telescopes), "unidentified"))
    if any(values[token] == "unknown" for token in tokens if token == "session_end_date"):
        raise ValueError("Required hierarchy date cannot be established")
    return tuple(values[token] for token in tokens)
