"""Execution-only capability probes and metadata foundations. Never called by planning.

Probes demonstrate current operations at one destination directory, not future
behaviour or compatibility of every mount of a filesystem type. Callers must
preflight every relevant location before observation changes. No portable Python
exclusive rename is available; unvalidated native rename bindings are not used.
"""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .reorganisation_execution_models import ExecutionDiagnostic, FoundationError, FoundationStatus
from .reorganisation_safety import ArchiveBoundaries, check_parent, open_directory


@dataclass(frozen=True, slots=True)
class DestinationCapabilities:
    directory: Path
    device: int
    inode: int
    hard_links: bool
    symbolic_links: bool
    timestamps: bool
    diagnostics: tuple[ExecutionDiagnostic, ...] = ()
    timestamp_quantum: int = 1
    warning: str = (
        "Exclusive staged publication is unavailable. Explicit authorisation allows "
        "exclusive creation followed by streaming: incomplete bytes may be visible "
        "at the final name during copying or after interruption. SHA-256, metadata "
        "verification, no-overwrite and path safety remain mandatory; source is retained."
    )


def _probe_destination(boundaries: ArchiveBoundaries, directory: Path) -> DestinationCapabilities:
    """Probe an existing plain directory; no observation or user entry is changed."""
    boundaries.validate()
    if not directory.is_relative_to(boundaries.destination_root):
        raise FoundationError(FoundationStatus.UNSAFE_PATH, directory, "Probe escapes destination")
    diagnostics = []
    hard_links = symbolic_links = timestamps = False
    quantum = 1
    with open_directory(directory) as parent:
        identity = os.fstat(parent)
        name = f".seestar-probe-{uuid4().hex}"
        os.mkdir(name, mode=0o700, dir_fd=parent)
        try:
            with open_directory(directory / name) as probe:
                fd = os.open("file", os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600, dir_fd=probe)
                try:
                    samples = (2_123_456_789, 5_876_543_219, 8_345_678_123)
                    observed = []
                    for value in samples:
                        os.utime(fd, ns=(value, value))
                        observed.append(os.fstat(fd).st_mtime_ns)
                    # Accept only an observed deterministic truncation grid, never
                    # a broad delta tolerance. Unknown/rounding schemes fail closed.
                    for candidate in (1, 1000, 1_000_000, 10_000_000, 1_000_000_000, 2_000_000_000):
                        if observed == [v // candidate * candidate for v in samples]:
                            quantum = candidate
                            timestamps = True
                            break
                except OSError as error:
                    diagnostics.append(
                        ExecutionDiagnostic(
                            FoundationStatus.FILESYSTEM_FAILURE,
                            directory,
                            "probe_timestamp",
                            str(error),
                        )
                    )
                finally:
                    os.close(fd)
                for operation in ("link", "symlink"):
                    try:
                        if operation == "link":
                            os.link(
                                "file",
                                "hard",
                                src_dir_fd=probe,
                                dst_dir_fd=probe,
                                follow_symlinks=False,
                            )
                            hard_links = True
                        else:
                            os.symlink("missing", "symbolic", dir_fd=probe)
                            symbolic_links = os.readlink("symbolic", dir_fd=probe) == "missing"
                    except OSError as error:
                        diagnostics.append(
                            ExecutionDiagnostic(
                                FoundationStatus.FILESYSTEM_FAILURE,
                                directory,
                                f"probe_{operation}",
                                str(error),
                            )
                        )
        finally:
            try:
                with open_directory(directory / name) as probe:
                    entries = os.listdir(probe)
                    if set(entries) - {"file", "hard", "symbolic"}:
                        raise OSError("Unrecognised probe entries; artifacts retained")
                    for entry in entries:
                        os.unlink(entry, dir_fd=probe)
                os.rmdir(name, dir_fd=parent)
            except (OSError, FoundationError) as error:
                diagnostics.append(
                    ExecutionDiagnostic(
                        FoundationStatus.INCOMPLETE, directory / name, "probe_cleanup", str(error)
                    )
                )
        check_parent(directory / name, parent)
    return DestinationCapabilities(
        directory,
        identity.st_dev,
        identity.st_ino,
        hard_links,
        symbolic_links,
        timestamps,
        tuple(diagnostics),
        quantum,
    )


@dataclass(frozen=True, slots=True)
class FilesystemMetadata:
    atime_ns: int
    mtime_ns: int
    mode: int


def inspect_metadata(descriptor: int) -> FilesystemMetadata:
    """Inspect pinned regular files or directories; no link target traversal."""
    info = os.fstat(descriptor)
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        raise OSError("Metadata descriptor must be a regular file or directory")
    return FilesystemMetadata(info.st_atime_ns, info.st_mtime_ns, stat.S_IMODE(info.st_mode))


def preserve_metadata(
    source: FilesystemMetadata, destination: int, quantum: int = 1
) -> tuple[str, ...]:
    """Reusable file/new-directory primitive; caller controls directory merge policy.

    Exact nanoseconds or a probed deterministic truncation grid is required.
    Unrecognised precision fails safely; no tolerance is guessed. Ownership and
    ACLs are not copied. Special permission bits are excluded.
    """
    warnings = ["creation_time: unsupported", "acl: excluded for security/portability"]
    try:
        os.fchmod(destination, source.mode & 0o777)
    except OSError as error:
        warnings.append(f"permissions: failed: {error}")
    if source.mode & 0o7000:
        warnings.append("permissions: special bits excluded for security")
    os.utime(destination, ns=(source.atime_ns, source.mtime_ns))
    if os.fstat(destination).st_mtime_ns != source.mtime_ns // quantum * quantum:
        raise OSError(
            "Mandatory modification time cannot be represented exactly; precision unsupported"
        )
    return tuple(warnings)


def preserve_xattrs(source: int, destination: int) -> tuple[str, ...]:
    warnings = []
    try:
        for name in os.listxattr(source):
            if name.startswith(("com.apple.", "security.", "system.")):
                warnings.append(f"xattr {name}: excluded for security")
                continue
            try:
                value = os.getxattr(source, name)
                os.setxattr(destination, name, value)
                if os.getxattr(destination, name) != value:
                    raise OSError("attribute verification mismatch")
            except OSError as error:
                warnings.append(f"xattr {name}: failed: {error}")
    except (AttributeError, OSError) as error:
        warnings.append(f"xattrs: unsupported or failed: {error}")
    return tuple(warnings)


def probe_destination(boundaries: ArchiveBoundaries, directory: Path) -> DestinationCapabilities:
    """Structured preflight failure; callers must inspect diagnostics and capabilities."""
    try:
        return _probe_destination(boundaries, directory)
    except (OSError, FoundationError) as error:
        diagnostic = ExecutionDiagnostic(
            error.status
            if isinstance(error, FoundationError)
            else FoundationStatus.FILESYSTEM_FAILURE,
            directory,
            "probe",
            str(error),
        )
        return DestinationCapabilities(directory, 0, 0, False, False, False, (diagnostic,))
