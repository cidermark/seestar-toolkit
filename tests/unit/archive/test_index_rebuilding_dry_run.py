"""Dry-run exercises the real rebuild and shared index renderer without writes."""

from pathlib import Path

import pytest

from seestar_toolkit.archive import indexing, rebuild_archive_indexes
from tests.unit.archive.test_index_rebuilding import ORDERS, hierarchy, observation


def snapshot(root):
    return {
        p.relative_to(root): (p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
        for p in root.rglob("*")
    }


def test_predictions_match_real_rebuild_and_preserve_everything(tmp_path, monkeypatch):
    observation(tmp_path)
    for name in ("M 31", "Personal"):
        old = tmp_path / name / "Home/20260104/INDEX.md"
        old.parent.mkdir(parents=True)
        old.write_text("manual")
    (tmp_path / "INDEX.md").write_text("legacy")
    (tmp_path / "MASTER_INDEX.md").write_text("keep")
    before = snapshot(tmp_path)

    def no_write(*args, **kwargs):
        pytest.fail("Dry-run attempted a filesystem mutation")

    with monkeypatch.context() as patch:
        patch.setattr(indexing.tempfile, "mkstemp", no_write)
        patch.setattr(indexing.os, "replace", no_write)
        patch.setattr(Path, "unlink", no_write)
        predicted = rebuild_archive_indexes(tmp_path, dry_run=True)
    assert snapshot(tmp_path) == before
    assert predicted.dry_run
    assert not predicted.failures
    assert not predicted.indexes[0].published
    assert predicted.indexes[0].content_outcome.name == "CREATED"
    assert len(predicted.removed_indexes) == 3
    actual = rebuild_archive_indexes(tmp_path)
    assert actual.removed_indexes == predicted.removed_indexes
    assert actual.indexes[0].content_outcome == predicted.indexes[0].content_outcome
    index = tmp_path / "M 42/INDEX.md"
    for expected in ("UNCHANGED", "UPDATED"):
        if expected == "UPDATED":
            index.write_text("outdated")
        before = snapshot(tmp_path)
        predicted = rebuild_archive_indexes(tmp_path, dry_run=True)
        assert snapshot(tmp_path) == before
        assert predicted.indexes[0].content_outcome.name == expected
        actual = rebuild_archive_indexes(tmp_path)
        assert actual.indexes[0].content_outcome == predicted.indexes[0].content_outcome


@pytest.mark.parametrize("dry_run", [False, True])
def test_blocked_index_counts_observations_not_indexed(tmp_path, dry_run):
    observation(tmp_path)
    (tmp_path / "M 42/INDEX.md").mkdir()
    result = rebuild_archive_indexes(tmp_path, dry_run=dry_run)
    assert result.failures
    assert result.filesystem_failures == 1
    assert result.observations_discovered == result.observations_not_indexed == 1
    assert result.observations_indexed == 0


def test_dry_run_detects_discovery_failure_and_preserves_obsolete(tmp_path, monkeypatch):
    observation(tmp_path)
    old = tmp_path / "INDEX.md"
    old.write_text("legacy")
    original = Path.iterdir

    def fail(path):
        if path.name == "Home":
            raise PermissionError("unreadable scope")
        return original(path)

    monkeypatch.setattr(Path, "iterdir", fail)
    result = rebuild_archive_indexes(tmp_path, hierarchy_template="{target}", dry_run=True)
    assert result.failures
    assert result.filesystem_failures == 1
    assert old.read_text() == "legacy"


def test_actual_write_failure_is_not_claimed_detectable_by_dry_run(tmp_path, monkeypatch):
    observation(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("simulated full disk")

    monkeypatch.setattr(indexing.os, "replace", fail)
    assert not rebuild_archive_indexes(tmp_path, dry_run=True).failures
    actual = rebuild_archive_indexes(tmp_path)
    assert actual.filesystem_failures == 1
    assert actual.observations_not_indexed == 1


@pytest.mark.parametrize("tokens", ORDERS)
def test_dry_run_all_supported_hierarchies(tmp_path, tokens):
    observation(tmp_path, tokens)
    before = snapshot(tmp_path)
    predicted = rebuild_archive_indexes(tmp_path, dry_run=True)
    assert predicted.hierarchy_template == hierarchy(tokens)
    assert predicted.observations_discovered == predicted.observations_indexed == 1
    assert predicted.observations_not_indexed == 0
    assert not predicted.failures
    assert snapshot(tmp_path) == before
    actual = rebuild_archive_indexes(tmp_path)
    assert predicted.indexes[0].content_outcome == actual.indexes[0].content_outcome


def test_failed_replacement_assessment_preserves_cleanup_dependencies(tmp_path):
    directory = observation(tmp_path)
    (tmp_path / "M 42/INDEX.md").mkdir()
    obsolete = [tmp_path / "INDEX.md", directory.parent / "INDEX.md"]
    for path in obsolete:
        path.write_text("old")
    predicted = rebuild_archive_indexes(tmp_path, dry_run=True)
    assert predicted.failures
    assert not predicted.removed_indexes
    actual = rebuild_archive_indexes(tmp_path)
    assert actual.removed_indexes == predicted.removed_indexes
    assert all(path.read_text() == "old" for path in obsolete)


def test_observation_free_archive_and_nonconforming_indexes(tmp_path):
    old = tmp_path / "Personal/Home/20260104/INDEX.md"
    protected = tmp_path / "Personal/Home/not-a-date/INDEX.md"
    for path in (old, protected):
        path.parent.mkdir(parents=True)
        path.write_text("manual")
    before = snapshot(tmp_path)
    kwargs = {"hierarchy_template": "{target}/{location}/{session_end_date}"}
    predicted = rebuild_archive_indexes(tmp_path, dry_run=True, **kwargs)
    assert not predicted.failures
    assert not predicted.indexes
    assert predicted.removed_indexes == (old,)
    assert snapshot(tmp_path) == before
    actual = rebuild_archive_indexes(tmp_path, **kwargs)
    assert actual.removed_indexes == predicted.removed_indexes
    assert protected.read_text() == "manual"


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize("wrapped", [False, True])
def test_read_failure_is_counted_without_blocking_independent_indexes(
    tmp_path, monkeypatch, dry_run, wrapped
):
    from seestar_toolkit.archive import index_rebuilding
    from seestar_toolkit.fits import InvalidFitsFileError

    observation(tmp_path)
    other = observation(tmp_path, number="02")
    original = index_rebuilding.inspect_fits

    def inspect(path):
        if path.is_relative_to(other):
            try:
                raise PermissionError(13, "FITS is unreadable")
            except PermissionError as error:
                if wrapped:
                    raise InvalidFitsFileError("Unable to read FITS") from error
                raise
        return original(path)

    monkeypatch.setattr(index_rebuilding, "inspect_fits", inspect)
    result = rebuild_archive_indexes(tmp_path, dry_run=dry_run)
    assert result.observations_discovered == 2
    assert result.observations_indexed == result.observations_not_indexed == 1
    assert result.filesystem_failures == 1
    assert any(f.path.name == "Light.fit" and f.filesystem for f in result.failures)
