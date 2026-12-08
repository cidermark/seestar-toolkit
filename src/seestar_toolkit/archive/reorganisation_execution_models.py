"""Small internal evidence/results for ENH-008b filesystem foundations."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .config import ArchiveConfig


class FoundationStatus(Enum):
    AUTHORISATION_REQUIRED = "authorisation_required"
    VERIFIED = "verified"
    IDENTICAL = "identical"
    STALE_PLAN = "stale_plan"
    UNSAFE_PATH = "unsafe_path"
    UNSUPPORTED_CONTENT = "unsupported_content"
    COLLISION = "collision"
    VERIFICATION_FAILURE = "verification_failure"
    FILESYSTEM_FAILURE = "filesystem_failure"
    INCOMPLETE = "incomplete"


@dataclass(frozen=True, slots=True)
class ExecutionDiagnostic:
    status: FoundationStatus
    path: Path
    operation: str
    reason: str


@dataclass(frozen=True, slots=True)
class PathEvidence:
    """No-follow identity and optional content evidence for one absolute path."""

    path: Path
    kind: str
    device: int = 0
    inode: int = 0
    mode: int = 0
    links: int = 0
    size: int = 0
    mtime_ns: int = 0
    ctime_ns: int = 0
    sha256: str | None = None
    link_target: str | None = None


@dataclass(frozen=True, slots=True)
class PlanExecutionEvidence:
    config: ArchiveConfig
    entries: tuple[PathEvidence, ...]
    diagnostics: tuple[ExecutionDiagnostic, ...] = ()


@dataclass(frozen=True, slots=True)
class FoundationResult:
    status: FoundationStatus
    diagnostics: tuple[ExecutionDiagnostic, ...] = ()
    source: Path | None = None
    destination: Path | None = None
    source_sha256: str | None = None
    destination_sha256: str | None = None
    destination_verified: bool = False
    relative_link_warning: bool = False
    temporary_path: Path | None = None
    publication: str | None = None
    metadata_verified: bool = False
    metadata_warnings: tuple[str, ...] = ()
    metadata_differences: tuple[str, ...] = ()


class FoundationError(Exception):
    def __init__(self, status: FoundationStatus, path: Path, reason: str):
        super().__init__(reason)
        self.status = status
        self.path = path
