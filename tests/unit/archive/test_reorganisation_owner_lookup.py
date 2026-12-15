"""BUG-004 S02: lexical ownership only; verification remains independent."""

import gc
import weakref
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from seestar_toolkit.archive import reorganisation_execution as transfers
from seestar_toolkit.archive import reorganisation_inventory as inventory
from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive import reorganisation_recovery as recovery
from seestar_toolkit.archive import reorganisation_safety as safety
from seestar_toolkit.archive.reorganisation_execution_models import (
    FoundationResult,
    FoundationStatus,
)
from seestar_toolkit.archive.reorganisation_reconciliation import (
    Choice,
    ReconciledItem,
)

from .test_reorganisation import observation
from .test_reorganisation_observations import plan


def scanning_owner(path, items):
    """The original selection rule, including stable max ties and absent owners."""
    owners = [i for i in items if i.source and path.is_relative_to(i.source)]
    return max(owners, key=lambda i: len(i.source.parts)) if owners else None


class CountedRecords:
    def __init__(self, items):
        self.items = items
        self.passes = 0
        self.visits = 0

    def __iter__(self):
        self.passes += 1
        for item in self.items:
            self.visits += 1
            yield item


class CountedIndex(dict):
    def __init__(self, values):
        super().__init__(values)
        self.probes = []

    def get(self, path):
        self.probes.append(path)
        return super().get(path)


@pytest.mark.parametrize("relative", [False, True])
def test_equivalence_for_lexical_paths_and_all_outcomes(relative, monkeypatch):
    root = Path("source" if relative else "/source")
    items = tuple(
        ReconciledItem(root / source if source is not None else None, Path(target), outcome)
        for source, target, outcome in [
            (None, "destination-only", "destination_only"),
            ("tree", "merged", "merged"),
            ("tree/nested", "nested_v01", "versioned"),
            ("tree/nested", "wrong-duplicate", "ignored"),
            ("tree/nested/exact", "overwritten", "overwritten"),
            ("tree/link", "ignored-link", "ignored"),
            ("identical", "identical", "identical"),
            ("transferred", "transferred", "transferred"),
            ("tree/../lexical", "literal-parent", "transferred"),
            (".", "root", "merged"),
        ]
    )

    def forbidden(*args, **kwargs):
        pytest.fail("owner selection accessed the filesystem")

    with monkeypatch.context() as guard:
        for method in ("resolve", "stat", "lstat", "readlink"):
            guard.setattr(Path, method, forbidden)
        index = execution._owner_index(items)
        assert len(index) == len({i.source for i in items if i.source is not None})
        for suffix in (
            "tree",
            "tree/nested",
            "tree/nested/exact",
            "tree/nested/exact/child",
            "tree/nested/deep/leaf",
            "tree/link",
            "tree/link/child",
            "treeish/leaf",
            "identical",
            "transferred",
            "tree/../lexical/child",
            ".",
        ):
            path = root / suffix
            assert execution._find_owner(path, index) is scanning_owner(path, items)
        assert execution._find_owner(root / "tree/nested/child", index) is items[2]
        assert execution._find_owner(Path("/outside"), index) is None
        assert execution._find_owner(Path("other"), index) is None


def test_missing_owner_and_component_boundary():
    item = ReconciledItem(Path("/source/tree"), Path("/target"), "merged")
    items = (ReconciledItem(None, Path("/destination-only"), "identical"), item)
    index = execution._owner_index(items)
    for path in (Path("/source/treeish/leaf"), Path("/source"), Path("source/tree")):
        assert execution._find_owner(path, index) is scanning_owner(path, items) is None
    probes = CountedIndex(index)
    assert execution._find_owner(Path("/source/tree/deep/leaf"), probes) is item
    assert probes.probes == [
        Path("/source/tree/deep/leaf"),
        Path("/source/tree/deep"),
        Path("/source/tree"),
    ]
    probes.probes.clear()
    assert execution._find_owner(item.source, probes) is item
    assert probes.probes == [item.source]


@pytest.mark.parametrize("size", [8, 32, 128])
def test_deterministic_record_and_path_probe_counts(size):
    items = tuple(
        ReconciledItem(Path(f"/source/tree{n}"), Path(f"/target/tree{n}"), "merged")
        for n in range(size)
    )
    paths = [Path(f"/source/tree{n}/nested/leaf") for n in range(size)]
    # Include misses, duplicates and null sources in the measured result set.
    items += (replace(items[0], outcome="ignored"), ReconciledItem(None, Path("/d"), "merged"))
    paths.append(Path("/outside/missing"))
    old = CountedRecords(items)
    expected = [scanning_owner(p, old) for p in paths]
    records = CountedRecords(items)
    index = CountedIndex(execution._owner_index(records))
    actual = [execution._find_owner(p, index) for p in paths]
    assert all(a is b for a, b in zip(actual, expected, strict=True))
    assert old.passes == len(paths)
    assert old.visits == len(paths) * len(items)
    assert records.passes == 1 and records.visits == len(items)
    assert len(index) == size
    assert len(index.probes) == 3 * size + 3
    assert len(index.probes) <= sum(len(p.parents) + 1 for p in paths)
    print(
        f"S02 E={len(paths)} R={len(items)}: {old.visits} scans -> "
        f"{records.visits} index visits + {len(index.probes)} probes"
    )


@pytest.mark.parametrize("depth", [1, 4, 16])
def test_lookup_probes_are_bounded_by_lexical_depth(depth):
    path = Path("/source").joinpath(*(f"level{n}" for n in range(depth)))
    owner = ReconciledItem(Path("/source"), Path("/target"), "transferred")
    index = CountedIndex(execution._owner_index((owner,)))
    assert execution._find_owner(path, index) is owner
    assert len(index.probes) == depth + 1
    index.clear()
    index.probes.clear()
    assert execution._find_owner(path, index) is None
    assert index.probes == [path, *path.parents]


@pytest.mark.parametrize("action", ["copy", "move"])
@pytest.mark.parametrize("choice", [Choice.IGNORE, Choice.KEEP_BOTH, Choice.OVERWRITE])
def test_real_reconciliation_mapping_order_and_checksums(tmp_path, monkeypatch, action, choice):
    """Run the same execution with old/new lookup and count real mandatory hashes."""

    def measure(indexed):
        root = tmp_path / str(indexed)
        source, destination = root / "src", root / "dest"
        original, target = observation(source), observation(destination)
        (original / "merged").mkdir()
        (target / "merged").mkdir()
        (original / "merged/new").write_text("transferred")
        (target / "merged/precious").write_text("destination-only")
        (original / "directory").mkdir()
        (original / "directory/leaf").write_text("descendant")
        (target / "directory").write_text("conflict with directory")
        (original / "link").symlink_to("../missing-source")
        (target / "link").symlink_to("../missing-destination")
        (original / "overlap").write_text("incoming")
        (target / "overlap").write_text("existing")
        prepared = plan(source, destination)
        original_order = [i.relative_path for i in inventory.inventory_observation(original).items]
        hashes = Counter()
        visits, builds, ready = [], [], []
        pathname, descriptor = inventory.sha256_file, safety.hash_descriptor
        build, lookup, verify = (
            execution._owner_index,
            execution._find_owner,
            execution.verify_identical,
        )
        selected = []

        def counted_build(items):
            builds.append(items)
            records = CountedRecords(items)
            index = build(records) if indexed else items
            if indexed:
                assert records.passes == 1 and records.visits == len(items)
            return index

        def counted_lookup(path, index):
            owner = lookup(path, index) if indexed else scanning_owner(path, index)
            assert owner is scanning_owner(path, builds[-1])
            selected.append((path.relative_to(original), owner.outcome if owner else None))
            return owner

        def hashed(path):
            hashes["pathname"] += 1
            return pathname(path)

        def hashed_fd(fd):
            hashes["descriptor"] += 1
            return descriptor(fd)

        def verified(roots, path, dest, evidence):
            visits.append((path.relative_to(original), dest.relative_to(target)))
            return verify(roots, path, dest, evidence)

        def progress(event, payload):
            if event == "ready":
                ready.extend(payload["resolutions"])

        with monkeypatch.context() as guard:
            guard.setattr(execution, "_owner_index", counted_build)
            guard.setattr(execution, "_find_owner", counted_lookup)
            guard.setattr(execution, "verify_identical", verified)
            guard.setattr(inventory, "sha256_file", hashed)
            guard.setattr(safety, "hash_descriptor", hashed_fd)
            guard.setattr(transfers, "hash_descriptor", hashed_fd)
            result = execution._execute_prepared(
                prepared, action=action, decide=lambda c: choice, progress=progress
            )
        assert result.status == "complete"
        assert len(builds) == 1
        assert [p for p, _ in selected] == original_order
        assert [Path(r["source"]).relative_to(original) for r in ready] == [p for p, _ in selected]
        assert (target / "merged/precious").read_text() == "destination-only"
        if choice == Choice.KEEP_BOTH:
            assert (target / "directory_v01/leaf").read_text() == "descendant"
            assert (target / "overlap_v01").read_text() == "incoming"
        elif choice == Choice.OVERWRITE:
            assert (target / "directory/leaf").read_text() == "descendant"
            assert (target / "overlap").read_text() == "incoming"
        else:
            assert (target / "directory").read_text() == "conflict with directory"
        assert hashes["pathname"] > 0 and hashes["descriptor"] > 0
        print(f"S02 {indexed=} {action=} {choice.name}: {dict(hashes)}")
        return hashes, visits, selected

    assert measure(False) == measure(True)


@pytest.mark.parametrize("phase", ["final", "predelete", "missing", "interrupt"])
def test_failures_preserve_source_and_release_index(tmp_path, monkeypatch, phase):
    source, destination = tmp_path / "src", tmp_path / "dest"
    original = observation(source)
    prepared = plan(source, destination)
    build, verify, reconcile = (
        execution._owner_index,
        execution.verify_identical,
        execution.reconcile_contents,
    )
    refs, calls = [], []

    def tracked(items):
        index = CountedIndex(build(items))
        refs.append(weakref.ref(index))
        return index

    def verified(*args):
        calls.append(args[1])
        if phase == "interrupt":
            raise KeyboardInterrupt("final verification interrupted")
        if phase == "final" or (phase == "predelete" and len(calls) == 2):
            return FoundationResult(FoundationStatus.VERIFICATION_FAILURE)
        return verify(*args)

    def reconciled(*args, **kwargs):
        result = reconcile(*args, **kwargs)
        return replace(result, items=()) if phase == "missing" else result

    monkeypatch.setattr(execution, "_owner_index", tracked)
    monkeypatch.setattr(execution, "verify_identical", verified)
    monkeypatch.setattr(execution, "reconcile_contents", reconciled)
    if phase == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            execution._execute_prepared(prepared, action="move")
        assert len(calls) == 1
    elif phase == "missing":
        # Preserve the existing failure *after* successful content verification.
        with pytest.raises(AttributeError, match="outcome"):
            execution._execute_prepared(prepared, action="move")
        assert len(calls) == 1
    else:
        result = execution._execute_prepared(prepared, action="move")
        assert result.status == "failed"
        assert (
            "verification failed" if phase == "final" else "changed before removal"
        ) in result.diagnostic
        assert len(calls) == (1 if phase == "final" else 2)
    gc.collect()
    assert len(refs) == 1 and refs[0]() is None
    assert (original / "fits_images/lights/Light.fit").is_file()
    assert not original.with_name(original.name + "_copied").exists()


@pytest.mark.parametrize("cancelled", [False, True])
def test_no_index_for_unsuccessful_reconciliation(tmp_path, monkeypatch, cancelled):
    source, destination = tmp_path / "src", tmp_path / "dest"
    original = observation(source)
    target = observation(destination)
    (original / "conflict").write_text("source")
    (target / "conflict").write_text("destination")
    prepared = plan(source, destination)

    def forbidden(*args):
        pytest.fail("reconciliation exit constructed an owner index")

    monkeypatch.setattr(execution, "_owner_index", forbidden)
    result = execution._execute_prepared(
        prepared, action="move", decide=(lambda c: Choice.CANCEL) if cancelled else None
    )
    assert result.status == ("cancelled" if cancelled else "failed")
    assert (original / "conflict").read_text() == "source"


@pytest.mark.parametrize("action", ["copy", "move"])
def test_observation_local_indexes_fresh_resume_and_completion_bypass(
    tmp_path, monkeypatch, action
):
    source, destination = tmp_path / "src", tmp_path / "dest"
    observation(source)
    observation(source, number="02", name="Other.fit", hour=23)
    prepared = plan(source, destination)
    record = tmp_path / "record"
    build = execution._owner_index
    refs = []

    def tracked(items):
        gc.collect()
        assert all(ref() is None for ref in refs)
        index = CountedIndex(build(items))
        refs.append(weakref.ref(index))
        return index

    monkeypatch.setattr(execution, "_owner_index", tracked)

    def interrupted(base, **kwargs):
        raise KeyboardInterrupt("pending before execution")

    with monkeypatch.context() as guard:
        guard.setattr(recovery, "_execute_prepared", interrupted)
        with pytest.raises(KeyboardInterrupt):
            recovery.start_reorganisation(prepared, record, action=action)
    assert not refs
    resumed = recovery.resume_reorganisation(record)
    assert [i.outcome for i in resumed.items] == ["recovered", "recovered"]
    assert len(refs) == 2 and all(ref() is None for ref in refs)
    assert all(
        i.outcome == "previously_completed" for i in recovery.resume_reorganisation(record).items
    )
    assert len(refs) == 2
    # A separate fresh invocation owns new indexes, never resumed evidence.
    other = tmp_path / "fresh"
    observation(other / "src")
    fresh = recovery.start_reorganisation(
        plan(other / "src", other / "dest"), other / "record", action=action
    )
    assert fresh.items[0].outcome == "complete"
    assert len(refs) == 3 and all(ref() is None for ref in refs)
