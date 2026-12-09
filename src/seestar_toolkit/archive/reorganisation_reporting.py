"""Presentation of existing ENH-008 plan and execution evidence; no filesystem writes."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import fields
from pathlib import Path

from seestar_toolkit.fits import safe_terminal_value


def display(value):
    return safe_terminal_value(str(value), limit=16384)


def _preview_counts(counts):
    values = (
        f"{field.name}={getattr(counts, field.name)}"
        for field in fields(counts)
        if getattr(counts, field.name)
    )
    return ", ".join(values) or "no planned content changes"


def print_preview(plan, action, *, dry_run=False, verbose=False):
    print(
        "Dry-run preview (planning only; no files written)."
        if dry_run
        else "Reorganisation Preview"
    )
    print(f"Source scope: {display(plan.selection)}")
    print(f"Destination: {display(plan.destination_root)}")
    print(f"Action: {action}")
    print(f"Hierarchy: {display(plan.destination_hierarchy)}")
    print(f"Planned overall: {_preview_counts(plan.summary)}")
    counts = plan.summary
    print(
        f"Planned transfers: {counts.proposed_transfers}; "
        f"identical files: {counts.identical_files}; "
        f"identical links: {counts.identical_links}; conflicts: {counts.conflicts}; "
        f"renumberings: {counts.renumberings}"
    )
    seen_failures = set()
    for obs in plan.observations:
        placement = display(obs.destination) if obs.destination is not None else "BLOCKED"
        print(f"Proposed placement: {display(obs.source)} -> {placement}")
        print(f"  Observation: {_preview_counts(obs.counts)}")
        for directory in obs.directories:
            print(
                f"  Directory {display(directory.relative_path)}: "
                f"{_preview_counts(directory.counts)}"
            )
        relative_links = sum(c.relative_link_warning for c in obs.contents)
        if relative_links:
            print(f"  Warning: Relative symbolic link targets may change meaning: {relative_links}")
        for content in obs.contents:
            if verbose or content.status in {"conflict", "failure"}:
                print(f"    {content.status}: {display(content.relative_path)}")
        for failure in obs.failures:
            seen_failures.add((failure.path, failure.reason))
    for change in plan.renumberings:
        print(f"Proposed renumbering: {display(change.source)} -> {display(change.destination)}")
    seen_failures.update((f.path, f.reason) for f in plan.failures)
    for path, reason in sorted(seen_failures):
        print(f"Blocked/failure: {display(path)}: {display(reason)}")


def print_operation(operation, *, placements=False):
    data = operation.data
    print(f"Operation: {operation.path.stem}")
    print(f"Source: {display(data['cli']['source_scope'])}")
    print(f"Destination: {display(data['destination_root'])}")
    print(f"Hierarchy: {display(data['cli']['destination_hierarchy'])}")
    print(f"Action: {operation.action}; started: {display(data['cli']['started_at'])}")
    print(
        f"Status: {operation.status}; observations complete: "
        f"{operation.completed}/{len(data['observations'])}"
    )
    print(f"Resume: seestar-toolkit reorganise --resume {operation.path.stem}")
    if placements:
        print("Recorded recovery preview; original placements will be verified before execution.")
        for row in data["observations"]:
            print(
                f"  {display(row['source'])} -> {display(row['destination'])}: "
                f"{display(row['status'])}"
            )
        for row in data["renumber"]:
            print(
                f"  Recorded renumbering: {display(row['source'])} -> {display(row['destination'])}"
            )


CONTENT_OUTCOMES = (
    "transferred",
    "identical",
    "identical_link",
    "destination_only",
    "conflicting",
    "overwritten",
    "versioned",
    "ignored",
    "failed",
    "incomplete",
    "cancelled",
)
OBSERVATION_OUTCOMES = (
    "complete",
    "previously_completed",
    "recovered",
    "failed",
    "incomplete",
    "cancelled",
    "skipped",
    "intervention_required",
    "authorisation_required",
)


def _counts(counts, outcomes=CONTENT_OUTCOMES):
    return ", ".join(f"{key}={counts[key]}" for key in outcomes)


def _rows(item):
    execution = item.execution
    if execution is None or execution.reconciliation is None:
        return item.evidence
    return tuple(
        dict(
            source=str(row.source) if row.source else None,
            destination=str(row.destination),
            outcome=row.outcome,
            kind=row.kind,
            diagnostic=row.diagnostic,
            warnings=row.evidence.metadata_warnings if row.evidence else (),
            metadata_differences=row.evidence.metadata_differences if row.evidence else (),
            relative_link_warning=row.evidence.relative_link_warning if row.evidence else False,
            publication=row.evidence.publication if row.evidence else None,
        )
        for row in execution.reconciliation.items
    )


def print_result(result, *, verbose=False):
    print(
        "Execution results (content counts are result entries; directories may represent subtrees)."
    )
    observations, current, previous = Counter(), Counter(), Counter()
    warnings = set(getattr(result, "warnings", ()))
    for item in result.items:
        observations[item.outcome] += 1
        print(f"Observation {display(item.source)} -> {display(item.destination)}: {item.outcome}")
        rows = _rows(item)
        counts = Counter(row["outcome"] for row in rows)
        recorded = item.execution is None and bool(item.evidence)
        (previous if recorded else current).update(counts)
        print(f"  {'Recorded' if recorded else 'Executed'} content: {_counts(counts)}")
        directories = defaultdict(Counter)
        metadata_differences = Counter()
        links = 0
        for row in rows:
            target = Path(row["destination"])
            try:
                directory = target.parent.relative_to(item.destination)
            except ValueError:
                directory = target.parent
            directories[directory][row["outcome"]] += 1
            warnings.update(row.get("warnings", ()))
            if row.get("metadata_differences"):
                metadata_differences.update(row["metadata_differences"])
            links += row.get("kind") == "symlink"
            if row.get("relative_link_warning"):
                warnings.add("Relative symbolic link targets may change meaning after relocation")
            if row.get("publication") == "exclusive_create_stream":
                warnings.add(
                    "Reduced publication used: incomplete bytes may be visible at the final name"
                )
            if row.get("diagnostic"):
                print(f"  Content failure: {display(row['diagnostic'])}")
            if verbose or row["outcome"] in {"conflicting", "failed", "incomplete", "cancelled"}:
                print(f"    {row['outcome']}: {display(row['destination'])}")
        for directory, values in sorted(directories.items()):
            print(f"  Directory {display(directory)}: {_counts(values)}")
        if links:
            print(f"  Symbolic-link result entries: {links}")
        if metadata_differences:
            print(
                "  Metadata differences (separate from content conflicts; "
                "destination metadata retained): "
                + ", ".join(
                    f"{display(key)}={value}" for key, value in sorted(metadata_differences.items())
                )
            )
        if recorded and any("metadata_differences" not in row for row in rows):
            print("  Historical metadata differences unavailable in this older record.")
        if item.execution is not None:
            if item.execution.marker is not None:
                print(f"  Source marker: {display(item.execution.marker)}")
            if item.execution.removed:
                print(f"  Source entries removed: {len(item.execution.removed)}")
        if item.diagnostic:
            print(f"  Diagnostic: {display(item.diagnostic)}")
    for source, destination in getattr(result, "renumbered", ()):
        print(f"Renumbered: {display(source)} -> {display(destination)}")
    for artifact in getattr(result, "artifacts", ()):
        print(f"Retained artifact requiring intervention: {display(artifact)}")
    for warning in sorted(warnings):
        print(f"Warning: {display(warning)}")
    print(f"Overall observations: {_counts(observations, OBSERVATION_OUTCOMES)}")
    print(f"Overall executed content: {_counts(current)}")
    if previous:
        print(f"Previously recorded content (not new transfers): {_counts(previous)}")
    if result.cancelled:
        print("Cancelled; completed work preserved.")
    if result.record.exists():
        print_retained(result.record)
    else:
        print("Recovery record removed after full success.")


def print_retained(record):
    print(f"Recovery record retained: {display(record)}")
    print(f"Resume: seestar-toolkit reorganise --resume {record.stem}")
