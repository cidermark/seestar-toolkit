"""Step 2 reconciliation on isolated, already established observation boundaries."""

import pytest

from seestar_toolkit.archive.reorganisation_reconciliation import Choice, reconcile_contents
from seestar_toolkit.archive.reorganisation_safety import ArchiveBoundaries


def setup(tmp_path):
    s, d = tmp_path / "source", tmp_path / "dest"
    s.mkdir()
    d.mkdir()
    roots = ArchiveBoundaries(s, d)
    s, d = s / "observation_01", d / "observation_01"
    s.mkdir()
    d.mkdir()
    return s, d, roots


@pytest.mark.parametrize("choice", list(Choice))
def test_choices_and_bulk_scope(tmp_path, choice):
    s, d, roots = setup(tmp_path)
    for name in ("a", "b"):
        (s / name).write_text("source")
        (d / name).write_text("destination")
    calls = []

    def decide(conflict):
        calls.append(conflict)
        return choice

    result = reconcile_contents(roots, s, d, decide=decide)
    assert all((s / n).read_text() == "source" for n in ("a", "b"))
    if choice is Choice.CANCEL:
        assert result.cancelled and len(calls) == 1
    elif choice.value.startswith("ignore"):
        assert all((d / n).read_text() == "destination" for n in ("a", "b"))
        assert all(i.outcome == "ignored" for i in result.items)
    elif choice.value.startswith("keep_both"):
        assert (d / "a_v01").read_text() == "source"
    else:
        assert (d / "a").read_text() == "source"
    assert len(calls) == (1 if choice.value.endswith("_all") or choice is Choice.CANCEL else 2)
    again = []
    reconcile_contents(roots, s, d, decide=lambda c: again.append(c) or Choice.IGNORE)
    if choice.value.startswith(("ignore", "keep_both")) or choice is Choice.CANCEL:
        assert again


def test_recursive_merge_identity_and_links(tmp_path):
    s, d, roots = setup(tmp_path)
    (s / "user").mkdir()
    (d / "user").mkdir()
    (s / "user/new").write_text("new")
    (d / "user/old").write_text("old")
    (s / "same").write_text("same")
    (d / "same").write_text("same")
    (s / "link").symlink_to("../missing")
    (d / "link").symlink_to("../missing")
    result = reconcile_contents(roots, s, d)
    assert not result.failed
    assert (d / "user/new").read_text() == "new" and (d / "user/old").read_text() == "old"
    assert {"identical", "identical_link", "destination_only", "transferred"} <= {
        i.outcome for i in result.items
    }


def test_directory_version_and_type_overwrite(tmp_path):
    s, d, roots = setup(tmp_path)
    (s / "folder").mkdir()
    (s / "folder/file").write_text("content")
    (d / "folder").write_text("old")
    r = reconcile_contents(roots, s, d, decide=lambda c: Choice.KEEP_BOTH)
    assert not r.failed and (d / "folder_v01/file").read_text() == "content"
    r = reconcile_contents(roots, s, d, decide=lambda c: Choice.OVERWRITE)
    assert not r.failed and (d / "folder/file").read_text() == "content"
    assert (s / "folder/file").exists()


def test_unresolved_conflict_preserves_entries(tmp_path):
    s, d, roots = setup(tmp_path)
    (s / "a").write_text("new")
    (d / "a").write_text("old")
    r = reconcile_contents(roots, s, d)
    assert r.failed and r.items[0].outcome == "conflicting"
    assert (d / "a").read_text() == "old"


def test_failed_replacement_retains_old_content(tmp_path, monkeypatch):
    from seestar_toolkit.archive import reorganisation_reconciliation as module

    s, d, roots = setup(tmp_path)
    (s / "a").write_text("new")
    (d / "a").write_text("old")

    def fail(*args, **kwargs):
        raise OSError("injected preparation failure")

    monkeypatch.setattr(module, "copy_regular_file", fail)
    result = reconcile_contents(roots, s, d, decide=lambda c: Choice.OVERWRITE)
    assert result.failed and (d / "a").read_text() == "old"
    assert (s / "a").read_text() == "new"


def test_metadata_identity_and_directory_precedence(tmp_path):
    import os

    s, d, roots = setup(tmp_path)
    (s / "same").write_text("same")
    (d / "same").write_text("same")
    os.utime(d / "same", ns=(1_000_000_000, 2_000_000_000))
    (s / "new").write_text("new")
    os.utime(d, ns=(1_000_000_000, 3_000_000_000))
    result = reconcile_contents(roots, s, d)
    same = next(i for i in result.items if i.outcome == "identical")
    assert same.evidence.metadata_differences
    assert (d / "same").stat().st_mtime_ns == 2_000_000_000
    assert d.stat().st_mtime_ns == 3_000_000_000


def test_versions_do_not_nest_and_do_not_replace(tmp_path):
    s, d, roots = setup(tmp_path)
    (s / "final_v01.tif").write_text("new")
    (d / "final_v01.tif").write_text("old")
    (d / "final_v02.tif").write_text("existing")
    r = reconcile_contents(roots, s, d, decide=lambda c: Choice.KEEP_BOTH)
    assert not r.failed and (d / "final_v03.tif").read_text() == "new"
    assert (d / "final_v02.tif").read_text() == "existing"


def test_changed_source_during_decision_fails(tmp_path):
    s, d, roots = setup(tmp_path)
    (s / "a").write_text("new")
    (d / "a").write_text("old")

    def change(c):
        (s / "a").write_text("changed")
        return Choice.OVERWRITE

    r = reconcile_contents(roots, s, d, decide=change)
    assert r.failed and (d / "a").read_text() == "old"


@pytest.mark.parametrize("choice", [Choice.KEEP_BOTH, Choice.OVERWRITE, Choice.IGNORE])
def test_symbolic_link_conflicts_preserve_stored_targets(tmp_path, choice):
    import os

    s, d, roots = setup(tmp_path)
    target = tmp_path / "target"
    target.write_text("precious")
    (s / "link").symlink_to("../missing")
    (d / "link").symlink_to(target)
    result = reconcile_contents(roots, s, d, decide=lambda c: choice)
    assert not result.failed
    assert os.readlink(s / "link") == "../missing"
    assert target.read_text() == "precious"
    if choice is Choice.OVERWRITE:
        assert os.readlink(d / "link") == "../missing"
    elif choice is Choice.KEEP_BOTH:
        assert os.readlink(d / "link_v01") == "../missing"
    else:
        assert os.readlink(d / "link") == str(target)
