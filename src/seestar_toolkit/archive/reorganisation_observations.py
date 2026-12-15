"""Step 3 execution of approved observation placements; no persistent recovery.

Stops at the first failure/cancellation, retaining completed work and reporting
renumbering artifacts. Concurrent writers remain unsupported; namespace rechecks
are not locks. Callers own preview/confirmation and later operation-level recovery.
"""

from __future__ import annotations

import os
import stat
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .reorganisation_execution import revalidate_plan, verify_identical
from .reorganisation_execution_models import FoundationError, FoundationStatus
from .reorganisation_inventory import inventory_observation, require_plain_path
from .reorganisation_models import ReorganisationPlan
from .reorganisation_preservation import inspect_metadata, preserve_metadata, probe_destination
from .reorganisation_reconciliation import (
    Choice,
    Conflict,
    ReconciledItem,
    ReconciliationResult,
    reconcile_contents,
)
from .reorganisation_safety import (
    ArchiveBoundaries,
    check_parent,
    inspect_path,
    open_directory,
    open_parent,
)


@dataclass(frozen=True)
class ObservationExecution:
    source: Path
    destination: Path
    status: str
    reconciliation: ReconciliationResult | None = None
    removed: tuple[Path, ...] = ()
    marker: Path | None = None
    diagnostic: str | None = None


@dataclass(frozen=True)
class ReorganisationExecution:
    status: str
    observations: tuple[ObservationExecution, ...] = ()
    renumbered: tuple[tuple[Path, Path], ...] = ()
    artifacts: tuple[Path, ...] = ()
    diagnostic: str | None = None
    warnings: tuple[str, ...] = ()


def _rename(root: Path, source: Path, destination: Path) -> None:
    """No known occupant is replaced; directory rename has the documented race window."""
    with open_parent(root, source) as parent, open_parent(root, destination) as target:
        check_parent(source, parent)
        check_parent(destination, target)
        try:
            os.stat(destination.name, dir_fd=target, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError(f"Rename destination occupied: {destination}")
        os.rename(source.name, destination.name, src_dir_fd=parent, dst_dir_fd=target)


def _mkdirs(root: Path, directory: Path) -> None:
    if not directory.is_relative_to(root):
        raise ValueError("Directory escapes destination")
    require_plain_path(directory)
    missing = []
    current = directory
    while not current.exists():
        missing.append(current)
        current = current.parent
    for path in reversed(missing):
        require_plain_path(path)
        path.mkdir()


def execute_reorganisation(
    plan: ReorganisationPlan,
    *,
    action: str = "copy",
    decide: Callable[[Conflict], Choice] | None = None,
    allow_reduced_publication: bool = False,
) -> ReorganisationExecution:
    """Execute an already confirmed plan. Ignore on move authorises source deletion.

    No prompts, index writes, retries or persistent recovery records are performed.
    """
    if action not in {"copy", "move"}:
        raise ValueError("action must be copy or move")
    validation = revalidate_plan(plan)
    if validation.status is not FoundationStatus.VERIFIED:
        return ReorganisationExecution("failed", diagnostic=str(validation.diagnostics))
    return _execute_prepared(
        plan, action=action, decide=decide, allow_reduced_publication=allow_reduced_publication
    )


def _publication_capabilities(roots, observations):
    """Probe relevant existing locations without changing observations.

    Shared by operation-wide authorisation preflight and the per-group executor.
    Every invocation probes afresh; callers retain mandatory-capability checks.
    """
    locations = set()
    for obs in observations:
        candidates = [obs.destination.parent]
        candidates += [obs.destination / c.relative_path.parent for c in obs.contents if c.source]
        for candidate in candidates:
            # Probe the nearest existing plain directory. A file or link
            # collision is reconciled later, without traversing its target.
            if not candidate.is_relative_to(roots.destination_root):
                raise ValueError("Capability location escapes destination")
            _mkdirs(roots.destination_root, roots.destination_root)
            directory = roots.destination_root
            for part in candidate.relative_to(roots.destination_root).parts:
                child = directory / part
                try:
                    info = child.lstat()
                except FileNotFoundError:
                    break
                if not stat.S_ISDIR(info.st_mode):
                    break
                directory = child
            locations.add(directory)
    capabilities = {}
    for directory in sorted(locations):
        # Probes can run inside an existing observation. Preserve its directory
        # times so an authorisation refusal leaves observation metadata unchanged.
        with open_directory(directory) as descriptor:
            before = os.fstat(descriptor)
            try:
                capabilities[directory] = probe_destination(roots, directory)
            finally:
                os.utime(descriptor, ns=(before.st_atime_ns, before.st_mtime_ns))
    return capabilities


def _owner_index(items: Iterable[ReconciledItem]) -> dict[Path, ReconciledItem]:
    """Index immutable results, retaining the first record for each lexical source."""
    owners = {}
    for item in items:
        if item.source is not None:
            owners.setdefault(item.source, item)
    return owners


def _find_owner(path: Path, owners: Mapping[Path, ReconciledItem]) -> ReconciledItem | None:
    """Select the deepest lexical match without filesystem access or result scans."""
    owner = owners.get(path)
    if owner is not None:
        return owner
    for parent in path.parents:
        owner = owners.get(parent)
        if owner is not None:
            return owner
    return None


def _execute_prepared(
    plan,
    *,
    action,
    decide=None,
    allow_reduced_publication=False,
    progress=None,
    continue_independent=False,
    recovered_destinations=None,
):
    """Internal executor: caller must establish plan validity or recovery continuity."""

    def record(event, **payload):
        if progress is not None:
            progress(event, payload)

    roots = ArchiveBoundaries(plan.source_root, plan.destination_root)
    evidence = {item.path: item for item in plan.execution_evidence.entries}
    completed = []
    renumbered = []
    artifacts = []
    warnings = []
    try:
        capabilities = _publication_capabilities(roots, plan.observations)
        requires_links = any(
            c.source and c.source.kind == "symlink" for o in plan.observations for c in o.contents
        )
        for cap in capabilities.values():
            if (
                not cap.timestamps
                or (requires_links and not cap.symbolic_links)
                or any(d.operation == "probe_cleanup" for d in cap.diagnostics)
            ):
                raise OSError(f"Unsupported mandatory capabilities: {cap}")
            if not cap.hard_links:
                warnings.append(cap.warning)
                if allow_reduced_publication is not True:
                    raise PermissionError(cap.warning)
        # Revalidate after probes, before observation changes. A new root is the
        # only intentional namespace difference; source entries are still checked.
        for path, item in evidence.items():
            if (
                any(path.is_relative_to(obs.source) for obs in plan.observations)
                and item.kind in {"file", "symlink"}
                and inspect_path(roots.source_root, path) != item
            ):
                raise OSError(f"Source changed during preflight: {path}")
        for existing in plan.destination_observations:
            if inventory_observation(existing.source) != existing.inventory:
                raise OSError(
                    f"Destination observation changed during preflight: {existing.source}"
                )
        pending = []
        for change in plan.renumberings:
            if not change.source.is_dir():
                raise OSError(f"Renumbering source missing: {change.source}")
            original = evidence[change.source]
            info = change.source.lstat()
            if (info.st_dev, info.st_ino) != (original.device, original.inode):
                raise OSError(f"Renumbering source replaced: {change.source}")
            temporary = change.source.parent / f".seestar-renumber-{uuid4().hex}"
            record(
                "renumber",
                source=change.source,
                temporary=temporary,
                destination=change.destination,
            )
            _rename(roots.destination_root, change.source, temporary)
            artifacts.append(temporary)
            pending.append((change, temporary))
        for change, temporary in pending:
            _rename(roots.destination_root, temporary, change.destination)
            artifacts.remove(temporary)
            renumbered.append((change.source, change.destination))
        for obs in plan.observations:
            removed = []
            result = None
            try:
                marker = obs.source.with_name(obs.source.name + "_copied")
                if (
                    action == "copy"
                    and not obs.source.name.endswith("_copied")
                    and os.path.lexists(marker)
                ):
                    raise FileExistsError(f"Copy marker occupied: {marker}")
                before = inventory_observation(obs.source)
                if before.failures:
                    raise OSError(str(before.failures))
                original_paths = {obs.source / i.relative_path for i in before.items}

                def unchanged(obs=obs, original_paths=original_paths):
                    if inspect_path(roots.source_root, obs.source) != evidence[obs.source]:
                        raise OSError("Source observation root changed")
                    current = inventory_observation(obs.source)
                    if (
                        current.failures
                        or {obs.source / i.relative_path for i in current.items} != original_paths
                    ):
                        raise OSError("Source observation membership changed")
                    for path in original_paths:
                        expected = evidence.get(path)
                        if expected is None or inspect_path(roots.source_root, path) != expected:
                            raise OSError(f"Source observation changed: {path}")

                unchanged()
                if obs.existing_destination is None:
                    _mkdirs(roots.destination_root, obs.destination.parent)
                    obs.destination.mkdir()
                else:
                    require_plain_path(obs.destination)
                result = reconcile_contents(
                    roots,
                    obs.source,
                    obs.destination,
                    decide=decide,
                    allow_reduced_publication=allow_reduced_publication,
                    progress=progress,
                    recovered_destinations=recovered_destinations,
                )
                if result.cancelled:
                    completed.append(
                        ObservationExecution(obs.source, obs.destination, "cancelled", result)
                    )
                    return ReorganisationExecution(
                        "cancelled",
                        tuple(completed),
                        tuple(renumbered),
                        tuple(artifacts),
                        warnings=tuple(warnings),
                    )
                if result.failed:
                    raise OSError("Reconciliation failed or incomplete")
                if obs.existing_destination is None:
                    with (
                        open_directory(obs.source) as source_fd,
                        open_directory(obs.destination) as destination_fd,
                    ):
                        warnings.extend(
                            preserve_metadata(inspect_metadata(source_fd), destination_fd)
                        )
                unchanged()
                # Verify all source leaves, including descendants of aggregated
                # directory results, before any destructive source operation.
                checks = []
                owners = _owner_index(result.items)
                try:
                    for entry in before.items:
                        path = obs.source / entry.relative_path
                        owner = _find_owner(path, owners)
                        ignored = owner is not None and owner.outcome == "ignored"
                        target = (
                            (owner.destination / path.relative_to(owner.source))
                            if owner
                            else obs.destination / entry.relative_path
                        )
                        if entry.kind != "directory" and not ignored:
                            verified = verify_identical(roots, path, target, evidence[path])
                            if verified.status is not FoundationStatus.IDENTICAL:
                                raise OSError(f"Destination verification failed: {target}")
                            if entry.kind == "file" and owner.outcome != "identical":
                                cap = next(
                                    capabilities[p] for p in target.parents if p in capabilities
                                )
                                if (
                                    target.stat().st_mtime_ns
                                    != evidence[path].mtime_ns
                                    // cap.timestamp_quantum
                                    * cap.timestamp_quantum
                                ):
                                    raise OSError(f"Mandatory destination mtime mismatch: {target}")
                        checks.append((path, entry.kind, target, ignored, owner))
                finally:
                    del owners
                record(
                    "ready",
                    source=obs.source,
                    destination=obs.destination,
                    report=[
                        dict(
                            source=str(i.source) if i.source else None,
                            destination=str(i.destination),
                            outcome=i.outcome,
                            kind=i.kind,
                            diagnostic=i.diagnostic,
                            warnings=list(i.evidence.metadata_warnings) if i.evidence else [],
                            metadata_differences=list(i.evidence.metadata_differences)
                            if i.evidence
                            else [],
                            relative_link_warning=i.evidence.relative_link_warning
                            if i.evidence
                            else False,
                            publication=i.evidence.publication if i.evidence else None,
                        )
                        for i in result.items
                    ],
                    resolutions=[
                        {
                            "source": str(p),
                            "destination": str(t),
                            "ignored": ignored,
                            "identical": owner is not None and owner.outcome == "identical",
                        }
                        for p, kind, t, ignored, owner in checks
                    ],
                )
                if action == "move":
                    for path, kind, target, ignored, owner in sorted(
                        checks, key=lambda i: len(i[0].parts), reverse=True
                    ):
                        if kind == "directory":
                            with open_parent(roots.source_root, path) as parent:
                                info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                                if (info.st_dev, info.st_ino) != (
                                    evidence[path].device,
                                    evidence[path].inode,
                                ):
                                    raise OSError("Source directory replaced")
                                os.rmdir(path.name, dir_fd=parent)
                        else:
                            if inspect_path(roots.source_root, path) != evidence[path]:
                                raise OSError(f"Source changed before removal: {path}")
                            if not ignored:
                                verified = verify_identical(roots, path, target, evidence[path])
                                if verified.status is not FoundationStatus.IDENTICAL:
                                    raise OSError(f"Destination changed before removal: {target}")
                                if (
                                    kind == "file"
                                    and owner.outcome != "identical"
                                    and "mtime_ns" in verified.metadata_differences
                                ):
                                    cap = next(
                                        capabilities[p] for p in target.parents if p in capabilities
                                    )
                                    if (
                                        target.stat().st_mtime_ns
                                        != evidence[path].mtime_ns
                                        // cap.timestamp_quantum
                                        * cap.timestamp_quantum
                                    ):
                                        raise OSError("Destination metadata changed before removal")
                            with open_parent(roots.source_root, path) as parent:
                                check_parent(path, parent)
                                os.unlink(path.name, dir_fd=parent)
                        removed.append(path)
                        record("removed", path=path)
                    obs.source.rmdir()
                    removed.append(obs.source)
                    marker = None
                else:
                    if obs.source.name.endswith("_copied"):
                        marker = obs.source
                    else:
                        _rename(roots.source_root, obs.source, marker)
                record("completed", source=obs.source, destination=obs.destination, marker=marker)
                completed.append(
                    ObservationExecution(
                        obs.source, obs.destination, "complete", result, tuple(removed), marker
                    )
                )
            except (OSError, ValueError, FoundationError) as error:
                completed.append(
                    ObservationExecution(
                        obs.source,
                        obs.destination,
                        "incomplete" if removed else "failed",
                        result,
                        tuple(removed),
                        diagnostic=str(error),
                    )
                )
                if continue_independent:
                    continue
                return ReorganisationExecution(
                    "incomplete" if removed or renumbered else "failed",
                    tuple(completed),
                    tuple(renumbered),
                    tuple(artifacts),
                    str(error),
                    tuple(warnings),
                )
        return ReorganisationExecution(
            "incomplete" if any(o.status != "complete" for o in completed) else "complete",
            tuple(completed),
            tuple(renumbered),
            warnings=tuple(warnings),
        )
    except (OSError, ValueError, FoundationError) as error:
        return ReorganisationExecution(
            "incomplete" if artifacts or renumbered else "failed",
            tuple(completed),
            tuple(renumbered),
            tuple(artifacts),
            str(error),
            tuple(warnings),
        )
