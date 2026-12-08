"""No-follow filesystem inspection shared by reorganisation foundations.

Requires POSIX dir_fd, O_NOFOLLOW and O_DIRECTORY support (validated on macOS).
Pinned directory descriptors prevent symlink redirection; they do not lock the
namespace. Concurrent renames, mounts, writes and hostile filesystem providers
remain unsupported. Rechecks narrow races but cannot make a tree transactional.
"""

from __future__ import annotations

import hashlib
import os
import stat
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from .reorganisation_execution_models import (
    ExecutionDiagnostic,
    FoundationError,
    FoundationStatus,
    PathEvidence,
    PlanExecutionEvidence,
)
from .reorganisation_inventory import require_plain_path

if TYPE_CHECKING:
    from .config import ArchiveConfig
    from .reorganisation_models import ReorganisationPlan


@dataclass(frozen=True, slots=True)
class ArchiveBoundaries:
    source_root: Path
    destination_root: Path

    def validate(self) -> None:
        for root in (self.source_root, self.destination_root):
            _absolute(root)
            try:
                require_plain_path(root)
                if root.exists() and not root.is_dir():
                    raise ValueError("Archive root must be a directory")
            except ValueError as error:
                raise FoundationError(FoundationStatus.UNSAFE_PATH, root, str(error)) from error
        if self.source_root.is_relative_to(self.destination_root) or (
            self.destination_root.is_relative_to(self.source_root)
        ):
            raise FoundationError(
                FoundationStatus.UNSAFE_PATH,
                self.destination_root,
                "Archive roots must be separate and non-overlapping",
            )
        if self.source_root.exists() and self.destination_root.exists():
            a, b = self.source_root.stat(), self.destination_root.stat()
            if (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino):
                raise FoundationError(
                    FoundationStatus.UNSAFE_PATH,
                    self.destination_root,
                    "Archive roots alias",
                )


def _absolute(path: Path) -> None:
    if not path.is_absolute() or ".." in path.parts:
        raise FoundationError(
            FoundationStatus.UNSAFE_PATH, path, "Absolute path without '..' required"
        )


@contextmanager
def open_directory(path: Path):
    """Walk from / using no-follow directory opens, closing every descriptor."""
    _absolute(path)
    descriptor = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        current = Path(path.anchor)
        for component in path.parts[1:]:
            current /= component
            info = os.stat(component, dir_fd=descriptor, follow_symlinks=False)
            if not stat.S_ISDIR(info.st_mode):
                raise FoundationError(
                    FoundationStatus.UNSAFE_PATH,
                    current,
                    "Ancestor is not a plain directory",
                )
            following = os.open(
                component,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=descriptor,
            )
            os.close(descriptor)
            descriptor = following
            opened = os.fstat(descriptor)
            if (info.st_dev, info.st_ino) != (opened.st_dev, opened.st_ino):
                raise FoundationError(FoundationStatus.STALE_PLAN, current, "Directory replaced")
        yield descriptor
    finally:
        os.close(descriptor)


@contextmanager
def open_parent(root: Path, path: Path):
    _absolute(root)
    _absolute(path)
    if path == root or not path.is_relative_to(root):
        raise FoundationError(FoundationStatus.UNSAFE_PATH, path, "Path escapes archive boundary")
    with open_directory(path.parent) as descriptor:
        yield descriptor


def check_parent(path: Path, descriptor: int) -> None:
    """Detect namespace changes before/after publication; this is not locking."""
    with open_directory(path.parent) as current:
        a, b = os.fstat(current), os.fstat(descriptor)
        if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
            raise FoundationError(
                FoundationStatus.STALE_PLAN, path.parent, "Parent replaced or moved"
            )


def _metadata(path: Path, info: os.stat_result) -> PathEvidence:
    kind = (
        "file"
        if stat.S_ISREG(info.st_mode)
        else "directory"
        if stat.S_ISDIR(info.st_mode)
        else "symlink"
        if stat.S_ISLNK(info.st_mode)
        else "unsupported"
    )
    return PathEvidence(
        path,
        kind,
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def hash_descriptor(descriptor: int) -> str:
    """Stream SHA-256 on an already validated, pinned regular file descriptor.

    execution.sha256_file opens a pathname and follows links, so is unsuitable
    at this boundary. Existing inventory hashes are reused in plan snapshots.
    """
    os.lseek(descriptor, 0, os.SEEK_SET)
    digest = hashlib.sha256()
    while chunk := os.read(descriptor, 1024 * 1024):
        digest.update(chunk)
    return digest.hexdigest()


def read_entry(parent: int, path: Path, *, hash_contents: bool = False) -> PathEvidence:
    before = _metadata(path, os.stat(path.name, dir_fd=parent, follow_symlinks=False))
    result = before
    if before.kind == "symlink":
        result = replace(before, link_target=os.readlink(path.name, dir_fd=parent))
    elif before.kind == "file" and hash_contents:
        descriptor = os.open(
            path.name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=parent,
        )
        try:
            if _metadata(path, os.fstat(descriptor)) != before:
                raise FoundationError(
                    FoundationStatus.STALE_PLAN, path, "File replaced before read"
                )
            result = replace(before, sha256=hash_descriptor(descriptor))
            if _metadata(path, os.fstat(descriptor)) != before:
                raise FoundationError(FoundationStatus.STALE_PLAN, path, "File changed during read")
        finally:
            os.close(descriptor)
    after = _metadata(path, os.stat(path.name, dir_fd=parent, follow_symlinks=False))
    if before != after:
        raise FoundationError(FoundationStatus.STALE_PLAN, path, "Entry changed during inspection")
    return result


def inspect_path(root: Path, path: Path) -> PathEvidence:
    """Capture stable regular-file SHA-256 or exact stored link text, without writes.

    Raises FoundationError/OSError for callers collecting multi-path diagnostics.
    Unsupported entries are returned as evidence, never opened.
    """
    with open_parent(root, path) as parent:
        result = read_entry(parent, path, hash_contents=True)
        check_parent(path, parent)
        return result


def capture_plan_evidence(plan: ReorganisationPlan, config: ArchiveConfig) -> PlanExecutionEvidence:
    """Record namespace identity, reusing inventories instead of hashing twice.

    Conservatively snapshots both entire roots, including unrelated entries.
    Links are recorded without traversing targets. Failed snapshots block future
    execution but do not change the established planning/preview diagnostics.
    """
    entries, diagnostics = [], []
    hashes = {
        obs.source / item.relative_path: item.source.sha256
        for obs in plan.observations
        for item in obs.contents
        if item.source is not None
    }
    hashes.update(
        {
            obs.source / item.relative_path: item.sha256
            for obs in plan.destination_observations
            for item in obs.inventory.items
        }
    )

    def visit(path: Path, parent: int) -> None:
        try:
            item = read_entry(parent, path)
            entries.append(replace(item, sha256=hashes.get(path)))
            if item.kind == "unsupported":
                raise FoundationError(
                    FoundationStatus.UNSUPPORTED_CONTENT, path, "Unsupported object"
                )
            if item.kind == "directory":
                with open_directory(path) as directory:
                    for name in sorted(os.listdir(directory)):
                        visit(path / name, directory)
                if read_entry(parent, path) != item:
                    raise FoundationError(FoundationStatus.STALE_PLAN, path, "Directory changed")
        except (OSError, FoundationError) as error:
            diagnostics.append(
                ExecutionDiagnostic(
                    error.status
                    if isinstance(error, FoundationError)
                    else FoundationStatus.FILESYSTEM_FAILURE,
                    path,
                    "snapshot",
                    str(error),
                )
            )

    for root in (plan.source_root, plan.destination_root):
        if root is None:
            continue
        try:
            _absolute(root)
            with open_directory(root.parent) as parent:
                try:
                    os.stat(root.name, dir_fd=parent, follow_symlinks=False)
                except FileNotFoundError:
                    entries.append(PathEvidence(root, "missing"))
                else:
                    visit(root, parent)
        except (OSError, FoundationError) as error:
            # A missing destination ancestor is legitimate; record the absent root.
            if isinstance(error, FileNotFoundError) and root == plan.destination_root:
                entries.append(PathEvidence(root, "missing"))
            else:
                diagnostics.append(
                    ExecutionDiagnostic(
                        error.status
                        if isinstance(error, FoundationError)
                        else FoundationStatus.FILESYSTEM_FAILURE,
                        root,
                        "snapshot",
                        str(error),
                    )
                )
    return PlanExecutionEvidence(config, tuple(entries), tuple(diagnostics))
