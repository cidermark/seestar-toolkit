"""BUG-004 U04: observation-local continuity to preview handoff only."""

import gc
import json
import os
import weakref
from collections import Counter
from dataclasses import replace

import pytest

from seestar_toolkit.archive import reorganisation_inventory as inventory
from seestar_toolkit.archive import reorganisation_recovery as recovery
from seestar_toolkit.archive import reorganisation_safety as safety
from seestar_toolkit.archive.reorganisation_models import (
    ObservationInventory,
    ReorganisationFailure,
)
from seestar_toolkit.archive.reorganisation_reconciliation import Choice

from .test_reorganisation import observation
from .test_reorganisation_observations import plan


class TrackedInventory(ObservationInventory):
    """Add weak-reference support only in tests, preserving immutable fields."""


def tracked_inventory(inv):
    return TrackedInventory(inv.directory, inv.items, inv.originals, inv.failures)


@pytest.mark.parametrize("action", ["copy", "move"])
@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("count", [1, 4])
def test_exact_one_inventory_and_n_pathname_hashes_saved(
    tmp_path, monkeypatch, action, existing, count
):
    """Force only U04 fallback for a deterministic equivalent before/after run."""

    def measure(reuse):
        root = tmp_path / str(reuse)
        root.mkdir()
        s, d = root / "src", root / "dest"
        source = observation(s)
        target = observation(d) if existing else None
        for n in range(count - 1):
            (source / f"user{n}").write_bytes(b"payload")
            if target:
                (target / f"user{n}").write_bytes(b"payload")
        prepared = plan(s, d)
        calls = Counter()
        continuity_inventories = []
        refs = []
        real_inventory = recovery.inventory_observation
        continuity = recovery._source_continuity
        pathname, descriptor = inventory.sha256_file, safety.hash_descriptor
        execute = recovery._execute_prepared

        def acquired(path):
            calls["inventory"] += 1
            return tracked_inventory(real_inventory(path))

        def hashed(path):
            calls["pathname"] += 1
            return pathname(path)

        def hashed_fd(fd):
            calls["descriptor"] += 1
            return descriptor(fd)

        def retained(*args):
            evidence = continuity(*args)
            assert len(evidence) == 5
            inv = evidence[4]
            continuity_inventories.append(tuple(inv.items))
            refs.append(weakref.ref(inv))
            # No change to any D03 eligibility or later verification.
            return evidence if reuse else (*evidence[:4], None)

        def executed(base, **kwargs):
            assert len(continuity_inventories) == 2  # preflight and main
            preview = tuple(c.source for c in base.observations[0].contents)
            assert preview == continuity_inventories[1]
            if reuse:
                assert all(a is b for a, b in zip(preview, continuity_inventories[1], strict=True))
            gc.collect()
            assert all(ref() is None for ref in refs)  # no inventory survives preparation
            return execute(base, **kwargs)

        with monkeypatch.context() as guard:
            guard.setattr(recovery, "inventory_observation", acquired)
            guard.setattr(recovery, "_source_continuity", retained)
            guard.setattr(recovery, "_execute_prepared", executed)
            guard.setattr(inventory, "sha256_file", hashed)
            guard.setattr(safety, "hash_descriptor", hashed_fd)
            result = recovery.start_reorganisation(prepared, root / "record", action=action)
        assert result.items[0].outcome == "complete"
        return calls

    before, after = measure(False), measure(True)
    assert before["inventory"] - after["inventory"] == 1
    assert before["pathname"] - after["pathname"] == count
    assert before["descriptor"] == after["descriptor"] > 0
    print(f"U04 {action=} {existing=} N={count}: {dict(before)} -> {dict(after)}")


@pytest.mark.parametrize("change", ["status", "report", "resolutions", "order", "missing_entry"])
def test_exact_fresh_checkpoint_requirements(tmp_path, monkeypatch, change):
    s, d = tmp_path / "src", tmp_path / "dest"
    source = observation(s)
    prepared = plan(s, d)
    continuity = recovery._source_continuity
    calls = 0

    def changed(saved, *roots):
        nonlocal calls
        evidence = continuity(saved, *roots)
        calls += 1
        if calls == 2:
            if change == "status":
                saved["status"] = "failed"
            elif change == "report":
                saved["report"] = []
            elif change == "resolutions":
                saved["resolutions"] = [{"source": "unexpected"}]
            elif change == "order":
                return (*evidence[:2], list(reversed(evidence[2])), *evidence[3:])
            else:
                return (*evidence[:2], evidence[2][:-1], *evidence[3:])
        return evidence

    def forbidden(*args, **kwargs):
        pytest.fail("inconsistent fresh checkpoint reached execution")

    monkeypatch.setattr(recovery, "_source_continuity", changed)
    monkeypatch.setattr(recovery, "_execute_prepared", forbidden)
    result = recovery.start_reorganisation(prepared, tmp_path / "record")
    assert result.items[0].outcome == "intervention_required"
    assert "Inconsistent fresh" in result.items[0].diagnostic
    assert source.exists()


@pytest.mark.parametrize("change", ["absent", "path", "failed"])
def test_unusable_inventory_falls_back_to_fresh_acquisition(tmp_path, monkeypatch, change):
    s, d = tmp_path / "src", tmp_path / "dest"
    source = observation(s)
    prepared = plan(s, d)
    continuity, acquire = recovery._source_continuity, recovery.inventory_observation
    calls, acquisitions = 0, []

    def changed(*args):
        nonlocal calls
        evidence = continuity(*args)
        calls += 1
        if calls == 2:
            inv = evidence[4]
            if change == "absent":
                inv = None
            elif change == "path":
                inv = replace(inv, directory=source.parent)
            else:
                inv = replace(inv, failures=(ReorganisationFailure(source, "failed"),))
            return (*evidence[:4], inv)
        return evidence

    def acquired(path):
        acquisitions.append(path)
        return acquire(path)

    monkeypatch.setattr(recovery, "_source_continuity", changed)
    monkeypatch.setattr(recovery, "inventory_observation", acquired)
    result = recovery.start_reorganisation(prepared, tmp_path / "record")
    assert result.items[0].outcome == "complete"
    assert acquisitions.count(source) == 4  # manifest, preflight, main, fresh preview


@pytest.mark.parametrize("kind", ["empty", "tree", "unreadable", "unsupported"])
def test_manifest_serialisation_and_failure_equivalence(tmp_path, monkeypatch, kind):
    root = tmp_path / "observation"
    root.mkdir()
    if kind != "empty":
        (root / "empty").mkdir()
        (root / "payload").write_bytes(b"linear data")
        (root / "link").symlink_to("./missing")
    if kind == "unsupported":
        os.mkfifo(root / "fifo")
    if kind == "unreadable":

        def unreadable(path):
            raise PermissionError("controlled unreadable file")

        monkeypatch.setattr(inventory, "sha256_file", unreadable)
    inv = inventory.inventory_observation(root)
    if inv.failures:
        for call in (lambda: recovery._inventory_manifest(inv), lambda: recovery._manifest(root)):
            with pytest.raises(ValueError) as error:
                call()
            assert str(error.value) == str(inv.failures)
    else:
        historical = [
            dict(path=str(i.relative_path), kind=i.kind, sha256=i.sha256, link_target=i.link_target)
            for i in inv.items
        ]
        assert recovery._inventory_manifest(inv) == historical == recovery._manifest(root)
        assert json.dumps(recovery._inventory_manifest(inv)) == json.dumps(historical)


@pytest.mark.parametrize("action", ["copy", "move"])
def test_interrupted_pending_resume_reacquires_preview_and_does_not_persist_inventory(
    tmp_path, monkeypatch, action
):
    s, d = tmp_path / "src", tmp_path / "dest"
    source = observation(s)
    prepared = plan(s, d)
    record = tmp_path / "record"
    refs = []
    acquire = recovery.inventory_observation

    def acquired(path):
        inv = tracked_inventory(acquire(path))
        refs.append(weakref.ref(inv))
        return inv

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt("before execution")

    with monkeypatch.context() as guard:
        guard.setattr(recovery, "inventory_observation", acquired)
        guard.setattr(recovery, "_execute_prepared", interrupt)
        with pytest.raises(KeyboardInterrupt):
            recovery.start_reorganisation(prepared, record, action=action)
    gc.collect()
    assert all(ref() is None for ref in refs)
    data = json.loads(record.read_text())
    assert set(data) == {
        "version",
        "source_root",
        "destination_root",
        "action",
        "cancelled",
        "renumber",
        "replacements",
        "observations",
    }
    assert set(data["observations"][0]) == {
        "source",
        "destination",
        "manifest",
        "destination_manifest",
        "resolutions",
        "status",
    }
    calls = []
    hashes = Counter()
    source_pass_hashes = []
    pathname, descriptor = inventory.sha256_file, safety.hash_descriptor

    def hashed(path):
        hashes["pathname"] += 1
        return pathname(path)

    def hashed_fd(fd):
        hashes["descriptor"] += 1
        return descriptor(fd)

    def fresh(path):
        calls.append(path)
        before = hashes["pathname"]
        inv = acquire(path)
        if path == source:
            source_pass_hashes.append(hashes["pathname"] - before)
        return inv

    with monkeypatch.context() as guard:
        guard.setattr(recovery, "inventory_observation", fresh)
        guard.setattr(inventory, "sha256_file", hashed)
        guard.setattr(safety, "hash_descriptor", hashed_fd)
        result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert calls.count(source) == 3  # independent preflight, main continuity, preview
    assert source_pass_hashes == [1, 1, 1]
    assert hashes["descriptor"] > 0


@pytest.mark.parametrize(
    "change", ["membership", "content", "link", "parent", "unreadable", "fifo"]
)
def test_later_changes_retain_source(tmp_path, monkeypatch, change):
    s, d = tmp_path / "src", tmp_path / "dest"
    source = observation(s)
    (source / "user").write_text("original")
    (source / "link").symlink_to("missing")
    prepared = plan(s, d)
    execute = recovery._execute_prepared

    def changed(base, **kwargs):
        if change == "membership":
            (source / "new").write_text("valuable")
        elif change == "content":
            (source / "user").write_text("modified")
        elif change == "link":
            (source / "link").unlink()
            (source / "link").symlink_to("./missing")
        elif change == "parent":
            source.rename(source.with_name("saved"))
            source.symlink_to("saved", target_is_directory=True)
        elif change == "fifo":
            (source / "user").unlink()
            os.mkfifo(source / "user")
        else:

            def fail(*args):
                raise PermissionError("unreadable after preview")

            monkeypatch.setattr(safety, "hash_descriptor", fail)
        return execute(base, **kwargs)

    monkeypatch.setattr(recovery, "_execute_prepared", changed)
    result = recovery.start_reorganisation(prepared, tmp_path / "record", action="move")
    assert result.items[0].outcome == "failed"
    assert os.path.lexists(source)


@pytest.mark.parametrize("change", ["content", "membership", "link"])
def test_conflict_callback_does_not_authorise_cleanup(tmp_path, change):
    s, d = tmp_path / "src", tmp_path / "dest"
    source, target = observation(s), observation(d)
    (source / "user").write_text("source")
    (target / "user").write_text("destination")
    (source / "link").symlink_to("missing")
    (target / "link").symlink_to("missing")

    def decide(conflict):
        if change == "content":
            (source / "user").write_text("changed")
        elif change == "membership":
            (source / "valuable").write_text("new")
        else:
            (source / "link").unlink()
            (source / "link").symlink_to("./missing")
        return Choice.IGNORE

    result = recovery.start_reorganisation(
        plan(s, d), tmp_path / "record", action="move", decide=decide
    )
    assert result.items[0].outcome == "failed"
    assert (source / "user").exists()


@pytest.mark.parametrize("change", ["content", "membership", "unreadable", "unsupported", "link"])
def test_main_continuity_failure_never_reaches_preview(tmp_path, monkeypatch, change):
    s, d = tmp_path / "src", tmp_path / "dest"
    source = observation(s)
    (source / "user").write_text("original")
    prepared = plan(s, d)
    preflight = recovery._operation_publication_requirements
    acquire = recovery.inventory_observation
    calls = []

    def after_preflight(data):
        requirements = preflight(data)
        if change == "content":
            (source / "user").write_text("changed")
        elif change == "membership":
            (source / "valuable").write_text("new")
        elif change == "link":
            (source / "user").unlink()
            (source / "user").symlink_to("missing")
        elif change == "unsupported":
            os.mkfifo(source / "fifo")
        else:

            def fail(path):
                raise PermissionError("main continuity unreadable")

            monkeypatch.setattr(inventory, "sha256_file", fail)
        return requirements

    def acquired(path):
        calls.append(path)
        return acquire(path)

    def forbidden(*args, **kwargs):
        pytest.fail("failed continuity reached preview execution")

    monkeypatch.setattr(recovery, "inventory_observation", acquired)
    monkeypatch.setattr(recovery, "_operation_publication_requirements", after_preflight)
    monkeypatch.setattr(recovery, "_execute_prepared", forbidden)
    result = recovery.start_reorganisation(prepared, tmp_path / "record", action="move")
    assert result.items[0].outcome == "intervention_required"
    assert calls.count(source) == 3  # no preview acquisition after failed continuity
    assert source.exists()


def test_missing_source_has_no_successful_inventory(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    s.mkdir()
    d.mkdir()
    saved = dict(
        source=str(s / "missing"), destination=str(d / "missing"), manifest=[], resolutions=[]
    )
    evidence = recovery._source_continuity(saved, s, d)
    assert evidence[2] == [] and evidence[4] is None


def test_preflight_inventory_is_discarded_before_probes(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s)
    prepared = plan(s, d)
    acquire, capabilities = recovery.inventory_observation, recovery._publication_capabilities
    refs = []

    def acquired(path):
        inv = tracked_inventory(acquire(path))
        refs.append(weakref.ref(inv))
        return inv

    def probed(*args):
        gc.collect()
        assert refs and all(ref() is None for ref in refs)
        return capabilities(*args)

    monkeypatch.setattr(recovery, "inventory_observation", acquired)
    monkeypatch.setattr(recovery, "_publication_capabilities", probed)
    assert (
        recovery.start_reorganisation(prepared, tmp_path / "record").items[0].outcome == "complete"
    )


def test_multiple_observations_own_only_their_main_inventory(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    first = observation(s)
    second = observation(s, number="02", name="Second.fit", hour=23)
    prepared = plan(s, d)
    acquire, execute = recovery.inventory_observation, recovery._execute_prepared
    acquisitions = {}
    refs = []

    def acquired(path):
        inv = tracked_inventory(acquire(path))
        acquisitions.setdefault(path, []).append(inv.items)
        refs.append(weakref.ref(inv))
        return inv

    def executed(base, **kwargs):
        gc.collect()
        assert all(ref() is None for ref in refs)
        for obs in base.observations:
            assert len(acquisitions[obs.source]) == 3  # initial, preflight, main
            preview = tuple(c.source for c in obs.contents)
            assert all(a is b for a, b in zip(preview, acquisitions[obs.source][-1], strict=True))
            assert all(
                a is not b for a, b in zip(preview, acquisitions[obs.source][-2], strict=True)
            )
        return execute(base, **kwargs)

    monkeypatch.setattr(recovery, "inventory_observation", acquired)
    monkeypatch.setattr(recovery, "_execute_prepared", executed)
    result = recovery.start_reorganisation(prepared, tmp_path / "record")
    assert [item.outcome for item in result.items] == ["complete", "complete"]
    assert set(acquisitions) == {first, second}
