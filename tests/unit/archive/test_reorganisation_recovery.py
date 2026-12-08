"""Step 4 persistent evidence on isolated archives."""

from pathlib import Path

import pytest

from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive import reorganisation_recovery as recovery
from seestar_toolkit.archive.reorganisation_reconciliation import Choice

from .test_reorganisation import observation
from .test_reorganisation_observations import plan


def test_completed_copy_recognised_across_invocations(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    record = tmp_path / "recovery.json"
    first = recovery.start_reorganisation(plan(s, d), record)
    assert first.items[0].outcome == "complete"
    again = recovery.resume_reorganisation(record)
    assert again.items[0].outcome == "previously_completed"
    assert len(list(d.glob("*/observation_*"))) == 1
    assert original.with_name(original.name + "_copied").exists()


@pytest.mark.parametrize("action", ["copy", "move"])
def test_failed_transfer_retry(tmp_path, monkeypatch, action):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    (original / "user").write_text("preserve")
    record = tmp_path / "recovery.json"

    def fail(*args, **kwargs):
        raise OSError("injected transfer failure")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(plan(s, d), record, action=action)
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert (d / "M 42/observation_01/user").read_text() == "preserve"


def test_partial_move_retry_uses_original_identity_evidence(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    (original / "user").write_text("preserve")
    record = tmp_path / "recovery.json"
    real = execution.os.unlink

    def fail(path, *args, **kwargs):
        if str(path) == "user":
            raise PermissionError("injected late source protection")
        return real(path, *args, **kwargs)

    with monkeypatch.context() as guard:
        guard.setattr(execution.os, "unlink", fail)
        first = recovery.start_reorganisation(plan(s, d), record, action="move")
    assert first.items[0].outcome == "incomplete"
    assert not (original / "fits_images/lights/Light.fit").exists()
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered" and not original.exists()


def test_move_completed_before_final_checkpoint_is_recognised(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    record = tmp_path / "recovery.json"
    write = recovery._write

    def fail_completed_checkpoint(path, data):
        if data["observations"][0]["status"] == "complete":
            raise OSError("completion checkpoint interrupted")
        write(path, data)

    with monkeypatch.context() as guard:
        guard.setattr(recovery, "_write", fail_completed_checkpoint)
        first = recovery.start_reorganisation(plan(s, d), record, action="move")
    assert first.items[0].outcome == "incomplete"
    assert not original.exists()
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert (d / "M 42/observation_01/fits_images/lights/Light.fit").exists()
    assert recovery.resume_reorganisation(record).items[0].outcome == "previously_completed"


def test_partial_move_reuses_verified_versioned_destination(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    (original / "user").write_text("source")
    (target / "user").write_text("destination")
    record = tmp_path / "recovery.json"
    unlink = execution.os.unlink

    def fail(path, *args, **kwargs):
        if str(path) == "user":
            raise PermissionError("interrupted removal")
        return unlink(path, *args, **kwargs)

    with monkeypatch.context() as guard:
        guard.setattr(execution.os, "unlink", fail)
        first = recovery.start_reorganisation(
            plan(s, d), record, action="move", decide=lambda c: Choice.KEEP_BOTH
        )
    assert first.items[0].outcome == "incomplete"
    inode = (target / "user_v01").stat().st_ino
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert not original.exists()
    assert (target / "user").read_text() == "destination"
    assert (target / "user_v01").stat().st_ino == inode
    assert (target / "user_v01").read_text() == "source"
    assert not (target / "user_v02").exists()


def test_changed_remaining_source_requires_intervention(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    record = tmp_path / "recovery.json"

    def fail(*args, **kwargs):
        raise OSError("injected failure")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(plan(s, d), record)
    (original / "new").write_text("valuable")
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "intervention_required"
    assert (original / "new").read_text() == "valuable"


def test_cancelled_work_requires_authorisation(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    (original / "user").write_text("source")
    (target / "user").write_text("dest")
    record = tmp_path / "recovery.json"
    first = recovery.start_reorganisation(plan(s, d), record, decide=lambda c: Choice.CANCEL)
    assert first.cancelled
    assert recovery.resume_reorganisation(record).cancelled
    result = recovery.resume_reorganisation(
        record, authorise_cancelled=True, decide=lambda c: Choice.IGNORE
    )
    assert result.items[0].outcome == "recovered"


def test_marked_source_missing_destination_is_not_proof(tmp_path):
    import shutil

    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    record = tmp_path / "recovery.json"
    recovery.start_reorganisation(plan(s, d), record)
    shutil.rmtree(d / "M 42/observation_01")
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert (d / "M 42/observation_01/fits_images/lights/Light.fit").exists()
    assert original.with_name(original.name + "_copied").exists()


def test_marked_source_incomplete_destination_reuses_verified_content(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    (original / "user").write_text("preserve")
    record = tmp_path / "recovery.json"
    recovery.start_reorganisation(plan(s, d), record)
    target = d / "M 42/observation_01"
    light = target / "fits_images/lights/Light.fit"
    inode = light.stat().st_ino
    (target / "user").unlink()
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "recovered"
    assert (target / "user").read_text() == "preserve"
    assert light.stat().st_ino == inode
    assert len(list(d.glob("*/observation_*"))) == 1


def test_unknown_publication_artifact_is_preserved(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s)
    record = tmp_path / "recovery.json"

    def fail(*args, **kwargs):
        raise OSError("injected failure")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(plan(s, d), record)
    artifact = d / "M 42/observation_01/.seestar-transfer-unknown"
    artifact.write_text("valuable")
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "intervention_required"
    assert artifact.read_text() == "valuable"


def test_renumber_artifact_completed_from_recorded_identity(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s, hour=20)
    observation(d, hour=23, name="Later.fit")
    record = tmp_path / "recovery.json"
    real = execution._rename

    def fail(root, a, b):
        if a.name.startswith(".seestar-renumber-"):
            raise OSError("publication failed")
        return real(root, a, b)

    with monkeypatch.context() as guard:
        guard.setattr(execution, "_rename", fail)
        recovery.start_reorganisation(plan(s, d), record)
    result = recovery.resume_reorganisation(record)
    assert any(i.outcome == "recovered" for i in result.items)
    assert (d / "M 42/observation_02/fits_images/lights/Later.fit").exists()


def test_independent_group_continues_after_failure(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s)
    from .test_reorganisation import VALUES

    with monkeypatch.context() as guard:
        guard.setitem(VALUES, "target", "M 31")
        observation(s, name="Other.fit", OBJECT="M 31")
    record = tmp_path / "recovery.json"
    real = execution.reconcile_contents

    def fail(roots, source, *args, **kwargs):
        if source.parent.name == "M 42":
            raise OSError("isolated failure")
        return real(roots, source, *args, **kwargs)

    monkeypatch.setattr(execution, "reconcile_contents", fail)
    result = recovery.start_reorganisation(plan(s, d), record)
    assert {"failed", "complete"} <= {i.outcome for i in result.items}


def test_replaced_destination_not_automatically_merged(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s)
    record = tmp_path / "recovery.json"

    def fail(*args, **kwargs):
        raise OSError("failure")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(plan(s, d), record)
    target = d / "M 42/observation_01/unrelated.fit"
    target.write_text("unrelated")
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "intervention_required"
    assert target.read_text() == "unrelated"


def test_replacement_backup_restored_from_record(tmp_path, monkeypatch):
    from seestar_toolkit.archive import reorganisation_reconciliation as reconciliation

    s, d = tmp_path / "src", tmp_path / "dest"
    original = observation(s)
    target = observation(d)
    (original / "processing").write_text("new")
    (target / "processing").write_text("old")
    record = tmp_path / "recovery.json"
    real = reconciliation.os.link

    def fail(source, dest, *args, **kwargs):
        if isinstance(source, Path) and source.name == "replacement":
            raise OSError("publication failed")
        return real(source, dest, *args, **kwargs)

    with monkeypatch.context() as guard:
        guard.setattr(reconciliation.os, "link", fail)
        recovery.start_reorganisation(plan(s, d), record, decide=lambda c: Choice.OVERWRITE)
    assert not (target / "processing").exists()
    result = recovery.resume_reorganisation(record)
    assert result.items[0].outcome == "intervention_required"
    assert (target / "processing").read_text() == "old"
    assert (original / "processing").read_text() == "new"


def test_record_is_usable_in_a_new_process(tmp_path):
    import subprocess
    import sys

    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s)
    record = tmp_path / "recovery.json"
    recovery.start_reorganisation(plan(s, d), record)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from pathlib import Path; import sys; "
                "from seestar_toolkit.archive.reorganisation_recovery "
                "import resume_reorganisation; "
                "print(resume_reorganisation(Path(sys.argv[1])).items[0].outcome)"
            ),
            str(record),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "previously_completed"


def test_independent_observation_same_group_continues(tmp_path, monkeypatch):
    s, d = tmp_path / "src", tmp_path / "dest"
    observation(s)
    other = observation(s, number="02", name="Other.fit", hour=23)
    real = execution.reconcile_contents

    def fail(roots, source, *args, **kwargs):
        if source.name == "observation_01":
            raise OSError("first failed")
        return real(roots, source, *args, **kwargs)

    monkeypatch.setattr(execution, "reconcile_contents", fail)
    result = recovery.start_reorganisation(plan(s, d), tmp_path / "recovery.json")
    assert [i.outcome for i in result.items] == ["failed", "complete"]
    assert other.with_name("observation_02_copied").exists()


def test_ambiguous_group_is_skipped_but_independent_group_recovers(tmp_path, monkeypatch):
    from .test_reorganisation import VALUES

    s, d = tmp_path / "src", tmp_path / "dest"
    first = observation(s)
    second = observation(s, number="02", name="Other.fit", hour=23)
    with monkeypatch.context() as guard:
        guard.setitem(VALUES, "target", "M 31")
        other = observation(s, name="Independent.fit", OBJECT="M 31")
    record = tmp_path / "recovery.json"

    def fail(*args, **kwargs):
        raise OSError("initial failure")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        recovery.start_reorganisation(plan(s, d), record)
    (first / "valuable").write_text("unverified")
    result = recovery.resume_reorganisation(record)
    outcomes = {item.source: item.outcome for item in result.items}
    assert outcomes[first] == "intervention_required"
    assert outcomes[second] == "skipped"
    assert outcomes[other] == "recovered"
    assert (first / "valuable").read_text() == "unverified"
    assert (second / "fits_images/lights/Other.fit").exists()
    assert not (d / "M 42/observation_02/fits_images/lights/Other.fit").exists()
    assert other.with_name(other.name + "_copied").exists()


def test_cancellation_preserves_completed_and_stops_later_observations(tmp_path):
    s, d = tmp_path / "src", tmp_path / "dest"
    first = observation(s)
    second = observation(s, number="02", name="Second.fit", hour=22)
    third = observation(s, number="03", name="Third.fit", hour=23)
    target = observation(d, name="Second.fit", hour=22)
    (second / "user").write_text("source")
    (target / "user").write_text("destination")
    record = tmp_path / "recovery.json"
    result = recovery.start_reorganisation(plan(s, d), record, decide=lambda c: Choice.CANCEL)
    assert result.cancelled
    assert [i.outcome for i in result.items] == ["complete", "cancelled", "skipped"]
    assert first.with_name(first.name + "_copied").exists()
    assert (second / "user").read_text() == "source"
    assert third.exists() and not (d / "M 42/observation_03").exists()
    assert recovery.resume_reorganisation(record).cancelled
    assert third.exists() and not (d / "M 42/observation_03").exists()
