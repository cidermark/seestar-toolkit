"""Non-destructive existing-archive reorganisation planning (ENH-008a only).

No ingestion, reconstruction, transfer, renaming, index rebuilding or write probes
occur here. A plan is inspection evidence, not permission for future execution;
execution will need to revalidate filesystem state and resolve genuine conflicts.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from .config import ArchiveConfig
from .exceptions import ArchivePlanningConfigurationError
from .planning import _template_tokens, _validate_config
from .planning_models import ArchivePlanningConfig
from .reorganisation_inventory import compare_contents, compare_identity, require_plain_path
from .reorganisation_models import (
    DestinationObservationPreview,
    IdentityComparison,
    ObservationPreview,
    Renumbering,
    ReorganisationFailure,
    ReorganisationPlan,
)
from .reorganisation_recognition import (
    RecognisedArchive,
    destination_group,
    discover_archive,
    recognise_archive,
    recognise_source,
)
from .reorganisation_safety import capture_plan_evidence


def plan_archive_reorganisation(
    source: str | Path,
    destination: str | Path,
    *,
    hierarchy_template: str | None = None,
    source_archive_root: str | Path | None = None,
    source_hierarchy: str | None = None,
    config: ArchiveConfig | None = None,
) -> ReorganisationPlan:
    """Recognise complete archives and return an immutable, read-only preview.

    ``source`` may select a root, hierarchy directory or observation. Explicit
    root/hierarchy information resolves ambiguous source boundaries; none is
    guessed. Destination hierarchy uses the explicit argument then configuration.
    Invalid archive requests return path-specific failures and no transfer plan.
    Observation failures retain inventories and block numbering in affected groups.
    Conflicts are evidence only; no conflict policy is selected by this interface.
    """
    selected, dest = Path(source).absolute(), Path(destination).absolute()
    root = Path(source_archive_root).absolute() if source_archive_root is not None else None
    settings = config if config is not None else ArchiveConfig()
    template = hierarchy_template if hierarchy_template is not None else settings.hierarchy
    plan = ReorganisationPlan(selected, root, dest, source_hierarchy, template)
    failure_path = dest
    try:
        require_plain_path(dest)
        tokens = _template_tokens(template)
        _validate_config(
            ArchivePlanningConfig(
                dest,
                template,
                settings.saved_locations,
                observation_date_policy=settings.observation_date_policy,
            )
        )
        failure_path = selected
        archive = recognise_source(selected, root, source_hierarchy)
        plan = replace(plan, source_root=archive.root, source_hierarchy=archive.hierarchy)
        failure_path = dest
        if dest.is_relative_to(archive.root) or archive.root.is_relative_to(dest):
            raise ValueError(
                "Source and destination archive roots must be separate and non-overlapping"
            )
        if dest.exists():
            if not dest.is_dir():
                raise ValueError("Destination archive root is not a directory")
            _, paths, _ = discover_archive(dest)
            existing = (
                recognise_archive(dest, template)
                if paths
                else RecognisedArchive(
                    dest,
                    tokens,
                    (),
                    (),
                )
            )
        else:
            existing = RecognisedArchive(dest, tokens, (), ())
        planned = _plan_observations(plan, archive, existing, tokens, settings)
        return replace(planned, execution_evidence=capture_plan_evidence(planned, settings))
    except (OSError, ValueError, ArchivePlanningConfigurationError) as error:
        return replace(
            plan,
            failures=(
                ReorganisationFailure(
                    Path(getattr(error, "filename", None) or failure_path), str(error)
                ),
            ),
        )


def _plan_observations(
    plan: ReorganisationPlan,
    archive: RecognisedArchive,
    existing: RecognisedArchive,
    tokens: tuple[str, ...],
    settings: ArchiveConfig,
) -> ReorganisationPlan:
    incoming = tuple(
        item for item in archive.observations if item.path.is_relative_to(plan.selection)
    )
    failures = [
        failure for item in (*incoming, *existing.observations) for failure in item.failures
    ]
    comparisons, previews, groups = [], [], defaultdict(list)
    blocked_groups, matched = set(), set()
    # Include the entire destination in chronology, even outside incoming branches.
    for item in existing.observations:
        group = item.path.parent.relative_to(existing.root).parts
        groups[group].append(item)
        if item.failures:
            blocked_groups.add(group)

    for item in incoming:
        group = None
        problems = list(item.failures)
        try:
            group = destination_group(archive, item, tokens, settings)
        except (OSError, ValueError) as error:
            failure = ReorganisationFailure(item.path, str(error))
            problems.append(failure)
            failures.append(failure)
        identities = []
        for candidate in existing.observations:
            identity = compare_identity(item.inventory, candidate.inventory)
            comparisons.append(IdentityComparison(item.path, candidate.path, identity))
            if identity != "different":
                identities.append((identity, candidate))
        same = [candidate for identity, candidate in identities if identity == "identical"]
        uncertain = [candidate for identity, candidate in identities if identity != "identical"]
        identity = "different"
        match = None
        if compare_identity(item.inventory, item.inventory) == "unestablished":
            identity = "unestablished"
        elif len(same) > 1 or uncertain:
            identity = (
                "ambiguous"
                if any(i == "ambiguous" for i, _ in identities) or same
                else "unestablished"
            )
        elif same:
            match = same[0]
            identity = "identical"
            if match.path in matched or group != match.path.parent.relative_to(existing.root).parts:
                identity = "ambiguous"
                match = None
            else:
                matched.add(match.path)
        if identity in {"ambiguous", "unestablished"}:
            failure = ReorganisationFailure(
                item.path,
                f"Observation identity is {identity}; automatic placement requires review",
            )
            problems.append(failure)
            failures.append(failure)
        contents = compare_contents(item.inventory, match.inventory if match else None)
        previews.append(
            ObservationPreview(
                item.path,
                None,
                match.path if match else None,
                item.captured_at,
                identity,
                contents,
                tuple(problems),
            )
        )
        if group is None:
            continue
        if problems:
            blocked_groups.add(group)
        if match is None:
            groups[group].append(item)

    destinations, renumberings = {}, []
    existing_paths = {item.path for item in existing.observations}
    for group, members in sorted(groups.items()):
        if group in blocked_groups:
            continue
        # Established timestamp precedence and UTC normalisation are applied during
        # recognition. Equal times retain existing numeric order, then source paths.
        ordered = sorted(
            members,
            key=lambda item: (
                item.captured_at,
                0 if item.path.is_relative_to(existing.root) else 1,
                int(item.path.name.removesuffix("_copied").split("_")[1]),
                item.path.as_posix(),
            ),
        )
        width = max(2, len(str(len(ordered))))
        for number, item in enumerate(ordered, start=1):
            suffix = (
                "_copied"
                if item.path in existing_paths and item.path.name.endswith("_copied")
                else ""
            )
            if (
                item.path in existing_paths
                and int(item.path.name.removesuffix("_copied").split("_")[1]) == number
            ):
                target = item.path
            else:
                target = existing.root.joinpath(*group, f"observation_{number:0{width}d}{suffix}")
            try:
                require_plain_path(target)
                # Unrelated files/directories must not be replaced by planned paths.
                if target.exists() and target not in existing_paths:
                    raise ValueError(
                        f"Proposed destination is occupied by unrelated content: {target}"
                    )
            except (OSError, ValueError) as error:
                failures.append(ReorganisationFailure(target, str(error)))
                blocked_groups.add(group)
                break
            destinations[item.path] = target
            if item.path.is_relative_to(existing.root) and item.path != target:
                renumberings.append(Renumbering(item.path, target))
        if group in blocked_groups:
            for item in members:
                destinations.pop(item.path, None)
            renumberings[:] = [
                r for r in renumberings if r.source.parent.relative_to(existing.root).parts != group
            ]

    previews = tuple(
        replace(item, destination=destinations.get(item.existing_destination or item.source))
        for item in previews
    )
    return replace(
        plan,
        observations=previews,
        identities=tuple(comparisons),
        renumberings=tuple(renumberings),
        failures=tuple(failures),
        existing_observations=tuple(item.path for item in existing.observations),
        destination_observations=tuple(
            DestinationObservationPreview(
                item.path, destinations.get(item.path), item.captured_at, item.inventory
            )
            for item in existing.observations
        ),
    )
