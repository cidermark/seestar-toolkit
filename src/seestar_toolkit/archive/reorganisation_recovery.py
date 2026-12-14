"""Persistent ENH-008 recovery evidence, verified retries and sequential group isolation.

Records are owner-only JSON, explicitly supplied by callers outside archive roots.
They are local evidence, not a tamper-proof ledger. Concurrent writers and power-
loss durability are not guaranteed. Unknown artifacts always require intervention.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

from .config import ArchiveConfig
from .reorganisation_execution import revalidate_plan
from .reorganisation_execution_models import FoundationError, FoundationStatus
from .reorganisation_inventory import inventory_observation, require_plain_path
from .reorganisation_models import (
    ContentComparison,
    ContentItem,
    ObservationPreview,
    ReorganisationPlan,
)
from .reorganisation_observations import _execute_prepared, _publication_capabilities, _rename
from .reorganisation_preservation import DestinationCapabilities
from .reorganisation_safety import ArchiveBoundaries, capture_plan_evidence, inspect_path


def _manifest(path):
    return _inventory_manifest(inventory_observation(path))


def _inventory_manifest(inventory):
    """Serialise the historical manifest from one successful acquisition."""
    if inventory.failures:
        raise ValueError(str(inventory.failures))
    return [
        dict(path=str(i.relative_path), kind=i.kind, sha256=i.sha256, link_target=i.link_target)
        for i in inventory.items
    ]


def _matches(root, path, entry):
    """Verify only this recorded entry, using current no-follow inspection."""
    try:
        item = inspect_path(root, path)
        return (
            item.kind in {"file", "directory", "symlink"}
            and item.kind == entry["kind"]
            and item.sha256 == entry["sha256"]
            and item.link_target == entry["link_target"]
        )
    except (OSError, ValueError, FoundationError):
        return False


@dataclass(frozen=True)
class RecoveryItem:
    source: Path
    destination: Path
    outcome: str
    execution: object = None
    diagnostic: str | None = None
    evidence: tuple = ()


@dataclass(frozen=True)
class RecoveryResult:
    items: tuple[RecoveryItem, ...]
    record: Path
    cancelled: bool = False
    publication_requirements: tuple[DestinationCapabilities, ...] = ()
    renumbered: tuple[tuple[Path, Path], ...] = ()
    warnings: tuple[str, ...] = ()
    artifacts: tuple[Path, ...] = ()


def _write(path, data):
    require_plain_path(path)
    temporary = path.with_name(f".{path.name}-{uuid4().hex}")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        require_plain_path(path)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _validate_location(path, source, destination):
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Absolute recovery record path required")
    if path.is_relative_to(source) or path.is_relative_to(destination):
        raise ValueError("Recovery record must be outside both archives")
    require_plain_path(path)


def start_reorganisation(
    plan,
    record: Path,
    *,
    action="copy",
    decide=None,
    allow_reduced_publication=False,
    cli_context=None,
):
    """Create evidence exclusively before execution. Existing records must be resumed."""
    validation = revalidate_plan(plan)
    if validation.status is not FoundationStatus.VERIFIED:
        raise ValueError(str(validation.diagnostics))
    _validate_location(record, plan.source_root, plan.destination_root)
    if os.path.lexists(record):
        raise FileExistsError(record)
    if action not in {"copy", "move"}:
        raise ValueError("Invalid action")
    data = {
        "version": 1,
        "source_root": str(plan.source_root),
        "destination_root": str(plan.destination_root),
        "action": action,
        "cancelled": False,
        "renumber": [],
        "replacements": [],
        "observations": [],
    }
    if cli_context is not None:
        data["cli"] = dict(cli_context)
    for obs in plan.observations:
        data["observations"].append(
            {
                "source": str(obs.source),
                "destination": str(obs.destination),
                "manifest": _manifest(obs.source),
                "resolutions": [],
                "destination_manifest": _manifest(obs.existing_destination)
                if obs.existing_destination
                else [],
                "status": "pending",
            }
        )
    for change in plan.renumberings:
        info = change.source.lstat()
        data["renumber"].append(
            {
                "source": str(change.source),
                "destination": str(change.destination),
                "temporary": None,
                "manifest": _manifest(change.source),
                "device": info.st_dev,
                "inode": info.st_ino,
            }
        )
    # Reserve the record name without replacing another operation's evidence.
    fd = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    _write(record, data)
    return _run(
        data, record, plan=plan, decide=decide, allow_reduced_publication=allow_reduced_publication
    )


def resume_reorganisation(
    record: Path, *, decide=None, authorise_cancelled=False, allow_reduced_publication=False
):
    require_plain_path(record)
    data = json.loads(record.read_text())
    if data.get("version") != 1:
        raise ValueError("Unsupported recovery record")
    _validate_location(record, Path(data["source_root"]), Path(data["destination_root"]))
    if data["cancelled"] and authorise_cancelled is not True:
        return RecoveryResult(
            tuple(
                RecoveryItem(
                    Path(o["source"]),
                    Path(o["destination"]),
                    "intervention_required",
                    diagnostic="Cancelled work requires explicit authorisation",
                )
                for o in data["observations"]
            ),
            record,
            True,
        )
    data["cancelled"] = False
    return _run(data, record, decide=decide, allow_reduced_publication=allow_reduced_publication)


def _source_continuity(saved, source_root, destination_root):
    """Read-only original-evidence validation shared by preflight and recovery."""
    src, dest = Path(saved["source"]), Path(saved["destination"])
    marker = src if src.name.endswith("_copied") else src.with_name(src.name + "_copied")
    actual = src if src.exists() else marker
    require_plain_path(actual)
    require_plain_path(dest)
    if not actual.is_relative_to(source_root) or not dest.is_relative_to(destination_root):
        raise ValueError("Recovery paths escape roots")
    resolutions = {r["source"]: r for r in saved["resolutions"]}
    inventory = inventory_observation(actual) if actual.exists() else None
    remaining = _inventory_manifest(inventory) if inventory is not None else []
    original = {e["path"]: e for e in saved["manifest"]}
    if any(e != original.get(e["path"]) for e in remaining):
        raise ValueError("Remaining source differs from original evidence")
    for entry in saved["manifest"]:
        relative = entry["path"]
        original_path = src / relative
        r = resolutions.get(str(original_path))
        target = Path(r["destination"]) if r else dest / relative
        if not target.is_relative_to(destination_root):
            raise ValueError("Resolution escapes destination")
        present = any(e["path"] == relative for e in remaining)
        if (
            not present
            and not (r and r["ignored"])
            and not _matches(destination_root, target, entry)
        ):
            raise ValueError("Missing source lacks verified destination evidence")
    return actual, resolutions, remaining, original, inventory


def _destination_complete(saved, resolutions, destination_root):
    src, dest = Path(saved["source"]), Path(saved["destination"])
    return all(
        resolutions.get(str(src / entry["path"]), {}).get("ignored")
        or _matches(
            destination_root,
            Path(resolutions[str(src / entry["path"])]["destination"])
            if str(src / entry["path"]) in resolutions
            else dest / entry["path"],
            entry,
        )
        for entry in saved["manifest"]
    )


def _operation_publication_requirements(data):
    """Inspect remaining recorded work before any execution or artifact recovery.

    No placements are inferred from current FITS data: partial moves use original
    manifests and resolution mappings. Complete observations need no publication.
    Groups with invalid source continuity remain subject to existing intervention
    handling; ordinary probe failures remain isolated by the per-group executor.
    """
    roots = ArchiveBoundaries(Path(data["source_root"]), Path(data["destination_root"]))
    groups, blocked = {}, set()
    for saved in data["observations"]:
        src, dest = Path(saved["source"]), Path(saved["destination"])
        group = dest.parent
        try:
            actual, resolutions, remaining, _, inventory = _source_continuity(
                saved, roots.source_root, roots.destination_root
            )
            # Preflight evidence never crosses capability probes or recovery.
            del inventory
            if not actual.exists() or (
                saved["status"] == "complete"
                and _destination_complete(saved, resolutions, roots.destination_root)
            ):
                continue
            # Include recorded version placements as well as ordinary destinations.
            contents = tuple(
                ContentComparison(
                    Path(e["path"]), "source_only", ContentItem(Path(e["path"]), e["kind"]), None
                )
                for e in remaining
            )
            previews = [ObservationPreview(actual, dest, None, None, "recovery", contents)]
            for entry in remaining:
                resolution = resolutions.get(str(src / entry["path"]))
                if resolution and not resolution["ignored"]:
                    previews.append(
                        ObservationPreview(
                            actual,
                            Path(resolution["destination"]),
                            None,
                            None,
                            "recovery",
                            (),
                        )
                    )
            groups.setdefault(group, []).extend(previews)
        except (OSError, ValueError, FoundationError):
            blocked.add(group)
    requirements = {}
    for group, observations in groups.items():
        if group in blocked:
            continue
        try:
            capabilities = _publication_capabilities(roots, observations)
        except (OSError, ValueError, FoundationError):
            # Execution will report the failed group and retain independent work.
            continue
        requires_links = any(c.source.kind == "symlink" for o in observations for c in o.contents)
        if any(
            not cap.timestamps
            or (requires_links and not cap.symbolic_links)
            or any(d.operation == "probe_cleanup" for d in cap.diagnostics)
            for cap in capabilities.values()
        ):
            continue
        for directory, cap in capabilities.items():
            if not cap.hard_links:
                requirements[directory] = cap
    return tuple(requirements.values())


def _run(data, record, *, plan=None, decide=None, allow_reduced_publication=False):
    source_root = Path(data["source_root"])
    destination_root = Path(data["destination_root"])
    ArchiveBoundaries(source_root, destination_root).validate()
    for saved in data["observations"]:
        for entry in saved["manifest"] + saved["destination_manifest"]:
            if Path(entry["path"]).is_absolute() or ".." in Path(entry["path"]).parts:
                raise ValueError("Invalid relative recovery path")
    requirements = _operation_publication_requirements(data)
    if requirements and allow_reduced_publication is not True:
        return RecoveryResult(
            tuple(
                RecoveryItem(
                    Path(o["source"]),
                    Path(o["destination"]),
                    "authorisation_required",
                    diagnostic="Operation requires explicit reduced-publication authorisation",
                )
                for o in data["observations"]
            ),
            record,
            publication_requirements=requirements,
        )
    results = []
    renumbered, warnings, artifacts = [], [], []

    def finish(items, record=record, cancelled=False):
        return RecoveryResult(
            items,
            record,
            cancelled,
            renumbered=tuple(renumbered),
            warnings=tuple(warnings),
            artifacts=tuple(artifacts),
        )

    # Complete only recorded renumberings whose directory identity and full content
    # still match. Unrecorded names are never interpreted as owned artifacts.
    if plan is None:
        pending_renames = []
        for rename in data["renumber"]:
            origin = Path(rename["source"])
            target = Path(rename["destination"])
            if any(not p.is_relative_to(destination_root) for p in (origin, target)):
                raise ValueError("Renumbering escapes destination")
            candidates = [
                p
                for p in (
                    origin,
                    Path(rename["temporary"]) if rename["temporary"] else None,
                    target,
                )
                if p is not None
                and p.exists()
                and (p.lstat().st_dev, p.lstat().st_ino) == (rename["device"], rename["inode"])
            ]
            if len(set(candidates)) != 1 or _manifest(candidates[0]) != rename["manifest"]:
                return finish(
                    (
                        RecoveryItem(
                            origin,
                            target,
                            "intervention_required",
                            diagnostic="Ambiguous renumbering evidence",
                        ),
                    ),
                    record,
                )
            current = candidates[0]
            if current != target:
                try:
                    temporary = (
                        Path(rename["temporary"])
                        if rename["temporary"]
                        else origin.with_name(f".seestar-renumber-{uuid4().hex}")
                    )
                    if current == origin:
                        rename["temporary"] = str(temporary)
                        _write(record, data)
                        _rename(destination_root, current, temporary)
                        current = temporary
                    pending_renames.append((current, target))
                except OSError as error:
                    return finish(
                        (
                            RecoveryItem(
                                origin, target, "intervention_required", diagnostic=str(error)
                            ),
                        ),
                        record,
                    )
        for current, target in pending_renames:
            try:
                _rename(destination_root, current, target)
                renumbered.append((current, target))
            except OSError as error:
                return finish(
                    (
                        RecoveryItem(
                            current, target, "intervention_required", diagnostic=str(error)
                        ),
                    ),
                    record,
                )
    if plan is None:
        for artifact in data["replacements"]:
            work = Path(artifact["work"])
            target = Path(artifact["destination"])
            backup = work / "previous"
            if not work.exists():
                continue
            if not work.is_relative_to(destination_root) or not target.is_relative_to(
                destination_root
            ):
                raise ValueError("Artifact escapes destination")
            require_plain_path(work)
            info = work.lstat()
            if (info.st_dev, info.st_ino) != (artifact["device"], artifact["inode"]):
                return finish(
                    (
                        RecoveryItem(
                            source_root,
                            target,
                            "intervention_required",
                            diagnostic=f"Replaced artifact: {work}",
                        ),
                    ),
                    record,
                )
            if backup.exists() or backup.is_symlink():
                old = backup.lstat()
                expected_old = dict(
                    kind=artifact["old_kind"],
                    sha256=artifact["old_hash"],
                    link_target=artifact["old_link"],
                )
                old_valid = (
                    (_manifest(backup) == artifact["old_contents"])
                    if artifact["old_kind"] == "directory"
                    else _matches(destination_root, backup, expected_old)
                )
                if not old_valid:
                    return finish(
                        (
                            RecoveryItem(
                                source_root,
                                target,
                                "intervention_required",
                                diagnostic=f"Backup contents changed: {backup}",
                            ),
                        ),
                        record,
                    )
                if (
                    not target.exists()
                    and not target.is_symlink()
                    and (old.st_dev, old.st_ino) == (artifact["old_device"], artifact["old_inode"])
                ):
                    _rename(destination_root, backup, target)
                else:
                    return finish(
                        (
                            RecoveryItem(
                                source_root,
                                target,
                                "intervention_required",
                                diagnostic=f"Valuable replacement artifacts retained: {work}",
                            ),
                        ),
                        record,
                    )
            # Prepared replacement may hold valuable content. Retain and report it
            # after restoring the verified old namespace; no name-based deletion.
            return finish(
                (
                    RecoveryItem(
                        source_root,
                        target,
                        "intervention_required",
                        diagnostic=f"Previous entry restored where possible; inspect {work}",
                    ),
                ),
                record,
            )
    groups = {}
    for obs in data["observations"]:
        groups.setdefault(Path(obs["destination"]).parent, []).append(obs)
    for group, observations in groups.items():
        incoming = []
        recovered_destinations = {}
        for saved in observations:
            src = Path(saved["source"])
            dest = Path(saved["destination"])
            marker = src if src.name.endswith("_copied") else src.with_name(src.name + "_copied")
            actual = src if src.exists() else marker
            try:
                actual, resolutions, remaining, original, inv = _source_continuity(
                    saved, source_root, destination_root
                )
                # Only start_reorganisation supplies a current in-memory plan.
                # Persisted pending status alone never establishes freshness.
                fresh = plan is not None
                if not fresh:
                    inv = None
                if fresh and (
                    saved["status"] != "pending"
                    or "report" in saved
                    or saved["resolutions"]
                    or remaining != saved["manifest"]
                ):
                    raise ValueError("Inconsistent fresh recovery checkpoint")
                if plan is None and dest.exists():
                    allowed = {e["path"]: e for e in saved["destination_manifest"]}
                    for entry in saved["manifest"]:
                        resolution = resolutions.get(str(src / entry["path"]))
                        target = (
                            Path(resolution["destination"]) if resolution else dest / entry["path"]
                        )
                        if not resolution or not resolution["ignored"]:
                            relative = str(target.relative_to(dest))
                            allowed.setdefault(relative, dict(entry, path=relative))
                    for current in _manifest(dest):
                        expected = allowed.get(current["path"])
                        source_entry = original.get(current["path"])
                        if expected is None or (current != expected and current != source_entry):
                            raise ValueError(
                                f"Unexpected destination content: {dest / current['path']}"
                            )
                if plan is None:
                    for entry in remaining:
                        resolution = resolutions.get(str(src / entry["path"]))
                        if not resolution or resolution["ignored"]:
                            continue
                        target = Path(resolution["destination"])
                        if target != dest / entry["path"]:
                            # Keep an authorised version placement only while its
                            # current content still agrees with the ready record.
                            if os.path.lexists(target) and not _matches(
                                destination_root, target, entry
                            ):
                                raise ValueError(f"Versioned destination changed: {target}")
                            recovered_destinations[actual / entry["path"]] = target
                complete = (
                    False if fresh else _destination_complete(saved, resolutions, destination_root)
                )
                if saved["status"] == "complete" and complete:
                    results.append(
                        RecoveryItem(
                            src,
                            dest,
                            "previously_completed",
                            evidence=tuple(saved.get("report", [])),
                        )
                    )
                    continue
                if (
                    data["action"] == "move"
                    and not actual.exists()
                    and complete
                    and "report" in saved
                ):
                    # The verified, authorised removal can finish before the
                    # final checkpoint. No source remains to delete; establish
                    # completion from the ready checkpoint and current contents.
                    saved["status"] = "complete"
                    _write(record, data)
                    results.append(
                        RecoveryItem(src, dest, "recovered", evidence=tuple(saved["report"]))
                    )
                    continue
                if not actual.exists():
                    raise ValueError("Missing observation requires intervention")
                # Any unknown temporary observation content is valuable until its
                # ownership is established by a narrower checkpoint.
                unknown = list(dest.rglob(".seestar-*")) if dest.exists() else []
                if unknown:
                    raise ValueError(f"Retained artifacts require intervention: {unknown}")
                # No mutation or user callback occurs between main continuity
                # and this immediate preview. Resumption always acquires afresh.
                if not (fresh and inv is not None and not inv.failures and inv.directory == actual):
                    inv = inventory_observation(actual)
                existing = (
                    next(o.existing_destination for o in plan.observations if o.source == src)
                    if plan is not None
                    else (dest if dest.exists() else None)
                )
                incoming.append(
                    (
                        saved,
                        ObservationPreview(
                            actual,
                            dest,
                            existing,
                            None,
                            "identical",
                            tuple(
                                ContentComparison(i.relative_path, "source_only", i, None)
                                for i in inv.items
                            ),
                        ),
                    )
                )
            except (OSError, ValueError) as error:
                results.append(
                    RecoveryItem(src, dest, "intervention_required", diagnostic=str(error))
                )
            finally:
                # Preview items are immutable; the inventory handoff ends here,
                # including failures, early exits and interruption. It is never
                # authority for group execution, reconciliation or source removal.
                inv = None
        if not incoming:
            continue
        if any(
            item.outcome == "intervention_required" and item.destination.parent == group
            for item in results
        ):
            for _saved, obs in incoming:
                results.append(
                    RecoveryItem(
                        obs.source,
                        obs.destination,
                        "skipped",
                        diagnostic="Dependent group requires intervention",
                    )
                )
            continue
        base = (
            replace(
                plan,
                observations=tuple(o for _, o in incoming),
                renumberings=tuple(r for r in plan.renumberings if r.source.parent == group),
                destination_observations=tuple(
                    o for o in plan.destination_observations if o.source.parent == group
                ),
            )
            if plan is not None
            else ReorganisationPlan(
                source_root,
                source_root,
                destination_root,
                None,
                "{target}",
                observations=tuple(o for _, o in incoming),
            )
        )
        base = replace(
            base,
            execution_evidence=capture_plan_evidence(
                base, plan.execution_evidence.config if plan else ArchiveConfig()
            ),
        )

        def progress(event, payload, incoming=incoming):
            if event == "renumber":
                row = next(r for r in data["renumber"] if r["source"] == str(payload["source"]))
                row["temporary"] = str(payload["temporary"])
            elif event == "replacement":
                data["replacements"].append(
                    {k: str(v) if isinstance(v, Path) else v for k, v in payload.items()}
                )
            elif event in {"ready", "completed"}:
                row = next(s for s, o in incoming if o.source == payload["source"])
                if event == "ready":
                    previous = {r["source"]: r for r in row["resolutions"]}
                    for resolution in payload["resolutions"]:
                        relative = Path(resolution["source"]).relative_to(payload["source"])
                        resolution = dict(resolution, source=str(Path(row["source"]) / relative))
                        previous[resolution["source"]] = resolution
                    row["resolutions"] = list(previous.values())
                    row["report"] = payload["report"]
                else:
                    row["status"] = "complete"
            _write(record, data)

        result = _execute_prepared(
            base,
            action=data["action"],
            decide=decide,
            allow_reduced_publication=allow_reduced_publication,
            progress=progress,
            continue_independent=True,
            recovered_destinations=recovered_destinations,
        )
        renumbered.extend(result.renumbered)
        warnings.extend(result.warnings)
        artifacts.extend(result.artifacts)
        for item in result.observations:
            row = next(s for s, o in incoming if o.source == item.source)
            row["status"] = item.status
            results.append(
                RecoveryItem(
                    item.source,
                    item.destination,
                    "recovered" if plan is None and item.status == "complete" else item.status,
                    item,
                    item.diagnostic,
                )
            )
        processed = {item.source for item in result.observations}
        for saved, obs in incoming:
            if obs.source not in processed:
                saved["status"] = "failed"
                results.append(
                    RecoveryItem(
                        obs.source,
                        obs.destination,
                        "skipped" if processed else "failed",
                        diagnostic=result.diagnostic or "Dependent work did not execute",
                    )
                )
        if result.status == "cancelled":
            data["cancelled"] = True
            _write(record, data)
            return finish(tuple(results), record, True)
        if result.artifacts:
            results.append(
                RecoveryItem(
                    source_root, group, "intervention_required", diagnostic=str(result.artifacts)
                )
            )
        _write(record, data)
    return finish(tuple(results), record)
