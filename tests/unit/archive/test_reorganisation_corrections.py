"""D13/D14/D15 corrective contracts using isolated filesystems and injection."""

import os
from dataclasses import replace

import pytest

from seestar_toolkit.archive import reorganisation_execution as execution
from seestar_toolkit.archive import reorganisation_preservation as preservation
from seestar_toolkit.archive.reorganisation_execution_models import FoundationStatus as Status
from seestar_toolkit.archive.reorganisation_reconciliation import Choice
from seestar_toolkit.archive.reorganisation_safety import inspect_path

from .test_reorganisation_execution import transfer


def test_probe_cleans_up_and_reports_capabilities(tmp_path):
    roots, _, _, _ = transfer(tmp_path)
    result = preservation.probe_destination(roots, roots.destination_root)
    assert result.hard_links and result.timestamps and result.symbolic_links
    assert not result.diagnostics
    assert list(roots.destination_root.iterdir()) == []


@pytest.mark.parametrize("authorised", [False, True])
def test_fallback_requires_explicit_authorisation(tmp_path, monkeypatch, authorised):
    roots, source, destination, expected = transfer(tmp_path)
    capability = preservation.probe_destination(roots, roots.destination_root)
    capability = replace(capability, hard_links=False)
    result = execution.copy_regular_file(
        roots,
        source,
        destination,
        expected,
        capabilities=capability,
        allow_reduced_publication=authorised,
    )
    if authorised:
        assert result.status is Status.VERIFIED
        assert result.publication == "exclusive_create_stream"
        assert source.read_bytes() == destination.read_bytes()
        assert destination.stat().st_mtime_ns == source.stat().st_mtime_ns
    else:
        assert result.status is Status.AUTHORISATION_REQUIRED
        assert not destination.exists()
    assert source.exists()


@pytest.mark.parametrize("different", [False, True])
def test_identity_keeps_destination_metadata(tmp_path, different):
    roots, source, destination, _ = transfer(tmp_path)
    source.chmod(0o640)
    os.utime(source, ns=(1_000_000_000, 2_000_000_000))
    expected = inspect_path(roots.source_root, source)
    destination.write_bytes(source.read_bytes())
    destination.chmod(0o600 if different else 0o640)
    os.utime(destination, ns=(1_000_000_000, 3_000_000_000 if different else 2_000_000_000))
    before = destination.stat()
    result = execution.verify_identical(roots, source, destination, expected)
    assert result.status is Status.IDENTICAL
    assert bool(result.metadata_differences) == different
    assert destination.stat().st_mtime_ns == before.st_mtime_ns
    assert destination.stat().st_mode == before.st_mode
    assert source.read_bytes() == destination.read_bytes()


def test_new_copy_preserves_mtime_permissions_and_reports_limits(tmp_path):
    roots, source, destination, _ = transfer(tmp_path)
    source.chmod(0o640)
    os.utime(source, ns=(1_000_000_000, 2_123_456_789))
    expected = inspect_path(roots.source_root, source)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert result.metadata_verified
    assert destination.stat().st_mtime_ns == expected.mtime_ns
    assert destination.stat().st_mode & 0o777 == 0o640
    assert destination.stat().st_uid == os.getuid()
    assert result.metadata_warnings


def test_mandatory_timestamp_failure_preserves_source(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("timestamp denied")

    monkeypatch.setattr(preservation.os, "utime", fail)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is not Status.VERIFIED
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert not destination.exists()


def test_probe_unsupported_link_and_cleanup_failure(tmp_path, monkeypatch):
    roots, _, _, _ = transfer(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("unsupported")

    monkeypatch.setattr(preservation.os, "link", fail)
    result = preservation.probe_destination(roots, roots.destination_root)
    assert not result.hard_links
    assert result.diagnostics
    assert list(roots.destination_root.iterdir()) == []


def test_security_permissions_excluded(tmp_path):
    roots, source, destination, _ = transfer(tmp_path)
    source.chmod(0o4755)
    result = execution.copy_regular_file(
        roots, source, destination, inspect_path(roots.source_root, source)
    )
    assert result.status is Status.VERIFIED
    assert not destination.stat().st_mode & 0o7000
    assert any("security" in w for w in result.metadata_warnings)


def test_coarse_precision_is_measured_not_tolerated(tmp_path, monkeypatch):
    roots, source, destination, _ = transfer(tmp_path)
    real_utime = os.utime

    def coarse(path, *, ns, **kwargs):
        real_utime(
            path,
            ns=(ns[0] // 1_000_000_000 * 1_000_000_000, ns[1] // 1_000_000_000 * 1_000_000_000),
            **kwargs,
        )

    monkeypatch.setattr(preservation.os, "utime", coarse)
    cap = preservation.probe_destination(roots, roots.destination_root)
    assert cap.timestamps and cap.timestamp_quantum == 1_000_000_000
    result = execution.copy_regular_file(
        roots, source, destination, inspect_path(roots.source_root, source), capabilities=cap
    )
    assert result.status is Status.VERIFIED
    assert (
        destination.stat().st_mtime_ns
        == source.stat().st_mtime_ns // cap.timestamp_quantum * cap.timestamp_quantum
    )


def test_cleanup_failure_reports_location(tmp_path, monkeypatch):
    roots, _, _, _ = transfer(tmp_path)

    def fail(*args, **kwargs):
        raise PermissionError("cleanup denied")

    monkeypatch.setattr(preservation.os, "rmdir", fail)
    cap = preservation.probe_destination(roots, roots.destination_root)
    assert any(d.operation == "probe_cleanup" and d.path.exists() for d in cap.diagnostics)


def test_directory_metadata_primitive(tmp_path):
    directory = tmp_path / "directory"
    directory.mkdir()
    with preservation.open_directory(directory) as fd:
        metadata = preservation.FilesystemMetadata(1_000_000_000, 2_000_000_000, 0o750)
        preservation.preserve_metadata(metadata, fd)
        assert preservation.inspect_metadata(fd).mtime_ns == metadata.mtime_ns
    assert directory.stat().st_mode & 0o777 == 0o750


def test_permission_failure_is_a_warning(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)

    def fail(*args, **kwargs):
        raise PermissionError("permission metadata denied")

    monkeypatch.setattr(preservation.os, "fchmod", fail)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert any("permissions: failed" in warning for warning in result.metadata_warnings)
    assert source.read_bytes() == destination.read_bytes()


def test_final_timestamp_failure_preserves_source(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_link = os.link

    def publish_then_change(*args, **kwargs):
        real_link(*args, **kwargs)
        os.utime(destination, ns=(1_000_000_000, 1_000_000_000))

    monkeypatch.setattr(execution.os, "link", publish_then_change)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFICATION_FAILURE
    assert source.exists() and destination.exists()
    assert source.read_bytes() == destination.read_bytes()


def test_probe_unsupported_symlinks(tmp_path, monkeypatch):
    roots, _, _, _ = transfer(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("symlinks unsupported")

    monkeypatch.setattr(preservation.os, "symlink", fail)
    cap = preservation.probe_destination(roots, roots.destination_root)
    assert not cap.symbolic_links
    assert any(d.operation == "probe_symlink" for d in cap.diagnostics)
    assert list(roots.destination_root.iterdir()) == []


def test_symbolic_creation_without_hardlink_is_exclusive(tmp_path):
    roots, source, destination, expected = transfer(tmp_path, link="../missing")
    cap = replace(preservation.probe_destination(roots, roots.destination_root), hard_links=False)
    result = execution.copy_symbolic_link(roots, source, destination, expected, capabilities=cap)
    assert result.status is Status.VERIFIED
    assert result.publication == "symbolic_create"
    assert os.readlink(destination) == os.readlink(source) == "../missing"


def test_capabilities_cannot_bypass_mandatory_checks(tmp_path):
    roots, source, destination, expected = transfer(tmp_path)
    cap = replace(
        preservation.probe_destination(roots, roots.destination_root),
        timestamps=False,
        hard_links=False,
    )
    result = execution.copy_regular_file(
        roots, source, destination, expected, capabilities=cap, allow_reduced_publication=True
    )
    assert result.status is Status.UNSUPPORTED_CONTENT
    assert not destination.exists() and source.exists()


def test_fallback_collision_does_not_overwrite(tmp_path):
    roots, source, destination, expected = transfer(tmp_path)
    cap = replace(preservation.probe_destination(roots, roots.destination_root), hard_links=False)
    destination.write_text("precious")
    result = execution.copy_regular_file(
        roots, source, destination, expected, capabilities=cap, allow_reduced_publication=True
    )
    assert result.status is Status.COLLISION
    assert destination.read_text() == "precious" and source.exists()


def test_unrecognised_timestamp_mapping_is_unsupported(tmp_path, monkeypatch):
    roots, _, _, _ = transfer(tmp_path)
    real_utime = os.utime

    def broken(path, *, ns, **kwargs):
        real_utime(path, ns=(ns[0], ns[1] + 17), **kwargs)

    monkeypatch.setattr(preservation.os, "utime", broken)
    cap = preservation.probe_destination(roots, roots.destination_root)
    assert not cap.timestamps


def test_unavailable_xattr_api_reports_warning(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    monkeypatch.delattr(preservation.os, "listxattr", raising=False)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert any("xattrs: unsupported" in w for w in result.metadata_warnings)
    assert destination.read_bytes() == source.read_bytes()


def test_probe_creation_failure_returns_diagnostics(tmp_path, monkeypatch):
    roots, _, _, _ = transfer(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("probe creation denied")

    monkeypatch.setattr(preservation.os, "mkdir", fail)
    cap = preservation.probe_destination(roots, roots.destination_root)
    assert not cap.hard_links and cap.diagnostics
    assert list(roots.destination_root.iterdir()) == []


def test_planning_never_calls_capability_probe(tmp_path, monkeypatch):
    from .test_reorganisation_execution import planned

    def fail(*args, **kwargs):
        raise AssertionError("probe called during planning")

    monkeypatch.setattr(preservation, "probe_destination", fail)
    plan, _ = planned(tmp_path)
    assert not plan.failures
    assert not plan.destination_root.exists()


@pytest.mark.parametrize(
    "failure",
    [
        "write",
        "interrupt",
        "verification",
        "metadata",
        "cleanup",
        "replacement",
        "interrupt_cleanup",
    ],
)
def test_fallback_failed_final_entry_cleanup(tmp_path, monkeypatch, failure):
    roots, source, destination, expected = transfer(tmp_path)
    cap = replace(preservation.probe_destination(roots, roots.destination_root), hard_links=False)
    real_copy = execution._copy_bytes
    real_unlink = os.unlink
    real_metadata = execution.preserve_metadata
    copies = 0
    metadata_calls = 0

    def copy(source_fd, destination_fd):
        nonlocal copies
        copies += 1
        if copies != 2:
            return real_copy(source_fd, destination_fd)
        os.write(destination_fd, b"partial")
        if failure == "replacement":
            destination.unlink()
            destination.write_bytes(b"unrelated replacement")
        if failure.startswith("interrupt"):
            raise KeyboardInterrupt("injected interruption")
        if failure in {"verification", "metadata"}:
            os.ftruncate(destination_fd, 0)
            real_copy(source_fd, destination_fd)
            if failure == "verification":
                os.write(destination_fd, b"corruption")
            return
        raise OSError("injected final write failure")

    def metadata(*args, **kwargs):
        nonlocal metadata_calls
        metadata_calls += 1
        if failure == "metadata" and metadata_calls == 2:
            raise OSError("mandatory timestamp failure")
        return real_metadata(*args, **kwargs)

    def unlink(path, *args, **kwargs):
        if failure in {"cleanup", "interrupt_cleanup"} and str(path) == destination.name:
            raise PermissionError("final cleanup denied")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(execution, "_copy_bytes", copy)
    monkeypatch.setattr(execution, "preserve_metadata", metadata)
    monkeypatch.setattr(execution.os, "unlink", unlink)
    if failure.startswith("interrupt"):
        with pytest.raises(KeyboardInterrupt) as caught:
            execution.copy_regular_file(
                roots,
                source,
                destination,
                expected,
                capabilities=cap,
                allow_reduced_publication=True,
            )
        if failure == "interrupt_cleanup":
            assert destination.exists()
            assert any(str(destination) in note for note in caught.value.__notes__)
        else:
            assert not destination.exists()
    else:
        result = execution.copy_regular_file(
            roots, source, destination, expected, capabilities=cap, allow_reduced_publication=True
        )
        assert result.status is not Status.VERIFIED
        if failure in {"cleanup", "replacement"}:
            assert destination.exists()
            assert any(
                d.path == destination and d.operation == "cleanup_final" for d in result.diagnostics
            )
        else:
            assert not destination.exists()
    if failure == "replacement":
        assert destination.read_bytes() == b"unrelated replacement"
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert not list(roots.destination_root.glob(".seestar-transfer-*"))


@pytest.mark.parametrize("choice", [Choice.KEEP_BOTH, Choice.OVERWRITE, Choice.IGNORE])
def test_type_conflict_preflight_reaches_decision(tmp_path, choice):
    from seestar_toolkit.archive.reorganisation_observations import execute_reorganisation

    from .test_reorganisation import observation
    from .test_reorganisation_observations import plan

    s, d = tmp_path / "source", tmp_path / "destination"
    a, b = observation(s), observation(d)
    (a / "result").mkdir()
    (a / "result/data").write_text("new")
    (b / "result").write_text("old")
    calls = []

    def decide(conflict):
        calls.append(conflict)
        assert (b / "result").read_text() == "old"
        return choice

    result = execute_reorganisation(plan(s, d), decide=decide)
    assert result.status == "complete" and len(calls) == 1
    if choice is Choice.KEEP_BOTH:
        assert (b / "result_v01/data").read_text() == "new"
        assert (b / "result").read_text() == "old"
    elif choice is Choice.OVERWRITE:
        assert (b / "result/data").read_text() == "new"
    else:
        assert (b / "result").read_text() == "old"
    assert (a.with_name(a.name + "_copied") / "result/data").read_text() == "new"


def test_recovery_restores_empty_directory(tmp_path):
    from seestar_toolkit.archive.reorganisation_recovery import (
        resume_reorganisation,
        start_reorganisation,
    )

    from .test_reorganisation import observation
    from .test_reorganisation_observations import plan

    s, d = tmp_path / "source", tmp_path / "destination"
    a = observation(s)
    (a / "empty").mkdir()
    record = tmp_path / "record.json"
    start_reorganisation(plan(s, d), record)
    target = d / "M 42/observation_01"
    (target / "empty").rmdir()
    assert resume_reorganisation(record).items[0].outcome == "recovered"
    assert (target / "empty").is_dir()
    assert len(list(d.glob("*/observation_*"))) == 1
    assert resume_reorganisation(record).items[0].outcome == "previously_completed"


@pytest.mark.parametrize("action", ["copy", "move"])
def test_nested_warnings_reach_execution_and_recovery(tmp_path, monkeypatch, action):
    import json
    from dataclasses import replace

    from seestar_toolkit.archive import reorganisation_reconciliation as reconciliation
    from seestar_toolkit.archive.reorganisation_recovery import start_reorganisation

    from .test_reorganisation import observation
    from .test_reorganisation_observations import plan

    s, d = tmp_path / "source", tmp_path / "destination"
    a = observation(s)
    (a / "processing/nested").mkdir(parents=True)
    (a / "processing/nested/output").write_text("valuable")
    original = reconciliation.copy_regular_file

    def warning(*args, **kwargs):
        result = original(*args, **kwargs)
        return replace(
            result, metadata_warnings=result.metadata_warnings + ("child metadata warning",)
        )

    monkeypatch.setattr(reconciliation, "copy_regular_file", warning)
    record = tmp_path / "record.json"
    result = start_reorganisation(plan(s, d), record, action=action)
    assert result.items[0].outcome == "complete"
    assert "child metadata warning" in repr(result.items[0].execution)
    assert "child metadata warning" in repr(
        json.loads(record.read_text())["observations"][0]["report"]
    )
    assert (d / "M 42/observation_01/processing/nested/output").read_text() == "valuable"
