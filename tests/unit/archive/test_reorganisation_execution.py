"""ENH-008b Step 1: filesystem evidence, exclusive transfers and failure safety."""

import os
from dataclasses import replace

import pytest

from seestar_toolkit.archive import reorganisation_execution as execution
from seestar_toolkit.archive.config import ArchiveConfig
from seestar_toolkit.archive.reorganisation import plan_archive_reorganisation
from seestar_toolkit.archive.reorganisation_execution_models import FoundationStatus as Status
from seestar_toolkit.archive.reorganisation_safety import ArchiveBoundaries, inspect_path

from .test_reorganisation import observation, snapshot


def planned(tmp_path, *, existing=False):
    source, destination = tmp_path / "source", tmp_path / "destination"
    original = observation(source, hour=20)
    if existing:
        observation(destination, hour=23, name="Later.fit")
    plan = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not plan.failures
    return plan, original


def transfer(tmp_path, *, link=None):
    roots = ArchiveBoundaries(tmp_path / "source", tmp_path / "destination")
    roots.source_root.mkdir()
    roots.destination_root.mkdir()
    source, destination = roots.source_root / "item", roots.destination_root / "item"
    if link is None:
        source.write_bytes(b"linear image bytes\x00\xff")
    else:
        source.symlink_to(link)
    expected = inspect_path(roots.source_root, source)
    return roots, source, destination, expected


def test_unchanged_plan_revalidation_is_read_only(tmp_path):
    plan, _ = planned(tmp_path, existing=True)
    before = snapshot(tmp_path)
    result = execution.revalidate_plan(plan)
    assert result.status is Status.VERIFIED
    assert not result.diagnostics
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "change",
    ["content", "removed", "replaced", "directory", "link", "boundary", "fifo"],
)
def test_source_changes_invalidate_plan_without_writes(tmp_path, change):
    plan, original = planned(tmp_path)
    path = original / "fits_images/lights/Light.fit"
    if change == "content":
        path.write_bytes(b"changed")
    elif change == "boundary":
        original.rename(original.with_name("observation_07"))
    else:
        data, info = path.read_bytes(), path.stat()
        if change == "replaced":
            replacement = path.with_suffix(".replacement")
            replacement.write_bytes(data)
            replacement.replace(path)
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
            assert path.stat().st_ino != info.st_ino
        else:
            path.unlink()
        if change == "directory":
            path.mkdir()
        elif change == "link":
            path.symlink_to("missing")
        elif change == "fifo":
            os.mkfifo(path)
    before = snapshot(tmp_path) if change != "fifo" else None
    result = execution.revalidate_plan(plan)
    assert result.status is not Status.VERIFIED
    assert result.diagnostics
    assert not plan.destination_root.exists()
    if before is not None:
        assert snapshot(tmp_path) == before
    else:
        assert path.is_fifo()


@pytest.mark.parametrize("change", ["content", "extra", "renumber", "nested", "root_file"])
def test_destination_changes_invalidate_entire_archive_evidence(tmp_path, change):
    plan, _ = planned(tmp_path, existing=True)
    existing = plan.existing_observations[0]
    if change == "content":
        (existing / "fits_images/lights/Later.fit").write_bytes(b"changed")
    elif change == "extra":
        (existing / "user.txt").write_text("preserve me")
    elif change == "renumber":
        (existing.parent / "observation_02").mkdir()
    elif change == "nested":
        observation(plan.destination_root / "nested")
    else:
        (plan.destination_root / "unrelated.txt").write_text("new entry")
    before = snapshot(tmp_path)
    assert execution.revalidate_plan(plan).status is Status.STALE_PLAN
    assert snapshot(tmp_path) == before


def test_changed_stored_link_target_is_stale(tmp_path):
    plan, original = planned(tmp_path)
    link = original / "relative"
    link.symlink_to("../old")
    plan = plan_archive_reorganisation(
        plan.selection,
        plan.destination_root,
        source_archive_root=plan.source_root,
        hierarchy_template="{target}",
    )
    link.unlink()
    link.symlink_to("../new")
    assert execution.revalidate_plan(plan).status is Status.STALE_PLAN
    assert os.readlink(link) == "../new"


def test_missing_execution_evidence_and_blocked_plans_fail_closed(tmp_path):
    plan, _ = planned(tmp_path)
    assert (
        execution.revalidate_plan(replace(plan, execution_evidence=None)).status
        is Status.STALE_PLAN
    )
    invalid = plan_archive_reorganisation(plan.selection, plan.source_root)
    assert execution.revalidate_plan(invalid).status is not Status.VERIFIED
    assert not plan.destination_root.exists()


@pytest.mark.parametrize("relationship", ["same", "nested", "parent"])
def test_overlap_rejected_without_changes(tmp_path, relationship):
    roots, source, destination, expected = transfer(tmp_path)
    destination_root = {
        "same": roots.source_root,
        "nested": roots.source_root / "nested",
        "parent": tmp_path,
    }[relationship]
    result = execution.copy_regular_file(
        ArchiveBoundaries(roots.source_root, destination_root), source, destination, expected
    )
    assert result.status is Status.UNSAFE_PATH
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert not destination.exists()


@pytest.mark.parametrize("side", ["source", "destination"])
def test_outside_root_and_traversal_rejected(tmp_path, side):
    roots, source, destination, expected = transfer(tmp_path)
    outside = tmp_path / "outside"
    outside.write_bytes(source.read_bytes())
    if side == "source":
        source = outside
    else:
        destination = roots.destination_root / ".." / "outside"
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.UNSAFE_PATH
    assert outside.read_bytes() == b"linear image bytes\x00\xff"


@pytest.mark.parametrize("side", ["source", "destination"])
def test_symlink_ancestors_are_not_followed(tmp_path, side):
    roots, source, destination, expected = transfer(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    root = roots.source_root if side == "source" else roots.destination_root
    (root / "redirect").symlink_to(outside, target_is_directory=True)
    if side == "source":
        source = root / "redirect" / "item"
    else:
        destination = root / "redirect" / "item"
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.UNSAFE_PATH
    assert list(outside.iterdir()) == []


def test_hardlink_alias_is_rejected_even_when_hashes_match(tmp_path):
    roots, source, destination, _ = transfer(tmp_path)
    os.link(source, destination)
    expected = inspect_path(roots.source_root, source)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.UNSAFE_PATH
    assert source.read_bytes() == destination.read_bytes()
    assert source.stat().st_nlink == 2


def test_verified_copy_and_identical_verification_preserve_source(tmp_path):
    roots, source, destination, expected = transfer(tmp_path)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert result.destination_verified
    assert result.source_sha256 == result.destination_sha256 == expected.sha256
    assert source.read_bytes() == destination.read_bytes()
    before = snapshot(tmp_path)
    identical = execution.verify_identical(roots, source, destination, expected)
    assert identical.status is Status.IDENTICAL
    assert identical.destination_verified
    assert snapshot(tmp_path) == before
    # Copy never uses an implicit identical/overwrite policy.
    assert (
        execution.copy_regular_file(roots, source, destination, expected).status is Status.COLLISION
    )
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("kind", ["file", "directory", "symlink", "fifo"])
def test_destination_collision_never_overwrites(tmp_path, kind):
    roots, source, destination, expected = transfer(tmp_path)
    if kind == "file":
        destination.write_bytes(b"precious")
    elif kind == "directory":
        destination.mkdir()
    elif kind == "symlink":
        destination.symlink_to("missing")
    else:
        os.mkfifo(destination)
    identity = destination.lstat()
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status in {Status.COLLISION, Status.UNSUPPORTED_CONTENT}
    assert destination.lstat() == identity
    assert source.read_bytes() == b"linear image bytes\x00\xff"


def test_mutation_during_transfer_preserves_source_and_does_not_publish(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_copy = execution._copy_bytes

    def mutate(*args):
        real_copy(*args)
        source.write_bytes(b"changed during copying")

    monkeypatch.setattr(execution, "_copy_bytes", mutate)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.STALE_PLAN
    assert source.read_bytes() == b"changed during copying"
    assert not destination.exists()
    assert list(roots.destination_root.iterdir()) == []


@pytest.mark.parametrize("failure", ["read", "write", "verify", "publish", "interrupt"])
def test_transfer_failures_do_not_publish_or_remove_source(tmp_path, monkeypatch, failure):
    roots, source, destination, expected = transfer(tmp_path)

    def fail(*args, **kwargs):
        if failure == "interrupt":
            raise KeyboardInterrupt
        raise OSError(f"injected {failure} failure")

    if failure in {"read", "write"}:
        monkeypatch.setattr(execution.os, failure, fail)
    elif failure == "verify":
        real_copy = execution._copy_bytes

        def corrupt(source_fd, destination_fd):
            real_copy(source_fd, destination_fd)
            os.write(destination_fd, b"corruption")

        monkeypatch.setattr(execution, "_copy_bytes", corrupt)
    elif failure == "publish":
        monkeypatch.setattr(execution.os, "link", fail)
    else:
        monkeypatch.setattr(execution, "_copy_bytes", fail)
    if failure == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            execution.copy_regular_file(roots, source, destination, expected)
    else:
        result = execution.copy_regular_file(roots, source, destination, expected)
        assert result.status in {Status.FILESYSTEM_FAILURE, Status.VERIFICATION_FAILURE}
        assert result.diagnostics
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert not destination.exists()
    assert list(roots.destination_root.iterdir()) == []


@pytest.mark.parametrize("target", ["../relative", "/absolute/missing", "dangling"])
def test_link_recreation_preserves_exact_text_and_targets(tmp_path, target):
    roots, source, destination, expected = transfer(tmp_path, link=target)
    result = execution.copy_symbolic_link(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert result.relative_link_warning == (not os.path.isabs(target))
    assert os.readlink(source) == os.readlink(destination) == target
    assert (
        execution.verify_identical(roots, source, destination, expected).status is Status.IDENTICAL
    )
    assert (
        execution.copy_symbolic_link(roots, source, destination, expected).status
        is Status.COLLISION
    )


@pytest.mark.parametrize("destination_kind", ["link", "file", "directory"])
def test_link_destination_collisions_preserve_all_content(tmp_path, destination_kind):
    roots, source, destination, expected = transfer(tmp_path, link="missing")
    target = tmp_path / "target"
    target.write_text("precious target")
    if destination_kind == "link":
        destination.symlink_to(target)
    elif destination_kind == "file":
        destination.write_text("precious file")
    else:
        destination.mkdir()
    before = snapshot(tmp_path)
    result = execution.copy_symbolic_link(roots, source, destination, expected)
    assert result.status is Status.COLLISION
    assert snapshot(tmp_path) == before


def test_link_recreation_failure_preserves_source_and_target(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path, link="../target")
    target = tmp_path / "target"
    target.write_text("target")

    def fail(*args, **kwargs):
        raise PermissionError("injected link creation failure")

    monkeypatch.setattr(execution.os, "symlink", fail)
    result = execution.copy_symbolic_link(roots, source, destination, expected)
    assert result.status is Status.FILESYSTEM_FAILURE
    assert os.readlink(source) == "../target"
    assert target.read_text() == "target"
    assert not destination.is_symlink()
    assert list(roots.destination_root.iterdir()) == []


@pytest.mark.parametrize("policy", ["start", "end"])
def test_revalidation_reuses_planning_configuration_and_selection(tmp_path, policy):
    source, destination = tmp_path / "source", tmp_path / "destination"
    original = observation(source)
    plan = plan_archive_reorganisation(
        original,
        destination,
        source_archive_root=source,
        hierarchy_template="{session_end_date}",
        config=ArchiveConfig(observation_date_policy=policy),
    )
    assert not plan.failures
    assert execution.revalidate_plan(plan).status is Status.VERIFIED
    assert not destination.exists()


def test_revalidation_rehashes_inventories_even_when_initial_stat_check_is_bypassed(
    tmp_path,
    monkeypatch,
):
    plan, original = planned(tmp_path)
    (original / "fits_images/lights/Light.fit").write_bytes(b"different content")
    monkeypatch.setattr(execution, "capture_plan_evidence", lambda *args: plan.execution_evidence)
    result = execution.revalidate_plan(plan)
    assert result.status is Status.STALE_PLAN
    assert result.diagnostics
    assert not plan.destination_root.exists()


def test_revalidation_detects_unreadable_content_during_reinspection(tmp_path, monkeypatch):
    plan, _ = planned(tmp_path)
    from seestar_toolkit.archive import reorganisation_inventory as inventory

    def unreadable(*args, **kwargs):
        raise PermissionError("injected unreadable FITS")

    monkeypatch.setattr(inventory, "sha256_file", unreadable)
    result = execution.revalidate_plan(plan)
    assert result.status is Status.STALE_PLAN
    assert any("unreadable" in diagnostic.reason for diagnostic in result.diagnostics)
    assert not plan.destination_root.exists()


def test_modified_numbering_evidence_cannot_authorise_execution(tmp_path):
    plan, _ = planned(tmp_path, existing=True)
    assert plan.renumberings
    before = snapshot(tmp_path)
    result = execution.revalidate_plan(replace(plan, renumberings=()))
    assert result.status is Status.STALE_PLAN
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("change", ["missing", "directory", "fifo", "replacement"])
def test_stale_or_unsupported_source_evidence_never_creates_destination(tmp_path, change):
    roots, source, destination, expected = transfer(tmp_path)
    if change == "replacement":
        replacement = source.with_name("replacement")
        replacement.write_bytes(source.read_bytes())
        replacement.replace(source)
    else:
        source.unlink()
        if change == "directory":
            source.mkdir()
        elif change == "fifo":
            os.mkfifo(source)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status in {Status.STALE_PLAN, Status.UNSUPPORTED_CONTENT}
    assert not destination.exists()
    assert list(roots.destination_root.iterdir()) == []


def test_source_parent_type_change_is_rejected(tmp_path):
    roots, source, destination, expected = transfer(tmp_path)
    source.unlink()
    roots.source_root.rmdir()
    roots.source_root.write_text("changed to file")
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.UNSAFE_PATH
    assert roots.source_root.read_text() == "changed to file"
    assert not destination.exists()


def test_missing_destination_parents_are_not_created(tmp_path):
    roots, source, destination, expected = transfer(tmp_path)
    destination = roots.destination_root / "not-created" / destination.name
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.FILESYSTEM_FAILURE
    assert not destination.parent.exists()
    assert source.read_bytes() == b"linear image bytes\x00\xff"


@pytest.mark.parametrize("kind", ["file", "symlink"])
def test_publication_collision_is_atomic_and_preserves_new_destination(tmp_path, monkeypatch, kind):
    roots, source, destination, expected = transfer(
        tmp_path,
        link="missing" if kind == "symlink" else None,
    )
    real_link = os.link

    def race(*args, **kwargs):
        destination.write_text("concurrent content")
        real_link(*args, **kwargs)

    monkeypatch.setattr(execution.os, "link", race)
    operation = execution.copy_symbolic_link if kind == "symlink" else execution.copy_regular_file
    result = operation(roots, source, destination, expected)
    assert result.status is Status.COLLISION
    assert destination.read_text() == "concurrent content"
    assert source.is_symlink() if kind == "symlink" else source.is_file()
    assert sorted(p.name for p in roots.destination_root.iterdir()) == ["item"]


@pytest.mark.parametrize("change", ["symlink", "replacement_directory"])
def test_destination_parent_changed_during_copy_is_not_redirected(tmp_path, monkeypatch, change):
    roots, source, destination, expected = transfer(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    saved = tmp_path / "original-destination"
    real_copy = execution._copy_bytes

    def change_parent(*args):
        real_copy(*args)
        roots.destination_root.rename(saved)
        if change == "symlink":
            roots.destination_root.symlink_to(outside, target_is_directory=True)
        else:
            roots.destination_root.mkdir()

    monkeypatch.setattr(execution, "_copy_bytes", change_parent)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status in {Status.UNSAFE_PATH, Status.STALE_PLAN}
    assert list(outside.iterdir()) == []
    assert list(saved.iterdir()) == []
    assert not destination.exists()
    assert source.read_bytes() == b"linear image bytes\x00\xff"


def test_published_destination_verification_failure_preserves_both_entries(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_link = os.link

    def publish_then_corrupt(*args, **kwargs):
        real_link(*args, **kwargs)
        destination.write_bytes(b"changed after publication")

    monkeypatch.setattr(execution.os, "link", publish_then_corrupt)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFICATION_FAILURE
    assert not result.destination_verified
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert destination.read_bytes() == b"changed after publication"
    assert sorted(p.name for p in roots.destination_root.iterdir()) == ["item"]


def test_cleanup_failure_reports_owned_artifact_as_incomplete(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_unlink = os.unlink

    def fail_cleanup(path, *args, **kwargs):
        if str(path).startswith(".seestar-transfer-"):
            raise PermissionError("injected cleanup failure")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(execution.os, "unlink", fail_cleanup)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.INCOMPLETE
    assert result.destination_verified
    assert result.temporary_path.is_file()
    assert result.temporary_path.read_bytes() == source.read_bytes() == destination.read_bytes()
    assert any(d.operation == "cleanup" for d in result.diagnostics)


def test_unrecognised_staging_replacement_is_preserved(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_link = os.link

    def replace_stage_after_publish(staged_name, *args, **kwargs):
        real_link(staged_name, *args, **kwargs)
        stage = destination.parent / staged_name
        stage.unlink()
        stage.write_text("unrecognised replacement")

    monkeypatch.setattr(execution.os, "link", replace_stage_after_publish)
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.INCOMPLETE
    assert result.temporary_path.read_text() == "unrecognised replacement"
    assert destination.read_bytes() == source.read_bytes()


def test_partial_writes_are_completed_without_truncation(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_write = os.write
    monkeypatch.setattr(execution.os, "write", lambda fd, data: real_write(fd, data[:2]))
    result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert source.read_bytes() == destination.read_bytes()


@pytest.mark.parametrize("link_target", ["../target", "absolute"])
def test_link_targets_are_never_opened_or_modified(tmp_path, monkeypatch, link_target):
    target = tmp_path / "target"
    target.write_text("precious target")
    stored = str(target) if link_target == "absolute" else link_target
    roots, source, destination, expected = transfer(tmp_path, link=stored)
    real_open = os.open

    def guard(path, *args, **kwargs):
        assert str(path) not in {str(target), str(source), str(destination), "item"}
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(execution.os, "open", guard)
    result = execution.copy_symbolic_link(roots, source, destination, expected)
    assert result.status is Status.VERIFIED
    assert (
        execution.verify_identical(roots, source, destination, expected).status is Status.IDENTICAL
    )
    assert os.readlink(source) == os.readlink(destination) == stored
    assert target.read_text() == "precious target"


def test_link_verification_failure_preserves_source_and_removes_owned_stage(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path, link="../target")
    real_readlink = os.readlink

    def mismatch(path, *args, **kwargs):
        if str(path).startswith(".seestar-transfer-"):
            return "unexpected stored target"
        return real_readlink(path, *args, **kwargs)

    monkeypatch.setattr(execution.os, "readlink", mismatch)
    result = execution.copy_symbolic_link(roots, source, destination, expected)
    assert result.status is Status.VERIFICATION_FAILURE
    assert os.readlink(source) == "../target"
    assert not destination.is_symlink()
    assert list(roots.destination_root.iterdir()) == []


@pytest.mark.parametrize("kind", ["file", "symlink"])
def test_different_content_verification_is_read_only(tmp_path, kind):
    roots, source, destination, expected = transfer(
        tmp_path,
        link="missing" if kind == "symlink" else None,
    )
    if kind == "symlink":
        destination.symlink_to("different-target")
    else:
        destination.write_bytes(b"different bytes")
    before = snapshot(tmp_path)
    result = execution.verify_identical(roots, source, destination, expected)
    assert result.status is Status.COLLISION
    assert not result.destination_verified
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("failure", ["read", "write", "interrupt"])
def test_partial_transfer_failure_cleans_only_staging_content(tmp_path, monkeypatch, failure):
    roots, source, destination, expected = transfer(tmp_path)

    def partially_copy(source_fd, destination_fd):
        os.lseek(source_fd, 0, os.SEEK_SET)
        os.write(destination_fd, os.read(source_fd, 4))
        if failure == "interrupt":
            raise KeyboardInterrupt
        raise OSError(f"injected {failure} failure after partial transfer")

    monkeypatch.setattr(execution, "_copy_bytes", partially_copy)
    if failure == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            execution.copy_regular_file(roots, source, destination, expected)
    else:
        result = execution.copy_regular_file(roots, source, destination, expected)
        assert result.status is Status.FILESYSTEM_FAILURE
        assert "partial transfer" in result.diagnostics[0].reason
        assert result.diagnostics[0].path.is_absolute()
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert not destination.exists()
    assert list(roots.destination_root.iterdir()) == []


def test_read_failure_diagnostic_identifies_source(tmp_path, monkeypatch):
    roots, source, destination, expected = transfer(tmp_path)
    real_read = os.read

    def fail_read(*args, **kwargs):
        raise PermissionError("injected source read failure")

    with monkeypatch.context() as guard:
        guard.setattr(execution.os, "read", fail_read)
        result = execution.copy_regular_file(roots, source, destination, expected)
    assert result.status is Status.FILESYSTEM_FAILURE
    assert result.diagnostics[0].path == source
    assert os.read is real_read
    assert source.read_bytes() == b"linear image bytes\x00\xff"
    assert list(roots.destination_root.iterdir()) == []
