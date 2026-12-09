"""F008b-08: publication authorisation precedes all observation changes."""

import json
from dataclasses import replace

import pytest

from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive import reorganisation_recovery as recovery

from .test_reorganisation import observation, snapshot
from .test_reorganisation_observations import plan


def archives(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "destination"
    first = observation(source)
    second = observation(source, number="02", OBJECT="M 43")
    (source / "M 43").mkdir()
    second = second.rename(source / "M 43" / second.name)
    for group in ("M 42", "M 43"):
        (destination / group).mkdir(parents=True)
    return source, destination, first, second


def simulate_reduced(monkeypatch, destination):
    real = execution.probe_destination

    def probe(roots, directory):
        capabilities = real(roots, directory)
        if directory.is_relative_to(destination / "M 43"):
            return replace(capabilities, hard_links=False)
        return capabilities

    monkeypatch.setattr(execution, "probe_destination", probe)


@pytest.mark.parametrize("action", ["copy", "move"])
def test_later_group_requires_authorisation_before_any_observation_change(
    tmp_path, monkeypatch, action
):
    source, destination, first, second = archives(tmp_path)
    before = snapshot(source)
    simulate_reduced(monkeypatch, destination)
    record = tmp_path / "recovery.json"
    result = recovery.start_reorganisation(plan(source, destination), record, action=action)
    assert snapshot(source) == before
    assert not list(destination.rglob("observation_*"))
    assert first.exists() and second.exists()
    assert record.exists()
    assert all(item.outcome == "authorisation_required" for item in result.items)
    assert result.publication_requirements
    assert result.publication_requirements[0].directory == destination / "M 43"
    assert "incomplete bytes may be visible" in result.publication_requirements[0].warning
    assert all(row["status"] == "pending" for row in json.loads(record.read_text())["observations"])


@pytest.mark.parametrize("action", ["copy", "move"])
@pytest.mark.parametrize("reduced", [False, True])
def test_normal_and_explicitly_authorised_operations(tmp_path, monkeypatch, action, reduced):
    source, destination, first, second = archives(tmp_path)
    if reduced:
        simulate_reduced(monkeypatch, destination)
    result = recovery.start_reorganisation(
        plan(source, destination),
        tmp_path / "recovery.json",
        action=action,
        allow_reduced_publication=reduced,
    )
    assert [item.outcome for item in result.items] == ["complete", "complete"]
    for original, number in ((first, "01"), (second, "01")):
        target = (
            destination
            / original.parent.name
            / f"observation_{number}/fits_images/lights/Light.fit"
        )
        assert target.is_file()
        if action == "copy":
            marked = original.with_name(original.name + "_copied")
            assert target.read_bytes() == (marked / "fits_images/lights/Light.fit").read_bytes()
        else:
            assert not original.exists()
        assert not original.exists()


@pytest.mark.parametrize("action", ["copy", "move"])
def test_resume_gate_precedes_additional_changes_and_authorised_retry(
    tmp_path, monkeypatch, action
):
    source, destination, first, second = archives(tmp_path)
    real = execution.reconcile_contents

    def fail(*args, **kwargs):
        raise OSError("injected interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(
            plan(source, destination), tmp_path / "recovery.json", action=action
        )
    before_source, before_destination = snapshot(source), snapshot(destination)
    simulate_reduced(monkeypatch, destination)
    record = tmp_path / "recovery.json"
    before_record = record.read_bytes()
    result = recovery.resume_reorganisation(record)
    assert snapshot(source) == before_source
    # Probe parent mtime can change; observation contents and metadata must not.
    for path, value in before_destination.items():
        if "observation_" in str(path):
            assert snapshot(destination)[path] == value
    assert first.exists() and second.exists()
    assert record.read_bytes() == before_record
    assert result.publication_requirements
    assert all(item.outcome == "authorisation_required" for item in result.items)
    monkeypatch.setattr(execution, "reconcile_contents", real)
    result = recovery.resume_reorganisation(record, allow_reduced_publication=True)
    assert all(item.outcome == "recovered" for item in result.items)
    assert not first.exists() and not second.exists()
    assert len(list(destination.rglob("Light.fit"))) == 2


@pytest.mark.parametrize("action", ["copy", "move"])
def test_resume_preserves_completed_work_before_gating_remaining_groups(
    tmp_path, monkeypatch, action
):
    source, destination, first, second = archives(tmp_path)
    third = observation(source, number="03", OBJECT="M 44")
    (source / "M 44").mkdir()
    third = third.rename(source / "M 44" / third.name)
    (destination / "M 44").mkdir()
    real = execution.reconcile_contents

    def fail(roots, src, *args, **kwargs):
        if src.parent.name != "M 42":
            raise OSError("injected interruption")
        return real(roots, src, *args, **kwargs)

    record = tmp_path / "recovery.json"
    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        initial = recovery.start_reorganisation(plan(source, destination), record, action=action)
    assert [i.outcome for i in initial.items] == ["complete", "failed", "failed"]
    before_source = snapshot(source)
    completed = snapshot(destination / "M 42/observation_01")
    real_probe = execution.probe_destination

    def probe(roots, directory):
        cap = real_probe(roots, directory)
        return (
            replace(cap, hard_links=False)
            if directory.is_relative_to(destination / "M 44")
            else cap
        )

    monkeypatch.setattr(execution, "probe_destination", probe)
    result = recovery.resume_reorganisation(record)
    assert result.publication_requirements
    assert snapshot(source) == before_source
    assert snapshot(destination / "M 42/observation_01") == completed
    assert second.exists() and third.exists()
    result = recovery.resume_reorganisation(record, allow_reduced_publication=True)
    assert [i.outcome for i in result.items] == ["previously_completed", "recovered", "recovered"]


def test_completed_operations_need_no_publication_authorisation(tmp_path, monkeypatch):
    source, destination, _, _ = archives(tmp_path)
    record = tmp_path / "recovery.json"
    recovery.start_reorganisation(plan(source, destination), record)
    simulate_reduced(monkeypatch, destination)
    result = recovery.resume_reorganisation(record)
    assert [i.outcome for i in result.items] == ["previously_completed", "previously_completed"]
    assert not result.publication_requirements


def test_gate_precedes_retained_renumbering_artifact_recovery(tmp_path, monkeypatch):
    source, destination, _, _ = archives(tmp_path)
    # Earlier incoming work forces renumbering of this established observation.
    observation(destination, hour=23, name="Later.fit")
    record = tmp_path / "recovery.json"
    rename = execution._rename

    def fail_rename(root, src, dest):
        if src.name.startswith(".seestar-renumber-"):
            raise OSError("injected retained renumbering artifact")
        return rename(root, src, dest)

    def fail_reconciliation(*args, **kwargs):
        raise OSError("injected interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "_rename", fail_rename)
        guard.setattr(execution, "reconcile_contents", fail_reconciliation)
        recovery.start_reorganisation(plan(source, destination), record)
    assert list(destination.rglob(".seestar-renumber-*"))
    before_source, before_destination = snapshot(source), snapshot(destination)
    before_record = record.read_bytes()
    simulate_reduced(monkeypatch, destination)
    result = recovery.resume_reorganisation(record)
    assert result.publication_requirements
    assert snapshot(source) == before_source
    assert snapshot(destination) == before_destination
    assert record.read_bytes() == before_record
    result = recovery.resume_reorganisation(record, allow_reduced_publication=True)
    assert all(item.outcome == "recovered" for item in result.items)
    assert not list(destination.rglob(".seestar-renumber-*"))
    assert (destination / "M 42/observation_02/fits_images/lights/Later.fit").is_file()


def test_partial_move_is_preflighted_using_remaining_original_evidence(tmp_path, monkeypatch):
    source, destination, first, second = archives(tmp_path)
    (first / "user").write_text("remaining source")
    record = tmp_path / "recovery.json"
    unlink = execution.os.unlink
    reconcile = execution.reconcile_contents

    def fail_remove(path, *args, **kwargs):
        if str(path) == "user":
            raise PermissionError("injected partial move")
        return unlink(path, *args, **kwargs)

    def fail_second(roots, src, *args, **kwargs):
        if src == second:
            raise OSError("injected second group failure")
        return reconcile(roots, src, *args, **kwargs)

    with monkeypatch.context() as guard:
        guard.setattr(execution.os, "unlink", fail_remove)
        guard.setattr(execution, "reconcile_contents", fail_second)
        initial = recovery.start_reorganisation(plan(source, destination), record, action="move")
    assert [i.outcome for i in initial.items] == ["incomplete", "failed"]
    assert not (first / "fits_images/lights/Light.fit").exists()
    before_source, before_destination = snapshot(source), snapshot(destination)
    simulate_reduced(monkeypatch, destination)
    result = recovery.resume_reorganisation(record)
    assert result.publication_requirements
    assert snapshot(source) == before_source and snapshot(destination) == before_destination
    result = recovery.resume_reorganisation(record, allow_reduced_publication=True)
    assert all(i.outcome == "recovered" for i in result.items)
    assert not first.exists() and not second.exists()
    assert (destination / "M 42/observation_01/user").read_text() == "remaining source"


def test_nonexecutable_source_group_does_not_block_independent_recovery(tmp_path, monkeypatch):
    source, destination, first, second = archives(tmp_path)
    record = tmp_path / "recovery.json"

    def fail(*args, **kwargs):
        raise OSError("initial interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(plan(source, destination), record)
    (second / "changed").write_text("unverified content")
    simulate_reduced(monkeypatch, destination)
    result = recovery.resume_reorganisation(record)
    assert not result.publication_requirements
    assert [i.outcome for i in result.items] == ["recovered", "intervention_required"]
    assert first.with_name(first.name + "_copied").exists()
    assert second.exists() and (second / "changed").read_text() == "unverified content"


def test_authorisation_preserves_mandatory_capability_checks(tmp_path, monkeypatch):
    source, destination, first, second = archives(tmp_path)
    real = execution.probe_destination

    def probe(roots, directory):
        cap = real(roots, directory)
        if directory.is_relative_to(destination / "M 43"):
            return replace(cap, hard_links=False, timestamps=False)
        return cap

    monkeypatch.setattr(execution, "probe_destination", probe)
    result = recovery.start_reorganisation(
        plan(source, destination), tmp_path / "recovery.json", allow_reduced_publication=True
    )
    assert [i.outcome for i in result.items] == ["complete", "failed"]
    assert first.with_name(first.name + "_copied").exists()
    assert second.exists() and not (destination / "M 43/observation_01").exists()


def test_group_checks_reprobe_after_operation_preflight(tmp_path, monkeypatch):
    source, destination, first, second = archives(tmp_path)
    real = execution.probe_destination
    counts = {}

    def probe(roots, directory):
        cap = real(roots, directory)
        counts[directory] = counts.get(directory, 0) + 1
        if directory == destination / "M 43" and counts[directory] > 1:
            return replace(cap, hard_links=False)
        return cap

    monkeypatch.setattr(execution, "probe_destination", probe)
    result = recovery.start_reorganisation(plan(source, destination), tmp_path / "recovery.json")
    assert [i.outcome for i in result.items] == ["complete", "failed"]
    assert first.with_name(first.name + "_copied").exists()
    assert second.exists() and not (destination / "M 43/observation_01").exists()
