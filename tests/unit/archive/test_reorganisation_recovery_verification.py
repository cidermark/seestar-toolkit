"""BUG-004 D03 exact-path verification and fresh-only completion workload."""

import errno
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import pytest

from seestar_toolkit.archive import reorganisation_inventory as inventory
from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive import reorganisation_recovery as recovery
from seestar_toolkit.archive import reorganisation_safety as safety
from seestar_toolkit.archive.reorganisation_execution_models import (
    FoundationError,
    FoundationStatus,
)

from .test_reorganisation import observation
from .test_reorganisation_observations import plan


def entry(path="file", kind="file", content=b"payload", link_target=None):
    return dict(
        path=path,
        kind=kind,
        sha256=hashlib.sha256(content).hexdigest() if kind == "file" else None,
        link_target=link_target,
    )


@pytest.fixture
def checksums(monkeypatch):
    """Count both inventory pathname hashes and safe descriptor hashes."""
    calls = Counter()
    calls.identities = Counter()
    pathname, descriptor = inventory.sha256_file, safety.hash_descriptor

    def by_path(path):
        calls["pathname"] += 1
        return pathname(path)

    def by_descriptor(fd):
        calls["descriptor"] += 1
        info = os.fstat(fd)
        calls.identities[info.st_dev, info.st_ino] += 1
        return descriptor(fd)

    monkeypatch.setattr(inventory, "sha256_file", by_path)
    monkeypatch.setattr(safety, "hash_descriptor", by_descriptor)
    return calls


@pytest.mark.parametrize("change", ["match", "changed", "missing", "directory", "link", "fifo"])
def test_regular_entry_exact_path(tmp_path, checksums, change):
    target = tmp_path / "file"
    (tmp_path / "sibling").write_bytes(b"must not be hashed")
    if change in {"match", "changed"}:
        target.write_bytes(b"payload" if change == "match" else b"changed")
    elif change == "directory":
        target.mkdir()
    elif change == "link":
        target.symlink_to("sibling")
    elif change == "fifo":
        os.mkfifo(target)
    assert recovery._matches(tmp_path, target, entry()) is (change == "match")
    assert checksums["pathname"] == 0
    assert checksums["descriptor"] == (1 if change in {"match", "changed"} else 0)


@pytest.mark.parametrize("kind", ["directory", "symlink"])
@pytest.mark.parametrize("changed", [False, True])
def test_directory_and_exact_stored_link(tmp_path, checksums, kind, changed):
    target = tmp_path / "item"
    if kind == "directory":
        if changed:
            target.symlink_to(".")
        else:
            target.mkdir()
            (target / "child").write_bytes(b"not a tree check")
    else:
        # These resolve to the same place, but stored target text must match exactly.
        target.symlink_to("./missing" if changed else "missing")
    assert recovery._matches(
        tmp_path, target, entry(kind=kind, link_target="missing" if kind == "symlink" else None)
    ) is (not changed)
    assert sum(checksums.values()) == 0


@pytest.mark.parametrize("escape", ["outside", "root", "traversal", "parent_link"])
def test_entry_boundary_and_no_follow(tmp_path, checksums, escape):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "file").write_bytes(b"payload")
    (root / "redirect").symlink_to(outside, target_is_directory=True)
    target = {
        "outside": outside / "file",
        "root": root,
        "traversal": root / ".." / "outside/file",
        "parent_link": root / "redirect/file",
    }[escape]
    assert not recovery._matches(root, target, entry())
    assert not checksums


@pytest.mark.parametrize("failure", ["open", "read", "parent", "identity", "programming"])
def test_inspection_failures(tmp_path, monkeypatch, failure):
    target = tmp_path / "file"
    target.write_bytes(b"payload")

    def fail(*args, **kwargs):
        if failure == "programming":
            raise RuntimeError("programming error")
        if failure in {"parent", "identity"}:
            raise FoundationError(FoundationStatus.STALE_PLAN, target, "substituted")
        raise PermissionError("unreadable")

    if failure == "open":
        monkeypatch.setattr(safety.os, "open", fail)
    elif failure == "read":
        monkeypatch.setattr(safety.os, "read", fail)
    elif failure == "parent":
        monkeypatch.setattr(safety, "check_parent", fail)
    else:
        monkeypatch.setattr(safety, "hash_descriptor", fail)
    if failure == "programming":
        with pytest.raises(RuntimeError, match="programming error"):
            recovery._matches(tmp_path, target, entry())
    else:
        assert not recovery._matches(tmp_path, target, entry())


@pytest.mark.parametrize("count", [1, 8, 16, 32, 64, 128])
def test_completion_linear_checksum_workload(tmp_path, checksums, count):
    src, dest = tmp_path / "src", tmp_path / "dest"
    dest.mkdir()
    (dest / "nested").mkdir()
    manifest = [entry("nested", "directory")]
    for n in range(count):
        relative = f"nested/{n:03d}"
        (dest / relative).write_bytes(b"payload")
        manifest.append(entry(relative))
    (dest / "sibling").write_bytes(b"outside the manifest")
    saved = dict(source=str(src), destination=str(dest), manifest=manifest)
    assert recovery._destination_complete(saved, {}, tmp_path)
    assert checksums == {"descriptor": count}
    assert len(checksums.identities) == count
    assert set(checksums.identities.values()) == {1}


def test_completion_short_circuit_ignored_and_resolved_paths(tmp_path, checksums):
    dest = tmp_path / "dest"
    dest.mkdir()
    (dest / "version").write_bytes(b"payload")
    src = tmp_path / "src"
    saved = dict(source=str(src), destination=str(dest), manifest=[entry("ignored"), entry()])
    resolutions = {
        str(src / "ignored"): dict(ignored=True),
        str(src / "file"): dict(ignored=False, destination=str(dest / "version")),
    }
    assert recovery._destination_complete(saved, resolutions, tmp_path)
    assert checksums == {"descriptor": 1}
    checksums.clear()
    saved["manifest"].insert(0, entry("missing"))
    assert not recovery._destination_complete(saved, resolutions, tmp_path)
    assert not checksums


@pytest.mark.parametrize("action", ["copy", "move"])
@pytest.mark.parametrize("existing", [False, True])
def test_fresh_bypasses_completion_only(tmp_path, monkeypatch, checksums, action, existing):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    if existing:
        observation(d)
    prepared = plan(s, d)
    scans = []
    complete = recovery._destination_complete

    def scan(*args):
        before = sum(checksums.values())
        result = complete(*args)
        scans.append(sum(checksums.values()) - before)
        return result

    monkeypatch.setattr(recovery, "_destination_complete", scan)
    record = tmp_path / "recovery.json"
    result = recovery.start_reorganisation(prepared, record, action=action)
    assert result.items[0].outcome == "complete"
    assert scans == []  # Zero initial completion checksums, even for identical destinations.
    assert sum(checksums.values()) > 0  # Mandatory execution checks remain active.
    assert original.with_name(original.name + "_copied").exists() is (action == "copy")
    scans.clear()
    assert recovery.resume_reorganisation(record).items[0].outcome == "previously_completed"
    assert scans and all(n == 1 for n in scans)


@pytest.mark.parametrize("condition", ["status", "report", "resolutions", "manifest", "continuity"])
def test_inconsistent_fresh_state_requires_intervention(tmp_path, monkeypatch, condition):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    prepared = plan(s, d)
    continuity = recovery._source_continuity
    calls = 0

    def inconsistent(saved, *roots):
        nonlocal calls
        calls += 1
        evidence = continuity(saved, *roots)
        if calls == 2:  # Main continuity, after independent operation preflight.
            if condition == "status":
                saved["status"] = "complete"
            elif condition == "report":
                saved["report"] = []
            elif condition == "resolutions":
                saved["resolutions"] = [dict(source="unexpected")]
            elif condition == "manifest":
                return evidence[0], evidence[1], [], evidence[3], evidence[4]
            else:
                raise ValueError("source continuity failed")
        return evidence

    def forbidden(*args, **kwargs):
        pytest.fail("inconsistent fresh state reached completion scan or execution")

    monkeypatch.setattr(recovery, "_source_continuity", inconsistent)
    monkeypatch.setattr(recovery, "_destination_complete", forbidden)
    monkeypatch.setattr(recovery, "_execute_prepared", forbidden)
    result = recovery.start_reorganisation(prepared, tmp_path / "recovery.json")
    assert result.items[0].outcome == "intervention_required"
    assert original.exists() and not original.with_name(original.name + "_copied").exists()


@pytest.mark.parametrize("window", ["before_execution", "after_ready", "after_cleanup"])
@pytest.mark.parametrize("action", ["copy", "move"])
def test_pending_resume_never_uses_fresh_bypass(tmp_path, monkeypatch, checksums, window, action):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    observation(d)
    record = tmp_path / "recovery.json"
    prepared = plan(s, d)
    write = recovery._write

    def interrupt_write(path, data):
        saved = data["observations"][0]
        if window == "after_ready" and "report" in saved:
            write(path, data)
            raise KeyboardInterrupt("after ready")
        if window == "after_cleanup" and saved["status"] == "complete":
            raise KeyboardInterrupt("after cleanup")
        write(path, data)

    def interrupt_execution(*args, **kwargs):
        raise KeyboardInterrupt("before execution")

    with monkeypatch.context() as guard:
        guard.setattr(recovery, "_write", interrupt_write)
        if window == "before_execution":
            guard.setattr(recovery, "_execute_prepared", interrupt_execution)
        with pytest.raises(KeyboardInterrupt):
            recovery.start_reorganisation(prepared, record, action=action)
    assert json.loads(record.read_text())["observations"][0]["status"] == "pending"
    scans = []
    complete = recovery._destination_complete

    def scan(*args):
        before = sum(checksums.values())
        result = complete(*args)
        scans.append(sum(checksums.values()) - before)
        return result

    monkeypatch.setattr(recovery, "_destination_complete", scan)
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert scans == [1]
    assert not original.exists()
    assert original.with_name(original.name + "_copied").exists() is (action == "copy")


@pytest.mark.parametrize("change", ["symlink", "directory"])
def test_real_parent_substitution_during_hash(tmp_path, monkeypatch, change):
    parent = tmp_path / "parent"
    parent.mkdir()
    target = parent / "file"
    target.write_bytes(b"payload")
    hash_fd = safety.hash_descriptor

    def substitute(fd):
        digest = hash_fd(fd)
        parent.rename(tmp_path / "old")
        if change == "symlink":
            parent.symlink_to(tmp_path / "old", target_is_directory=True)
        else:
            parent.mkdir()
            (parent / "file").write_bytes(b"payload")
        return digest

    monkeypatch.setattr(safety, "hash_descriptor", substitute)
    assert not recovery._matches(tmp_path, target, entry())
    assert (tmp_path / "old/file").read_bytes() == b"payload"


def test_descriptor_identity_failure_closes_descriptor(tmp_path, monkeypatch):
    target = tmp_path / "file"
    target.write_bytes(b"payload")
    target_info = target.stat()
    unrelated = tmp_path / "unrelated"
    unrelated.write_bytes(b"unrelated payload")
    fstat, close = safety.os.fstat, safety.os.close
    opened, closed = [], []

    def replaced(fd):
        info = fstat(fd)
        if safety.stat.S_ISREG(info.st_mode) and (info.st_dev, info.st_ino) == (
            target_info.st_dev,
            target_info.st_ino,
        ):
            opened.append(fd)
            raise FoundationError(FoundationStatus.STALE_PLAN, target, "descriptor substituted")
        return info

    def tracked_close(fd):
        closed.append(fd)
        return close(fd)

    with unrelated.open("rb") as unrelated_file:
        unrelated_info = fstat(unrelated_file.fileno())
        with monkeypatch.context() as guard:
            guard.setattr(safety.os, "fstat", replaced)
            guard.setattr(safety.os, "close", tracked_close)
            assert os.fstat(unrelated_file.fileno()) == unrelated_info
            assert not recovery._matches(tmp_path, target, entry())
            assert os.fstat(unrelated_file.fileno()) == unrelated_info
        assert safety.os.fstat is fstat
        assert safety.os.close is close
    assert opened and all(fd in closed for fd in opened)
    assert len(opened) == 1
    for fd in opened:
        with pytest.raises(OSError) as error:
            fstat(fd)
        assert error.value.errno == errno.EBADF


@pytest.mark.parametrize("valid", [False, True])
def test_missing_source_continuity_verifies_only_recorded_target(tmp_path, checksums, valid):
    s, d = tmp_path / "src", tmp_path / "dest"
    s.mkdir()
    d.mkdir()
    target = d / "observation/file"
    target.parent.mkdir()
    target.write_bytes(b"payload" if valid else b"changed")
    (target.parent / "sibling").write_bytes(b"not visited")
    saved = dict(
        source=str(s / "observation"),
        destination=str(target.parent),
        manifest=[entry()],
        resolutions=[],
    )
    if valid:
        assert recovery._source_continuity(saved, s, d)[2] == []
    else:
        with pytest.raises(ValueError, match="Missing source lacks verified destination"):
            recovery._source_continuity(saved, s, d)
    assert checksums == {"descriptor": 1}


@pytest.mark.parametrize("kind", ["file", "directory", "symlink"])
@pytest.mark.parametrize("changed", [False, True])
def test_replacement_backup_verification(tmp_path, monkeypatch, kind, changed):
    s, d = tmp_path / "src", tmp_path / "dest"
    s.mkdir()
    d.mkdir()
    work = d / ".seestar-replacement-owned"
    work.mkdir()
    backup = work / "previous"
    old_contents = []
    if kind == "file":
        backup.write_bytes(b"payload")
    elif kind == "symlink":
        backup.symlink_to("missing")
    else:
        backup.mkdir()
        (backup / "file").write_bytes(b"payload")
        old_contents = recovery._manifest(backup)
    old, owned = backup.lstat(), work.lstat()
    artifact = dict(
        work=str(work),
        destination=str(d / "restored"),
        device=owned.st_dev,
        inode=owned.st_ino,
        old_device=old.st_dev,
        old_inode=old.st_ino,
        old_kind=kind,
        old_hash=entry()["sha256"] if kind == "file" else None,
        old_link="missing" if kind == "symlink" else None,
        old_contents=old_contents,
    )
    if changed:
        if kind == "file":
            backup.write_bytes(b"changed")
        elif kind == "directory":
            (backup / "unexpected").write_bytes(b"valuable")
        else:
            backup.unlink()
            backup.symlink_to("./missing")
    data = dict(
        version=1,
        source_root=str(s),
        destination_root=str(d),
        action="copy",
        cancelled=False,
        renumber=[],
        replacements=[artifact],
        observations=[],
    )
    record = tmp_path / "recovery.json"
    recovery._write(record, data)
    calls = []
    inspect = recovery.inspect_path

    def tracked(root, path):
        calls.append((root, path))
        return inspect(root, path)

    monkeypatch.setattr(recovery, "inspect_path", tracked)
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "intervention_required"
    assert (
        "Backup contents changed" in result.items[0].diagnostic
        if changed
        else ("Previous entry restored" in result.items[0].diagnostic)
    )
    assert os.path.lexists(d / "restored") is (not changed)
    assert calls == ([] if kind == "directory" else [(d, backup)])
    assert record.exists()  # Valuable artifacts and their evidence are retained.


@pytest.mark.parametrize("changed", [False, True])
def test_recorded_version_is_verified_before_reuse(tmp_path, monkeypatch, changed):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    (original / "user").write_text("source")
    (target / "user").write_text("destination")
    record = tmp_path / "recovery.json"
    unlink = execution.os.unlink
    from seestar_toolkit.archive.reorganisation_reconciliation import Choice

    def fail(path, *args, **kwargs):
        if str(path) == "user":
            raise PermissionError("partial source cleanup")
        return unlink(path, *args, **kwargs)

    with monkeypatch.context() as guard:
        guard.setattr(execution.os, "unlink", fail)
        first = recovery.start_reorganisation(
            plan(s, d), record, action="move", decide=lambda c: Choice.KEEP_BOTH
        )
    assert first.items[0].outcome == "incomplete"
    calls = []
    inspect = recovery.inspect_path

    def tracked(root, path):
        calls.append((root, path))
        if changed and path == target / "user_v01":
            raise FoundationError(FoundationStatus.STALE_PLAN, path, "changed version")
        return inspect(root, path)

    monkeypatch.setattr(recovery, "inspect_path", tracked)
    result = recovery.resume_reorganisation(record)
    assert (d, target / "user_v01") in calls
    assert result.items[0].outcome == ("intervention_required" if changed else "recovered")
    assert original.exists() is changed
    assert (target / "user_v01").read_text() == "source"


@pytest.mark.parametrize("boundary", ["final", "pre_deletion"])
def test_fresh_move_retains_mandatory_destination_verification(tmp_path, monkeypatch, boundary):
    from seestar_toolkit.archive.reorganisation_execution_models import FoundationResult

    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    prepared = plan(s, d)
    verify = execution.verify_identical
    calls = []

    def failed(roots, source, destination, expected):
        calls.append(destination)
        if len(calls) == (1 if boundary == "final" else 2):
            return FoundationResult(FoundationStatus.VERIFICATION_FAILURE)
        return verify(roots, source, destination, expected)

    monkeypatch.setattr(execution, "verify_identical", failed)
    record = tmp_path / "recovery.json"
    result = recovery.start_reorganisation(prepared, record, action="move")
    assert result.items[0].outcome == "failed"
    assert len(calls) == (1 if boundary == "final" else 2)
    assert (original / "fits_images/lights/Light.fit").exists()
    assert (target / "fits_images/lights/Light.fit").exists()
    assert record.exists()


def test_matching_uses_only_historical_manifest_fields(tmp_path):
    target = tmp_path / "file"
    target.write_bytes(b"payload")
    recorded = entry()
    target.unlink()
    target.write_bytes(b"payload")
    target.chmod(0o600)
    os.utime(target, ns=(1_000_000_000, 2_000_000_000))
    assert recovery._matches(tmp_path, target, recorded)


def test_renumber_recovery_retains_whole_tree_verification(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s, hour=20)
    observation(d, hour=23, name="Later.fit")
    record = tmp_path / "recovery.json"
    rename = execution._rename

    def fail(root, source, destination):
        if source.name.startswith(".seestar-renumber-"):
            raise OSError("interrupted renumber")
        return rename(root, source, destination)

    with monkeypatch.context() as guard:
        guard.setattr(execution, "_rename", fail)
        recovery.start_reorganisation(plan(s, d), record)
    data = json.loads(record.read_text())
    temporary = Path(data["renumber"][0]["temporary"])
    extra = temporary / "unexpected"
    extra.write_text("valuable")
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "intervention_required"
    assert "Ambiguous renumbering evidence" in result.items[0].diagnostic
    assert extra.read_text() == "valuable" and record.exists()
