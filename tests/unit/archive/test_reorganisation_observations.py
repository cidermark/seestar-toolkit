"""Step 3 plan execution using isolated genuine FITS observation fixtures."""

import os
from dataclasses import replace

import pytest

from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive.reorganisation import plan_archive_reorganisation
from seestar_toolkit.archive.reorganisation_reconciliation import Choice

from .test_reorganisation import observation


def plan(source, destination):
    result = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures
    return result


@pytest.mark.parametrize("action", ["copy", "move"])
def test_complete_observation(tmp_path, action):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    (original / "link").symlink_to("../missing")
    (original / "user").mkdir()
    (original / "user/final").write_bytes(b"processed")
    prepared = plan(s, d)
    result = execution.execute_reorganisation(prepared, action=action)
    assert result.status == "complete"
    target = prepared.observations[0].destination
    assert (target / "user/final").read_bytes() == b"processed"
    assert os.readlink(target / "link") == "../missing"
    if action == "copy":
        assert not original.exists() and original.with_name(original.name + "_copied").is_dir()
    else:
        assert not original.exists() and not original.with_name(original.name + "_copied").exists()


@pytest.mark.parametrize("action", ["copy", "move"])
def test_identical_and_ignore(tmp_path, action):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    (original / "processing").write_text("source")
    (target / "processing").write_text("destination")
    fits = target / "fits_images/lights/Light.fit"
    os.utime(fits, ns=(1_000_000_000, 2_000_000_000))
    result = execution.execute_reorganisation(
        plan(s, d), action=action, decide=lambda c: Choice.IGNORE_ALL
    )
    assert result.status == "complete"
    assert (target / "processing").read_text() == "destination"
    assert fits.stat().st_mtime_ns == 2_000_000_000
    assert not original.exists()


def test_renumber_existing_observation_preserves_content(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s, hour=20)
    existing = observation(d, hour=23, name="Later.fit")
    (existing / "precious").write_text("preserve")
    prepared = plan(s, d)
    assert prepared.renumberings
    result = execution.execute_reorganisation(prepared)
    assert result.status == "complete"
    assert (existing.with_name("observation_02") / "precious").read_text() == "preserve"
    assert (existing / "fits_images/lights/Light.fit").is_file()


def test_cancel_stops_marking_and_further_observations(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    (original / "processing").write_text("source")
    (target / "processing").write_text("dest")
    result = execution.execute_reorganisation(plan(s, d), decide=lambda c: Choice.CANCEL)
    assert result.status == "cancelled" and original.exists()
    assert not original.with_name(original.name + "_copied").exists()


def test_stale_plan_preserves_source(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    prepared = plan(s, d)
    (original / "new").write_text("unexpected")
    result = execution.execute_reorganisation(prepared, action="move")
    assert result.status == "failed" and original.exists() and not d.exists()


def test_copy_marker_collision_preserves_both(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    prepared = plan(s, d)
    original.with_name(original.name + "_copied").mkdir()
    result = execution.execute_reorganisation(prepared)
    assert result.status == "failed" and original.exists()


def test_source_preserved_after_transfer_failure(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    prepared = plan(s, d)

    def fail(*args, **kwargs):
        raise OSError("injected reconciliation failure")

    monkeypatch.setattr(execution, "reconcile_contents", fail)
    result = execution.execute_reorganisation(prepared, action="move")
    assert result.status == "failed" and original.is_dir()
    assert (original / "fits_images/lights/Light.fit").is_file()
    assert not original.with_name(original.name + "_copied").exists()


@pytest.mark.parametrize("authorised", [False, True])
def test_capability_authorisation_before_changes(tmp_path, monkeypatch, authorised):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    prepared = plan(s, d)
    real = execution.probe_destination

    def reduced(*args, **kwargs):
        return replace(real(*args, **kwargs), hard_links=False)

    monkeypatch.setattr(execution, "probe_destination", reduced)
    result = execution.execute_reorganisation(prepared, allow_reduced_publication=authorised)
    assert result.status == ("complete" if authorised else "failed")
    if not authorised:
        assert original.exists() and not prepared.observations[0].destination.exists()


def test_renumber_failure_reports_retained_observation(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s, hour=20)
    existing = observation(d, hour=23, name="Later.fit")
    prepared = plan(s, d)
    real = execution._rename
    calls = []

    def fail(root, a, b):
        calls.append(a)
        if len(calls) == 2:
            raise OSError("renumber publication failed")
        real(root, a, b)

    monkeypatch.setattr(execution, "_rename", fail)
    result = execution.execute_reorganisation(prepared)
    assert result.status == "incomplete" and result.artifacts
    assert (result.artifacts[0] / "fits_images/lights/Later.fit").is_file()
    assert original.exists() and not existing.exists()


def test_directory_removal_rejects_unexpected_content(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    prepared = plan(s, d)
    real = execution.verify_identical
    calls = []

    def changed(*args, **kwargs):
        value = real(*args, **kwargs)
        calls.append(1)
        if len(calls) == 2:
            (original / "unexpected").write_text("preserve")
        return value

    monkeypatch.setattr(execution, "verify_identical", changed)
    result = execution.execute_reorganisation(prepared, action="move")
    assert result.status == "incomplete"
    assert (original / "unexpected").read_text() == "preserve"


def test_selection_does_not_execute_other_observations(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    first = observation(s)
    second = observation(s, number="02", name="Other.fit", hour=23)
    prepared = plan_archive_reorganisation(
        first, d, source_archive_root=s, hierarchy_template="{target}"
    )
    result = execution.execute_reorganisation(prepared)
    assert result.status == "complete" and second.is_dir()


def test_destination_failure_prevents_source_removal(tmp_path, monkeypatch):
    from seestar_toolkit.archive.reorganisation_execution_models import (
        FoundationResult,
        FoundationStatus,
    )

    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)

    def fail(*args, **kwargs):
        return FoundationResult(FoundationStatus.VERIFICATION_FAILURE)

    monkeypatch.setattr(execution, "verify_identical", fail)
    result = execution.execute_reorganisation(plan(s, d), action="move")
    assert result.status == "failed"
    assert (original / "fits_images/lights/Light.fit").is_file()


def test_source_unlink_failure_is_reported_without_marker(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    real = os.unlink

    def protected(path, *args, **kwargs):
        if str(path) == "Light.fit":
            raise PermissionError("source protected")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(execution.os, "unlink", protected)
    result = execution.execute_reorganisation(plan(s, d), action="move")
    assert result.status == "failed"
    assert (original / "fits_images/lights/Light.fit").is_file()
    assert not original.with_name(original.name + "_copied").exists()


def test_renumber_collision_preserves_unrelated_entry(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s, hour=20)
    observation(d, hour=23, name="Later.fit")
    prepared = plan(s, d)
    target = prepared.renumberings[0].destination
    real = execution._rename

    def collide(root, a, b):
        if a.name.startswith(".seestar-renumber-"):
            b.mkdir()
            (b / "unrelated").write_text("precious")
        real(root, a, b)

    monkeypatch.setattr(execution, "_rename", collide)
    result = execution.execute_reorganisation(prepared)
    assert result.status == "incomplete" and result.artifacts
    assert (target / "unrelated").read_text() == "precious"
    assert original.exists()
