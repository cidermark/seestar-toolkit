"""BUG-004d.2: bounded inventory evidence, independent candidate decisions."""

import gc
import os
import weakref
from collections import Counter
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from seestar_toolkit.archive import reorganisation_execution as execution
from seestar_toolkit.archive import reorganisation_inventory as inventories
from seestar_toolkit.archive import reorganisation_observations as observations
from seestar_toolkit.archive import reorganisation_recognition as recognition
from seestar_toolkit.archive import reorganisation_recovery as recovery
from seestar_toolkit.archive import reorganisation_safety as safety
from seestar_toolkit.archive.reorganisation import plan_archive_reorganisation
from seestar_toolkit.archive.reorganisation_execution_models import FoundationStatus
from seestar_toolkit.archive.reorganisation_models import ReorganisationFailure

from .test_reorganisation import observation


def counters(monkeypatch):
    acquire = Mock(wraps=recognition.inventory_observation)
    digest = Mock(wraps=inventories.sha256_file)
    metadata = Mock(wraps=recognition.inspect_fits)
    monkeypatch.setattr(recognition, "inventory_observation", acquire)
    monkeypatch.setattr(inventories, "sha256_file", digest)
    monkeypatch.setattr(recognition, "inspect_fits", metadata)
    return acquire, digest, metadata


@pytest.mark.parametrize("ancestor", [False, True])
def test_explicit_root_recognised_once_with_equivalent_result(tmp_path, monkeypatch, ancestor):
    root = tmp_path / ("observation_98" if ancestor else "source")
    selected = observation(root)
    expected = recognition.recognise_archive(root, "{target}")
    calls = Mock(wraps=recognition.recognise_archive)
    monkeypatch.setattr(recognition, "recognise_archive", calls)
    acquire, digest, metadata = counters(monkeypatch)
    assert recognition.recognise_source(selected, root, "{target}") == expected
    assert calls.call_count == acquire.call_count == digest.call_count == metadata.call_count == 1


@pytest.mark.parametrize("damage", ["empty", "nested", "inside", "outside"])
def test_explicit_validation_diagnostics_preserved(tmp_path, damage):
    root = tmp_path / "observation_98"
    selected = observation(root)
    if damage == "empty":
        root = tmp_path / "empty"
        root.mkdir()
        expected = "No recognised Toolkit observations"
    elif damage == "nested":
        observation(root / "nested")
        expected = "hierarchy"
    elif damage == "inside":
        selected = selected / "fits_images"
        expected = "Selection is inside an observation"
    else:
        selected = tmp_path
        expected = "outside the source archive root"
    with pytest.raises(ValueError, match=expected):
        recognition.recognise_source(selected, root, "{target}")


def enclosure(tmp_path):
    # Four ancestors are entirely synthetic and contained in this fixture.
    root = tmp_path / "a/b/source"
    paths = [
        observation(root, ("target", "session_end_date", "telescope", "location"), number=n)
        for n in ("01", "02")
    ]
    return paths[0].parent, paths


def test_overlapping_candidates_preserve_decisions_and_reduce_hashes(tmp_path, monkeypatch):
    root, paths = enclosure(tmp_path)
    descriptor_digest = Mock(wraps=safety.hash_descriptor)
    monkeypatch.setattr(safety, "hash_descriptor", descriptor_digest)
    acquire, digest, metadata = counters(monkeypatch)
    discover = Mock(wraps=recognition.discover_archive)
    identify = Mock(wraps=recognition._identify)
    matches = Mock(wraps=recognition._matches)
    monkeypatch.setattr(recognition, "discover_archive", discover)
    monkeypatch.setattr(recognition, "_identify", identify)
    monkeypatch.setattr(recognition, "_matches", matches)
    # Reference retains independent acquisition for every candidate.
    with monkeypatch.context() as guard:
        guard.setattr(
            recognition._RecognitionContext,
            "inventory",
            lambda self, p: recognition.inventory_observation(p),
        )
        expected = recognition.recognise_source(root, None, None)
    baseline = (acquire.call_count, digest.call_count, metadata.call_count)
    discovery_calls = discover.call_args_list[:]
    identify_calls = identify.call_args_list[:]
    match_calls = matches.call_args_list[:]
    for spy in (acquire, digest, metadata, discover, identify, matches):
        spy.reset_mock()
    actual = recognition.recognise_source(root, None, None)
    assert actual == expected and actual.root == paths[0].parents[4]
    assert baseline == (8, 8, 8)
    assert descriptor_digest.call_count == 0  # Recognition hashes pathnames only.
    assert (acquire.call_count, digest.call_count, metadata.call_count) == (2, 2, 8)
    assert Counter(c.args[0] for c in acquire.call_args_list) == Counter(paths)
    assert discover.call_args_list == discovery_calls
    assert identify.call_args_list == identify_calls
    assert matches.call_args_list == match_calls
    assert [c.args[0] for c in identify.call_args_list] == list(paths[0].parents)[1:5]


def test_discovery_depends_on_candidate_hierarchy_depth(tmp_path):
    root = tmp_path / "root"
    boundary = root / "observation_90"
    nested = observation(boundary)
    context = recognition._RecognitionContext()
    outer = recognition.recognise_archive(root, "{location}/{target}", _context=context)
    assert [item.path for item in outer.observations] == [nested]
    # The same name is an observation boundary with no explicit hierarchy.
    _, paths, _ = recognition.discover_archive(root)
    assert paths == [boundary]
    assert context.inventory(boundary).directory == boundary
    assert context.inventory(nested).directory == nested


@pytest.mark.parametrize("failure", ["returned", "value", "os", "runtime"])
def test_failures_are_not_cached_or_translated(tmp_path, monkeypatch, failure):
    path = observation(tmp_path / "source")
    real = recognition.inventory_observation
    successful = real(path)
    failed = replace(successful, failures=(ReorganisationFailure(path, "injected"),))
    errors = {"value": ValueError, "os": OSError, "runtime": RuntimeError}
    first = failed if failure == "returned" else errors[failure]("injected")
    acquire = Mock(side_effect=[first, successful])
    monkeypatch.setattr(recognition, "inventory_observation", acquire)
    context = recognition._RecognitionContext()
    if failure == "returned":
        assert context.inventory(path) == failed
    else:
        with pytest.raises(errors[failure], match="injected"):
            context.inventory(path)
    assert context.inventory(path) is successful
    assert context.inventory(path) is successful
    assert acquire.call_count == 2


@pytest.mark.parametrize("error", [ValueError, OSError, RuntimeError])
def test_candidate_exception_handling_unchanged(tmp_path, monkeypatch, error):
    root, paths = enclosure(tmp_path)
    identify = recognition._identify
    seen = []

    def fail_first(candidate, *args):
        seen.append(candidate)
        if candidate == paths[0].parents[1]:
            raise error("candidate failure")
        return identify(candidate, *args)

    monkeypatch.setattr(recognition, "_identify", fail_first)
    if error is ValueError:
        assert recognition.recognise_source(root, None, None).root == paths[0].parents[4]
    else:
        with pytest.raises(error, match="candidate failure"):
            recognition.recognise_source(root, None, None)
    assert len(seen) == (4 if error is ValueError else 1)


@pytest.mark.parametrize(
    "mutation", ["content", "add", "remove", "replace", "link", "parent_link", "link_text"]
)
def test_known_changes_reject_reuse(tmp_path, monkeypatch, mutation):
    path = observation(tmp_path / "source")
    payload = path / "payload"
    payload.write_bytes(b"before")
    link = path / "link"
    link.symlink_to("missing")
    acquire, _, _ = counters(monkeypatch)
    context = recognition._RecognitionContext()
    first = context.inventory(path)
    if mutation == "content":
        before = payload.stat()
        payload.write_bytes(b"after!")
        os.utime(payload, ns=(before.st_atime_ns, before.st_mtime_ns))
    elif mutation == "add":
        (path / "new").write_bytes(b"new")
    elif mutation == "remove":
        payload.unlink()
    elif mutation in {"replace", "link"}:
        moved = path.with_name("saved")
        path.rename(moved)
        if mutation == "replace":
            path.mkdir()
        else:
            path.symlink_to(moved, target_is_directory=True)
    elif mutation == "parent_link":
        parent = path.parent
        moved = parent.with_name("saved")
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)
    else:
        link.unlink()
        link.symlink_to("other")
    second = context.inventory(path)
    assert second is not first and acquire.call_count == 2
    if mutation in {"link", "parent_link"}:
        assert second.failures
    if mutation == "content":
        assert second.items != first.items


def test_disappearance_and_guard_failure_do_not_reuse(tmp_path, monkeypatch):
    path = observation(tmp_path / "source")
    acquire, _, _ = counters(monkeypatch)
    context = recognition._RecognitionContext()
    first = context.inventory(path)
    path.rename(path.with_name("saved"))
    assert context.inventory(path).failures
    assert acquire.call_count == 2
    assert first.directory == path


def test_mutation_during_acquisition_is_not_cached(tmp_path, monkeypatch):
    path = observation(tmp_path / "source")
    real = recognition.inventory_observation
    calls = []

    def mutate(p):
        calls.append(p)
        result = real(p)
        (p / "new").write_text(str(len(calls)))
        return result

    monkeypatch.setattr(recognition, "inventory_observation", mutate)
    context = recognition._RecognitionContext()
    assert context.inventory(path) != context.inventory(path)
    assert calls == [path, path]


def test_inventory_and_items_are_immutable(tmp_path):
    path = observation(tmp_path / "source")
    context = recognition._RecognitionContext()
    inventory = context.inventory(path)
    assert context.inventory(path) is inventory
    with pytest.raises(FrozenInstanceError):
        inventory.items = ()
    with pytest.raises(FrozenInstanceError):
        inventory.items[-1].sha256 = "changed"


@pytest.mark.parametrize("exception", [False, True])
def test_context_disposed_and_next_invocation_fresh(tmp_path, monkeypatch, exception):
    root, _ = enclosure(tmp_path)
    contexts = []
    real = recognition._RecognitionContext

    def create():
        context = real()
        contexts.append(weakref.ref(context))
        return context

    monkeypatch.setattr(recognition, "_RecognitionContext", create)
    acquire, digest, _ = counters(monkeypatch)
    if exception:
        with monkeypatch.context() as guard:
            guard.setattr(recognition, "_identify", Mock(side_effect=RuntimeError("injected")))
            with pytest.raises(RuntimeError):
                recognition.recognise_source(root, None, None)
    else:
        recognition.recognise_source(root, None, None)
    gc.collect()
    assert contexts[0]() is None
    before = acquire.call_count
    recognition.recognise_source(root, None, None)
    assert acquire.call_count == before + 2
    assert digest.call_count == acquire.call_count
    gc.collect()
    assert len(contexts) == 2 and all(ref() is None for ref in contexts)


def test_execution_revalidation_acquires_fresh_inventory_and_hashes(tmp_path, monkeypatch):
    root = tmp_path / "source"
    path = observation(root)
    acquire, digest, _ = counters(monkeypatch)
    plan = plan_archive_reorganisation(
        root, tmp_path / "dest", source_archive_root=root, hierarchy_template="{target}"
    )
    assert not plan.failures
    acquire.reset_mock()
    digest.reset_mock()
    assert execution.revalidate_plan(plan).status is FoundationStatus.VERIFIED
    assert [c.args[0] for c in acquire.call_args_list] == [path]
    assert [c.args[0] for c in digest.call_args_list] == [path / "fits_images/lights/Light.fit"]


def test_recovery_resume_has_fresh_inventory_evidence(tmp_path, monkeypatch):
    root = tmp_path / "source"
    path = observation(root)
    record = tmp_path / "recovery.json"
    plan = plan_archive_reorganisation(
        root, tmp_path / "dest", source_archive_root=root, hierarchy_template="{target}"
    )
    with monkeypatch.context() as guard:
        guard.setattr(observations, "reconcile_contents", Mock(side_effect=OSError("interrupted")))
        first = recovery.start_reorganisation(plan, record)
    assert first.items[0].outcome == "failed"
    acquire, digest, _ = counters(monkeypatch)
    resumed_inventory = Mock(wraps=recovery.inventory_observation)
    monkeypatch.setattr(recovery, "inventory_observation", resumed_inventory)
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert acquire.call_count == 0  # Recovery uses its own fresh inventory path.
    assert path in [c.args[0] for c in resumed_inventory.call_args_list]
    assert path / "fits_images/lights/Light.fit" in [c.args[0] for c in digest.call_args_list]


def test_tied_highest_candidates_remain_ambiguous(tmp_path, monkeypatch):
    root = tmp_path / "a/b/source"
    paths = [observation(root, number=n) for n in ("01", "02")]
    acquire, digest, metadata = counters(monkeypatch)
    identify = Mock(wraps=recognition._identify)
    monkeypatch.setattr(recognition, "_identify", identify)
    with pytest.raises(ValueError, match="Source archive root is ambiguous"):
        recognition.recognise_source(root, None, None)
    assert identify.call_count == 4
    assert acquire.call_count == digest.call_count == len(paths)
    assert metadata.call_count == 8


def test_shared_inventories_do_not_hide_incompatible_whole_candidate(tmp_path, monkeypatch):
    root = tmp_path / "outer/source"
    good = observation(root)
    bad = observation(root.parent, ("target", "location", "telescope"), number="09")
    acquire, digest, _ = counters(monkeypatch)
    context = recognition._RecognitionContext()
    expected = recognition.recognise_archive(root, "{target}", _context=context)
    with pytest.raises(ValueError, match="hierarchy"):
        recognition.recognise_archive(root.parent, "{location}/{target}", _context=context)
    assert recognition.recognise_archive(root, "{target}", _context=context) == expected
    assert Counter(c.args[0] for c in acquire.call_args_list) == Counter([good, bad])
    assert digest.call_count == 2


def test_fits_failures_are_reinspected_for_each_candidate(tmp_path, monkeypatch):
    root, paths = enclosure(tmp_path)
    acquire, digest, _ = counters(monkeypatch)
    metadata = Mock(side_effect=ValueError("bad FITS"))
    monkeypatch.setattr(recognition, "inspect_fits", metadata)
    with pytest.raises(ValueError, match="ambiguous"):
        recognition.recognise_source(root, None, None)
    assert acquire.call_count == digest.call_count == len(paths)
    assert metadata.call_count == 8


def test_relative_paths_are_not_reusable(tmp_path, monkeypatch):
    path = observation(tmp_path / "source")
    monkeypatch.chdir(tmp_path)
    acquire, _, _ = counters(monkeypatch)
    context = recognition._RecognitionContext()
    relative = path.relative_to(tmp_path)
    assert context.inventory(relative) == context.inventory(relative)
    assert acquire.call_count == 2


def test_guard_read_failure_falls_back_to_fresh_inventory(tmp_path, monkeypatch):
    path = observation(tmp_path / "source")
    context = recognition._RecognitionContext()
    first = context.inventory(path)
    iterate = Path.iterdir
    blocked = path / "fits_images"

    def fail(p):
        if p == blocked:
            raise PermissionError("guard and inventory cannot enumerate")
        return iterate(p)

    acquire, _, _ = counters(monkeypatch)
    with monkeypatch.context() as guard:
        guard.setattr(Path, "iterdir", fail)
        assert context.inventory(path).failures
    assert context.inventory(path) == first
    assert acquire.call_count == 2


@pytest.mark.parametrize("exception", [False, True])
def test_retained_context_is_empty_even_if_caller_retains_traceback(
    tmp_path, monkeypatch, exception
):
    root, _ = enclosure(tmp_path)
    context = recognition._RecognitionContext()
    monkeypatch.setattr(recognition, "_RecognitionContext", lambda: context)
    if exception:
        monkeypatch.setattr(recognition, "_identify", Mock(side_effect=RuntimeError("injected")))
        with pytest.raises(RuntimeError) as caught:
            recognition.recognise_source(root, None, None)
        assert caught.value.__traceback__ is not None
    else:
        recognition.recognise_source(root, None, None)
    assert context._inventories == {}


def test_failed_candidate_inventory_is_reacquired_by_later_candidate(tmp_path, monkeypatch):
    root, paths = enclosure(tmp_path)
    real = recognition.inventory_observation
    seen = Counter()

    def acquire(path):
        seen[path] += 1
        result = real(path)
        if path == paths[0] and seen[path] == 1:
            return replace(result, failures=(ReorganisationFailure(path, "transient failure"),))
        return result

    monkeypatch.setattr(recognition, "inventory_observation", acquire)
    result = recognition.recognise_source(root, None, None)
    assert result.root == paths[0].parents[4]
    assert not any(item.failures for item in result.observations)
    assert seen == Counter({paths[0]: 2, paths[1]: 1})


def test_mutation_between_candidates_forces_new_acquisition(tmp_path, monkeypatch):
    root, paths = enclosure(tmp_path)
    payload = paths[0] / "processing"
    payload.write_text("before")
    identify = recognition._identify
    calls = []

    def change_after_first(*args):
        result = identify(*args)
        calls.append(args[0])
        if len(calls) == 1:
            payload.write_text("changed")
        return result

    acquire, _, _ = counters(monkeypatch)
    monkeypatch.setattr(recognition, "_identify", change_after_first)
    result = recognition.recognise_source(root, None, None)
    assert result.root == paths[0].parents[4]
    assert Counter(c.args[0] for c in acquire.call_args_list) == Counter({paths[0]: 2, paths[1]: 1})
    latest = inventories.inventory_observation(paths[0])
    assert result.observations[0].inventory == latest
