"""Single established-observation content reconciliation; never removes sources.

Namespace checks are retry protection, not locking. Concurrent writers remain
unsupported as in Step 1. Replacement failures retain private artifacts and
report their paths; persistent recovery is a later-stage responsibility.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from uuid import uuid4

from .reorganisation_execution import copy_regular_file, copy_symbolic_link, verify_identical
from .reorganisation_execution_models import FoundationError, FoundationResult, FoundationStatus
from .reorganisation_inventory import inventory_observation, require_plain_path
from .reorganisation_preservation import inspect_metadata, preserve_metadata, probe_destination
from .reorganisation_safety import ArchiveBoundaries, inspect_path, open_directory


class Choice(Enum):
    KEEP_BOTH = "keep_both"
    OVERWRITE = "overwrite"
    IGNORE = "ignore"
    CANCEL = "cancel"
    KEEP_BOTH_ALL = "keep_both_all"
    OVERWRITE_ALL = "overwrite_all"
    IGNORE_ALL = "ignore_all"


@dataclass(frozen=True)
class Conflict:
    source: Path
    destination: Path
    source_kind: str
    destination_kind: str


@dataclass(frozen=True)
class ReconciledItem:
    source: Path | None
    destination: Path
    outcome: str
    evidence: FoundationResult | None = None
    diagnostic: str | None = None
    kind: str | None = None


@dataclass(frozen=True)
class ReconciliationResult:
    items: tuple[ReconciledItem, ...]
    cancelled: bool = False

    @property
    def failed(self) -> bool:
        return any(i.outcome in {"failed", "incomplete", "conflicting"} for i in self.items)


def next_version(path: Path, *, directory: bool = False) -> Path:
    """Generic suffix numbering without nested suffixes; exclusive creation still required."""
    suffix = path.suffix if not directory else ""
    stem = path.name[: -len(suffix)] if suffix else path.name
    stem = re.sub(r"_v\d+$", "", stem)
    n = 1
    while True:
        candidate = path.with_name(f"{stem}_v{n:02d}{suffix}")
        if not os.path.lexists(candidate):
            return candidate
        n += 1


def reconcile_contents(
    boundaries: ArchiveBoundaries,
    source: Path,
    destination: Path,
    *,
    decide: Callable[[Conflict], Choice] | None = None,
    allow_reduced_publication: bool = False,
    progress=None,
    recovered_destinations=None,
) -> ReconciliationResult:
    """Reconcile one established observation; each call has fresh bulk policy.

    Caller establishes identity/placement and preflights all relevant destinations
    before invoking mutation. Missing destination observation roots are not created.
    Ignore is successful evidence only; Step 3 owns its copy/move consequences.
    """
    results = []
    bulk = None
    cancelled = False

    def plain(path):
        require_plain_path(path.parent)
        if not path.is_relative_to(boundaries.destination_root):
            raise ValueError("Destination escapes archive")

    def transfer(a, b):
        plain(b)
        expected = source_evidence[a]
        if inspect_path(boundaries.source_root, a) != expected:
            raise ValueError("Source changed since reconciliation inventory")
        if expected.kind == "directory":
            b.mkdir()  # exclusive, including dangling link collisions
            with open_directory(a) as fd:
                metadata = inspect_metadata(fd)
            child_warnings = []
            for child in sorted(a.iterdir()):
                child_warnings.extend(transfer(child, b / child.name).metadata_warnings)
            with open_directory(b) as fd:
                warnings = preserve_metadata(metadata, fd)
            return FoundationResult(
                FoundationStatus.VERIFIED,
                source=a,
                destination=b,
                metadata_warnings=tuple(child_warnings) + warnings,
            )
        operation = copy_regular_file if expected.kind == "file" else copy_symbolic_link
        cap = probe_destination(boundaries, b.parent)
        kwargs = {"capabilities": cap}
        if expected.kind == "file":
            kwargs["allow_reduced_publication"] = allow_reduced_publication
        elif expected.kind != "symlink":
            raise ValueError("Unsupported source object")
        result = operation(boundaries, a, b, expected, **kwargs)
        if result.status is not FoundationStatus.VERIFIED:
            raise OSError(str(result))
        return result

    def visit(a, b):
        nonlocal bulk, cancelled
        if cancelled:
            return
        try:
            if recovered_destinations is not None:
                b = recovered_destinations.get(a, b)
            plain(b)
            first = inspect_path(boundaries.source_root, a)
            if not os.path.lexists(b):
                evidence = transfer(a, b)
                results.append(ReconciledItem(a, b, "transferred", evidence))
                return
            second = inspect_path(boundaries.destination_root, b)
            if first.kind == second.kind == "directory":
                with open_directory(b) as fd:
                    original_metadata = inspect_metadata(fd)
                try:
                    names = {p.name for p in a.iterdir()}
                    for child in sorted(b.iterdir()):
                        if child.name not in names:
                            results.append(ReconciledItem(None, child, "destination_only"))
                    for child in sorted(a.iterdir()):
                        visit(child, b / child.name)
                        if cancelled:
                            break
                finally:
                    with open_directory(b) as fd:
                        os.utime(fd, ns=(original_metadata.atime_ns, original_metadata.mtime_ns))
                return
            evidence = (
                verify_identical(boundaries, a, b, first)
                if first.kind != "directory" and second.kind != "directory"
                else FoundationResult(FoundationStatus.COLLISION)
            )
            if evidence.status is FoundationStatus.IDENTICAL:
                results.append(
                    ReconciledItem(
                        a, b, "identical_link" if first.kind == "symlink" else "identical", evidence
                    )
                )
                return
            if evidence.status not in {FoundationStatus.COLLISION}:
                raise OSError(str(evidence))
            choice = (
                bulk
                if bulk is not None
                else (decide(Conflict(a, b, first.kind, second.kind)) if decide else None)
            )
            if choice is None:
                results.append(ReconciledItem(a, b, "conflicting"))
                return
            if not isinstance(choice, Choice):
                raise ValueError("Decision must be a Choice")
            if choice.value.endswith("_all"):
                choice = Choice(choice.value.removesuffix("_all"))
                bulk = choice
            if choice is Choice.CANCEL:
                cancelled = True
                results.append(ReconciledItem(a, b, "cancelled"))
            elif choice is Choice.IGNORE:
                results.append(ReconciledItem(a, b, "ignored"))
            elif choice is Choice.KEEP_BOTH:
                target = next_version(b, directory=first.kind == "directory")
                results.append(ReconciledItem(a, target, "versioned", transfer(a, target)))
            else:
                # Prepare complete verified content before displacing the old entry.
                work = b.parent / f".seestar-reconcile-{uuid4().hex}"
                work.mkdir(mode=0o700)
                staged, backup = work / "replacement", work / "previous"
                if progress is not None:
                    info = work.lstat()
                    progress(
                        "replacement",
                        {
                            "work": work,
                            "destination": b,
                            "device": info.st_dev,
                            "inode": info.st_ino,
                            "old_device": second.device,
                            "old_inode": second.inode,
                            "old_kind": second.kind,
                            "old_hash": second.sha256,
                            "old_link": second.link_target,
                            "old_contents": [
                                dict(
                                    path=str(i.relative_path),
                                    kind=i.kind,
                                    sha256=i.sha256,
                                    link_target=i.link_target,
                                )
                                for i in inventory_observation(b).items
                            ]
                            if second.kind == "directory"
                            else [],
                        },
                    )
                try:
                    evidence = transfer(a, staged)
                    if inspect_path(boundaries.destination_root, b) != second:
                        raise ValueError("Destination changed before overwrite")
                    plain(b)
                    b.rename(backup)
                    # No known occupant may be replaced during publication.
                    if os.path.lexists(b):
                        raise ValueError("Destination appeared; backup retained")
                    if first.kind == "directory":
                        staged.rename(b)
                    else:
                        os.link(staged, b, follow_symlinks=False)
                    results.append(ReconciledItem(a, b, "overwritten", evidence))
                    shutil.rmtree(work)
                except (OSError, ValueError, FoundationError) as error:
                    results.append(
                        ReconciledItem(a, b, "incomplete", diagnostic=f"{error}; artifacts: {work}")
                    )
        except (OSError, ValueError, FoundationError) as error:
            results.append(ReconciledItem(a, b, "failed", diagnostic=str(error)))

    boundaries.validate()
    require_plain_path(source)
    require_plain_path(destination)
    if not source.is_relative_to(boundaries.source_root):
        raise ValueError("Source escapes archive")
    source_evidence = {}
    for root in (source, destination):
        if not root.is_dir():
            raise ValueError("Established observation directories required")
        inventory = inventory_observation(root)
        if inventory.failures:
            return ReconciliationResult(
                tuple(
                    ReconciledItem(None, f.path, "failed", diagnostic=f.reason)
                    for f in inventory.failures
                )
            )
    source_evidence = {source: inspect_path(boundaries.source_root, source)}
    for item in inventory_observation(source).items:
        path = source / item.relative_path
        source_evidence[path] = inspect_path(boundaries.source_root, path)
    visit(source, destination)
    return ReconciliationResult(
        tuple(
            replace(
                item,
                kind=source_evidence[item.source].kind if item.source in source_evidence else None,
            )
            for item in results
        ),
        cancelled,
    )
