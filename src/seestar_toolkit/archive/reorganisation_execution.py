"""ENH-008b Step 1: read-only revalidation and verified single-entry transfers.

These internal primitives never remove source entries, create parent directories,
resolve conflicts, or execute observations. Callers must supply inventory-backed
PathEvidence and existing plain destination parents. Verification results are
evidence at return time, not durable permission for a later deletion: a future
move primitive must freshly verify both entries immediately before removal.

Preferred publication uses same-directory hard-link creation. Explicitly
authorised fallback exclusively creates the final file then streams verified
staged bytes; partial data can be visible. Native symlink creation is exclusive.
No replace or overwrite operation is used. POSIX dir_fd/no-follow is required.
Concurrent archive writers are unsupported: descriptors and rechecks narrow, but
cannot eliminate, namespace/content races or guarantee power-loss durability.
"""

from __future__ import annotations

import os
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from .reorganisation_execution_models import (
    ExecutionDiagnostic,
    FoundationError,
    FoundationResult,
    FoundationStatus,
    PathEvidence,
)
from .reorganisation_models import ReorganisationPlan
from .reorganisation_preservation import (
    DestinationCapabilities,
    inspect_metadata,
    preserve_metadata,
    preserve_xattrs,
)
from .reorganisation_safety import (
    ArchiveBoundaries,
    capture_plan_evidence,
    check_parent,
    hash_descriptor,
    open_parent,
    read_entry,
)


def revalidate_plan(plan: ReorganisationPlan) -> FoundationResult:
    """Reject changed namespace/content/identity/numbering evidence without writes.

    Reuses the approved planner and its original configuration to repeat identity,
    hierarchy, timestamp, whole-destination and renumbering checks. Any failures
    block this preflight; later observation isolation is outside this primitive.
    """
    operation = "revalidate"
    try:
        if plan.source_root is None or plan.execution_evidence is None:
            raise FoundationError(
                FoundationStatus.STALE_PLAN, plan.selection, "Missing plan evidence"
            )
        ArchiveBoundaries(plan.source_root, plan.destination_root).validate()
        if plan.failures or any(
            obs.destination is None or obs.failures for obs in plan.observations
        ):
            raise FoundationError(
                FoundationStatus.STALE_PLAN, plan.selection, "Plan contains blockers"
            )
        evidence = plan.execution_evidence
        if evidence.diagnostics:
            return FoundationResult(evidence.diagnostics[0].status, evidence.diagnostics)
        snapshot = capture_plan_evidence(plan, evidence.config)
        if snapshot.diagnostics:
            return FoundationResult(snapshot.diagnostics[0].status, snapshot.diagnostics)
        before = {item.path: item for item in evidence.entries}
        after = {item.path: item for item in snapshot.entries}
        diagnostics = tuple(
            ExecutionDiagnostic(
                FoundationStatus.STALE_PLAN, path, operation, "Filesystem evidence changed"
            )
            for path in sorted(before.keys() | after.keys())
            if before.get(path) != after.get(path)
        )
        if diagnostics:
            return FoundationResult(FoundationStatus.STALE_PLAN, diagnostics)

        # Local import keeps the planner dependent only on read-only snapshot code.
        from .reorganisation import plan_archive_reorganisation

        current = plan_archive_reorganisation(
            plan.selection,
            plan.destination_root,
            hierarchy_template=plan.destination_hierarchy,
            source_archive_root=plan.source_root,
            source_hierarchy=plan.source_hierarchy,
            config=evidence.config,
        )
        if current.failures:
            return FoundationResult(
                FoundationStatus.STALE_PLAN,
                tuple(
                    ExecutionDiagnostic(
                        FoundationStatus.STALE_PLAN, failure.path, operation, failure.reason
                    )
                    for failure in current.failures
                ),
            )
        if current.execution_evidence is None or current.execution_evidence.diagnostics:
            raise FoundationError(
                FoundationStatus.STALE_PLAN, plan.selection, "Reinspection failed"
            )
        if replace(current, execution_evidence=None) != replace(plan, execution_evidence=None):
            raise FoundationError(
                FoundationStatus.STALE_PLAN,
                plan.selection,
                "Content, identity/boundaries, placement or numbering changed; replan required",
            )
        # Detect changes occurring during the repeated planner's inspections too.
        if current.execution_evidence.entries != evidence.entries:
            raise FoundationError(
                FoundationStatus.STALE_PLAN,
                plan.selection,
                "Filesystem changed during revalidation",
            )
        return FoundationResult(FoundationStatus.VERIFIED)
    except (OSError, FoundationError) as error:
        diagnostic = _diagnostic(error, plan.selection, operation)
        return FoundationResult(diagnostic.status, (diagnostic,))


def _diagnostic(error: Exception, path: Path, operation: str) -> ExecutionDiagnostic:
    filename = getattr(error, "filename", None)
    filesystem_path = Path(filename) if filename is not None else path
    if not filesystem_path.is_absolute():
        filesystem_path = path
    return ExecutionDiagnostic(
        error.status if isinstance(error, FoundationError) else FoundationStatus.FILESYSTEM_FAILURE,
        error.path if isinstance(error, FoundationError) else filesystem_path,
        operation,
        str(error),
    )


def _expected_source(parent: int, source: Path, expected: PathEvidence) -> PathEvidence:
    try:
        current = read_entry(parent, source, hash_contents=True)
    except FileNotFoundError as error:
        raise FoundationError(
            FoundationStatus.STALE_PLAN, source, "Expected source is missing"
        ) from error
    except OSError as error:
        raise FoundationError(FoundationStatus.FILESYSTEM_FAILURE, source, str(error)) from error
    if current.kind == "unsupported":
        raise FoundationError(
            FoundationStatus.UNSUPPORTED_CONTENT, source, "Unsupported source object"
        )
    if current != expected or (current.kind == "file" and expected.sha256 is None):
        raise FoundationError(
            FoundationStatus.STALE_PLAN, source, "Source differs from expected inventory evidence"
        )
    return current


def _destination(parent: int, path: Path, source: PathEvidence) -> PathEvidence | None:
    try:
        current = read_entry(parent, path)
    except FileNotFoundError:
        return None
    if (current.device, current.inode) == (source.device, source.inode):
        raise FoundationError(
            FoundationStatus.UNSAFE_PATH, path, "Source and destination alias the same object"
        )
    if current.kind == "unsupported":
        raise FoundationError(
            FoundationStatus.UNSUPPORTED_CONTENT, path, "Unsupported destination object"
        )
    return current


def verify_identical(
    boundaries: ArchiveBoundaries,
    source: Path,
    destination: Path,
    expected: PathEvidence,
) -> FoundationResult:
    """Verify SHA-256 or stored link text without changing either entry.

    This does not authorise deferred source removal or conflict resolution.
    """
    try:
        boundaries.validate()
        with (
            open_parent(boundaries.source_root, source) as source_parent,
            open_parent(
                boundaries.destination_root,
                destination,
            ) as destination_parent,
        ):
            first = _expected_source(source_parent, source, expected)
            if first.kind not in {"file", "symlink"}:
                raise FoundationError(
                    FoundationStatus.UNSUPPORTED_CONTENT,
                    source,
                    "Only files and links can be verified",
                )
            second = _destination(destination_parent, destination, first)
            if second is None:
                raise FoundationError(
                    FoundationStatus.VERIFICATION_FAILURE, destination, "Destination missing"
                )
            second = read_entry(destination_parent, destination, hash_contents=True)
            same = first.kind == second.kind and (
                (first.kind == "file" and first.sha256 == second.sha256)
                or (first.kind == "symlink" and first.link_target == second.link_target)
            )
            if not same:
                raise FoundationError(
                    FoundationStatus.COLLISION, destination, "Destination contents differ"
                )
            _expected_source(source_parent, source, expected)
            if read_entry(destination_parent, destination, hash_contents=True) != second:
                raise FoundationError(
                    FoundationStatus.STALE_PLAN,
                    destination,
                    "Destination changed during verification",
                )
            check_parent(source, source_parent)
            check_parent(destination, destination_parent)
            return FoundationResult(
                FoundationStatus.IDENTICAL,
                source=source,
                destination=destination,
                source_sha256=first.sha256,
                destination_sha256=second.sha256,
                destination_verified=True,
                relative_link_warning=_relative_link(first),
                metadata_differences=tuple(
                    name
                    for name in ("mtime_ns", "mode")
                    if getattr(first, name) != getattr(second, name)
                ),
            )
    except (OSError, FoundationError) as error:
        diagnostic = _diagnostic(error, destination, "verify_identical")
        return FoundationResult(
            diagnostic.status,
            (diagnostic,),
            source,
            destination,
            relative_link_warning=_relative_link(expected),
        )


def _relative_link(evidence: PathEvidence) -> bool:
    return (
        evidence.kind == "symlink"
        and evidence.link_target is not None
        and not os.path.isabs(evidence.link_target)
    )


def _copy_bytes(source: int, destination: int) -> None:
    os.lseek(source, 0, os.SEEK_SET)
    while chunk := os.read(source, 1024 * 1024):
        remaining = memoryview(chunk)
        while remaining:
            written = os.write(destination, remaining)
            if written <= 0:
                raise OSError("Transfer write made no progress")
            remaining = remaining[written:]


def copy_regular_file(
    boundaries: ArchiveBoundaries,
    source: Path,
    destination: Path,
    expected: PathEvidence,
    *,
    capabilities: DestinationCapabilities | None = None,
    allow_reduced_publication: bool = False,
) -> FoundationResult:
    """Copy one inventory-backed regular file, with exclusive verified publication.

    New files preserve mandatory modification time and safe supported permissions.
    Best-effort metadata limitations are returned separately from failures.
    """
    return _copy_entry(
        boundaries, source, destination, expected, "file", capabilities, allow_reduced_publication
    )


def copy_symbolic_link(
    boundaries: ArchiveBoundaries,
    source: Path,
    destination: Path,
    expected: PathEvidence,
    *,
    capabilities: DestinationCapabilities | None = None,
) -> FoundationResult:
    """Recreate exact stored link text, including dangling targets; never follow it."""
    return _copy_entry(boundaries, source, destination, expected, "symlink", capabilities)


def _copy_entry(
    boundaries: ArchiveBoundaries,
    source: Path,
    destination: Path,
    expected: PathEvidence,
    kind: str,
    capabilities: DestinationCapabilities | None = None,
    allow_reduced_publication: bool = False,
) -> FoundationResult:
    diagnostics = []
    warnings = ()
    publication = "hard_link"
    metadata_verified = False
    status, verified = FoundationStatus.VERIFIED, False
    staged_name, staged_identity = None, None
    stage_created = False
    destination_hash = None
    temporary_path = None
    fallback_created = False
    fallback_identity = None
    interruption = None
    with ExitStack() as stack:
        try:
            boundaries.validate()
            source_parent = stack.enter_context(open_parent(boundaries.source_root, source))
            destination_parent = stack.enter_context(
                open_parent(boundaries.destination_root, destination)
            )
            if capabilities is not None:
                info = os.fstat(destination_parent)
                if capabilities.directory != destination.parent or (
                    capabilities.device,
                    capabilities.inode,
                ) != (info.st_dev, info.st_ino):
                    raise FoundationError(
                        FoundationStatus.STALE_PLAN,
                        destination,
                        "Capabilities belong to another directory",
                    )
                if any(d.operation == "probe_cleanup" for d in capabilities.diagnostics):
                    raise FoundationError(
                        FoundationStatus.INCOMPLETE, destination, "Probe cleanup requires review"
                    )
                if kind == "symlink" and not capabilities.symbolic_links:
                    raise FoundationError(
                        FoundationStatus.UNSUPPORTED_CONTENT,
                        destination,
                        "Symbolic links unsupported",
                    )
                if kind == "file" and not capabilities.timestamps:
                    raise FoundationError(
                        FoundationStatus.UNSUPPORTED_CONTENT,
                        destination,
                        "Mandatory timestamp precision unsupported",
                    )
                if kind == "symlink" and not capabilities.hard_links:
                    publication = "symbolic_create"
                elif not capabilities.hard_links:
                    publication = "exclusive_create_stream"
                    if allow_reduced_publication is not True:
                        raise FoundationError(
                            FoundationStatus.AUTHORISATION_REQUIRED,
                            destination,
                            capabilities.warning,
                        )
                    warnings = (capabilities.warning,)
            try:
                source_before_read = os.stat(
                    source.name, dir_fd=source_parent, follow_symlinks=False
                )
            except FileNotFoundError as error:
                raise FoundationError(
                    FoundationStatus.STALE_PLAN, source, "Expected source missing"
                ) from error
            first = _expected_source(source_parent, source, expected)
            if first.kind != kind:
                raise FoundationError(
                    FoundationStatus.UNSUPPORTED_CONTENT, source, f"Expected {kind} source"
                )
            if _destination(destination_parent, destination, first) is not None:
                raise FoundationError(
                    FoundationStatus.COLLISION, destination, "Destination already exists"
                )

            staged_name = f".seestar-transfer-{uuid4().hex}"
            temporary_path = destination.parent / staged_name
            if kind == "file":
                source_fd = os.open(
                    source.name,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=source_parent,
                )
                stack.callback(os.close, source_fd)
                # Opening a newly substituted file must not turn a stale inventory
                # into permission to transfer even if its contents happen to match.
                info = os.fstat(source_fd)
                if (info.st_dev, info.st_ino) != (first.device, first.inode):
                    raise FoundationError(
                        FoundationStatus.STALE_PLAN, source, "Source replaced before copy"
                    )
                staged_fd = os.open(
                    staged_name,
                    os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=destination_parent,
                )
                stage_created = True
                stack.callback(os.close, staged_fd)
                info = os.fstat(staged_fd)
                staged_identity = (info.st_dev, info.st_ino)
                source_metadata = replace(
                    inspect_metadata(source_fd), atime_ns=source_before_read.st_atime_ns
                )
                _copy_bytes(source_fd, staged_fd)
                os.fsync(staged_fd)
                destination_hash = hash_descriptor(staged_fd)
                if destination_hash != first.sha256:
                    raise FoundationError(
                        FoundationStatus.VERIFICATION_FAILURE,
                        temporary_path,
                        "Staged SHA-256 mismatch",
                    )
                warnings += preserve_xattrs(source_fd, staged_fd)
                warnings += preserve_metadata(
                    source_metadata,
                    staged_fd,
                    capabilities.timestamp_quantum if capabilities else 1,
                )
            else:
                warnings += ("symlink metadata: unsupported; stored target preserved exactly",)
                os.symlink(first.link_target, staged_name, dir_fd=destination_parent)
                stage_created = True
                info = os.stat(staged_name, dir_fd=destination_parent, follow_symlinks=False)
                staged_identity = (info.st_dev, info.st_ino)
                if os.readlink(staged_name, dir_fd=destination_parent) != first.link_target:
                    raise FoundationError(
                        FoundationStatus.VERIFICATION_FAILURE,
                        temporary_path,
                        "Staged link target mismatch",
                    )

            _expected_source(source_parent, source, expected)
            check_parent(source, source_parent)
            check_parent(destination, destination_parent)
            staged = read_entry(destination_parent, temporary_path, hash_contents=True)
            if (
                (staged.device, staged.inode) != staged_identity
                or (kind == "file" and staged.sha256 != first.sha256)
                or (kind == "symlink" and staged.link_target != first.link_target)
            ):
                raise FoundationError(
                    FoundationStatus.VERIFICATION_FAILURE,
                    temporary_path,
                    "Staging entry changed before publication",
                )
            # Atomic no-replace publication, including a concurrently created name.
            try:
                if publication == "hard_link":
                    os.link(
                        staged_name,
                        destination.name,
                        src_dir_fd=destination_parent,
                        dst_dir_fd=destination_parent,
                        follow_symlinks=False,
                    )
                elif publication == "symbolic_create":
                    os.symlink(first.link_target, destination.name, dir_fd=destination_parent)
                    info = os.stat(
                        destination.name, dir_fd=destination_parent, follow_symlinks=False
                    )
                    staged_identity_final = (info.st_dev, info.st_ino)
                else:
                    final_fd = os.open(
                        destination.name,
                        os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=destination_parent,
                    )
                    fallback_created = True
                    stack.callback(os.close, final_fd)
                    info = os.fstat(final_fd)
                    fallback_identity = (info.st_dev, info.st_ino)
                    _copy_bytes(staged_fd, final_fd)
                    warnings += preserve_xattrs(staged_fd, final_fd)
                    warnings += preserve_metadata(
                        source_metadata,
                        final_fd,
                        capabilities.timestamp_quantum if capabilities else 1,
                    )
                    os.fsync(final_fd)
                    info = os.fstat(final_fd)
                    staged_identity_final = (info.st_dev, info.st_ino)
            except FileExistsError as error:
                raise FoundationError(
                    FoundationStatus.COLLISION, destination, "Destination appeared during transfer"
                ) from error
            final = read_entry(destination_parent, destination, hash_contents=True)
            if (
                (final.device, final.inode)
                != (staged_identity if publication == "hard_link" else staged_identity_final)
                or (kind == "file" and final.sha256 != first.sha256)
                or (kind == "symlink" and final.link_target != first.link_target)
            ):
                raise FoundationError(
                    FoundationStatus.VERIFICATION_FAILURE,
                    destination,
                    "Published destination verification failed; source retained",
                )
            _expected_source(source_parent, source, expected)
            check_parent(source, source_parent)
            check_parent(destination, destination_parent)
            if kind == "file" and final.mtime_ns != source_metadata.mtime_ns // (
                capabilities.timestamp_quantum if capabilities else 1
            ) * (capabilities.timestamp_quantum if capabilities else 1):
                raise FoundationError(
                    FoundationStatus.VERIFICATION_FAILURE,
                    destination,
                    "Published modification time differs; source retained",
                )
            metadata_verified = kind == "file"
            verified = True
        except KeyboardInterrupt as error:
            interruption = error
            raise
        except (OSError, FoundationError) as error:
            diagnostic = _diagnostic(error, destination, f"copy_{kind}")
            diagnostics.append(diagnostic)
            status = diagnostic.status
        finally:
            # A fallback final name can expose incomplete bytes. Keep its open
            # descriptor pinned until cleanup; only unlink the entry we created.
            if fallback_created and not verified:
                try:
                    check_parent(destination, destination_parent)
                    info = os.stat(
                        destination.name, dir_fd=destination_parent, follow_symlinks=False
                    )
                    if fallback_identity is None or (info.st_dev, info.st_ino) != fallback_identity:
                        raise FoundationError(
                            FoundationStatus.INCOMPLETE,
                            destination,
                            "Final entry ownership uncertain or replaced; entry retained",
                        )
                    os.unlink(destination.name, dir_fd=destination_parent)
                except FileNotFoundError:
                    pass
                except (OSError, FoundationError) as error:
                    reason = f"Incomplete or uncertain final artifact retained: {error}"
                    diagnostics.append(
                        ExecutionDiagnostic(
                            FoundationStatus.INCOMPLETE,
                            destination,
                            "cleanup_final",
                            reason,
                        )
                    )
                    if interruption is not None:
                        interruption.add_note(f"{destination}: {reason}")
            # Remove only an artifact whose inode is still ours. Never delete an
            # unrecognised replacement, and never roll back a published destination.
            if staged_identity is not None:
                try:
                    info = os.stat(staged_name, dir_fd=destination_parent, follow_symlinks=False)
                    if (info.st_dev, info.st_ino) != staged_identity:
                        raise FoundationError(
                            FoundationStatus.INCOMPLETE,
                            temporary_path,
                            "Staging name replaced; artifact preserved",
                        )
                    os.unlink(staged_name, dir_fd=destination_parent)
                    temporary_path = None
                except (OSError, FoundationError) as error:
                    diagnostics.append(
                        ExecutionDiagnostic(
                            FoundationStatus.INCOMPLETE,
                            temporary_path,
                            "cleanup",
                            str(error),
                        )
                    )
                    if status is FoundationStatus.VERIFIED:
                        status = FoundationStatus.INCOMPLETE
            elif stage_created:
                diagnostics.append(
                    ExecutionDiagnostic(
                        FoundationStatus.INCOMPLETE,
                        temporary_path,
                        "cleanup",
                        "Cannot establish staging identity; artifact preserved for inspection",
                    )
                )
                if status is FoundationStatus.VERIFIED:
                    status = FoundationStatus.INCOMPLETE
            else:
                temporary_path = None
    return FoundationResult(
        status,
        tuple(diagnostics),
        source,
        destination,
        expected.sha256,
        destination_hash if verified else None,
        verified,
        _relative_link(expected),
        temporary_path,
        publication,
        metadata_verified,
        warnings,
    )
