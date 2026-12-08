"""Immutable recognition and preview evidence for existing-archive reorganisation."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from .reorganisation_execution_models import PlanExecutionEvidence


@dataclass(frozen=True, slots=True)
class ReorganisationFailure:
    path: Path
    reason: str


@dataclass(frozen=True, slots=True)
class ContentItem:
    """One lstat inventory entry. Links retain their stored text, never a target stat."""

    relative_path: Path
    kind: str
    sha256: str | None = None
    link_target: str | None = None
    size: int = 0
    failure: str | None = None


@dataclass(frozen=True, slots=True)
class ObservationInventory:
    directory: Path
    items: tuple[ContentItem, ...]
    # Identity uses original filenames, independent of the historical/current layout.
    originals: tuple[tuple[str, str], ...]
    failures: tuple[ReorganisationFailure, ...] = ()


@dataclass(frozen=True, slots=True)
class ContentComparison:
    relative_path: Path
    status: str
    source: ContentItem | None
    destination: ContentItem | None
    relative_link_warning: bool = False


@dataclass(frozen=True, slots=True)
class IdentityComparison:
    source: Path
    destination: Path
    result: str


@dataclass(frozen=True, slots=True)
class Renumbering:
    source: Path
    destination: Path


@dataclass(frozen=True, slots=True)
class PreviewCounts:
    observations: int = 0
    directories: int = 0
    regular_files: int = 0
    symbolic_links: int = 0
    source_only: int = 0
    destination_only: int = 0
    identical_files: int = 0
    identical_links: int = 0
    conflicts: int = 0
    failures: int = 0
    proposed_transfers: int = 0
    renumberings: int = 0


def content_counts(items: tuple[ContentComparison, ...]) -> PreviewCounts:
    statuses = Counter(item.status for item in items)
    kinds = Counter((item.source or item.destination).kind for item in items)
    return PreviewCounts(
        directories=kinds["directory"],
        regular_files=kinds["file"],
        symbolic_links=kinds["symlink"],
        source_only=statuses["source_only"],
        destination_only=statuses["destination_only"],
        identical_files=statuses["identical_file"],
        identical_links=statuses["identical_link"],
        conflicts=statuses["conflict"],
        failures=statuses["failure"],
        proposed_transfers=statuses["source_only"],
    )


@dataclass(frozen=True, slots=True)
class DirectoryPreview:
    relative_path: Path
    counts: PreviewCounts


@dataclass(frozen=True, slots=True)
class ObservationPreview:
    source: Path
    destination: Path | None
    existing_destination: Path | None
    captured_at: datetime | None
    identity: str
    contents: tuple[ContentComparison, ...]
    failures: tuple[ReorganisationFailure, ...] = ()

    @property
    def counts(self) -> PreviewCounts:
        counts = content_counts(self.contents)
        if self.destination is None:
            return replace(counts, proposed_transfers=0)
        return counts

    @property
    def directories(self) -> tuple[DirectoryPreview, ...]:
        """Inclusive subtree counts; the observation root is represented by '.'."""
        paths = {
            Path("."),
            *(
                item.relative_path
                for item in self.contents
                if (item.source or item.destination).kind == "directory"
            ),
        }
        return tuple(
            DirectoryPreview(
                path,
                replace(
                    content_counts(
                        tuple(
                            item
                            for item in self.contents
                            if item.relative_path.is_relative_to(path)
                        )
                    ),
                    proposed_transfers=0,
                )
                if self.destination is None
                else content_counts(
                    tuple(item for item in self.contents if item.relative_path.is_relative_to(path))
                ),
            )
            for path in sorted(paths)
        )


@dataclass(frozen=True, slots=True)
class DestinationObservationPreview:
    source: Path
    destination: Path | None
    captured_at: datetime | None
    inventory: ObservationInventory


@dataclass(frozen=True, slots=True)
class ReorganisationPlan:
    selection: Path
    source_root: Path | None
    destination_root: Path
    source_hierarchy: str | None
    destination_hierarchy: str
    observations: tuple[ObservationPreview, ...] = ()
    identities: tuple[IdentityComparison, ...] = ()
    renumberings: tuple[Renumbering, ...] = ()
    failures: tuple[ReorganisationFailure, ...] = ()
    existing_observations: tuple[Path, ...] = ()
    destination_observations: tuple[DestinationObservationPreview, ...] = ()
    execution_evidence: PlanExecutionEvidence | None = None

    @property
    def summary(self) -> PreviewCounts:
        counts = content_counts(tuple(item for obs in self.observations for item in obs.contents))
        return PreviewCounts(
            observations=len(self.observations),
            directories=counts.directories,
            regular_files=counts.regular_files,
            symbolic_links=counts.symbolic_links,
            source_only=counts.source_only,
            destination_only=counts.destination_only,
            identical_files=counts.identical_files,
            identical_links=counts.identical_links,
            conflicts=counts.conflicts,
            failures=len(self.failures),
            proposed_transfers=sum(obs.counts.proposed_transfers for obs in self.observations),
            renumberings=len(self.renumberings),
        )
