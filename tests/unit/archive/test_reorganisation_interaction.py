"""ENH-008c Step 2: actual CLI execution, controlled input and capability probes."""

import builtins
import json
import sys
from dataclasses import replace

import pytest

from seestar_toolkit import cli
from seestar_toolkit.archive import reorganisation_cli as adapter
from seestar_toolkit.archive import reorganisation_interaction as interaction
from seestar_toolkit.archive import reorganisation_observations as execution

from .test_reorganisation import observation as make_observation
from .test_reorganisation import snapshot
from .test_reorganisation_cli import observation, request


@pytest.fixture
def session(tmp_path, monkeypatch):
    from seestar_toolkit.archive import config as config_module

    monkeypatch.setattr(
        config_module, "default_archive_config_path", lambda: tmp_path / "config/config.toml"
    )
    monkeypatch.setattr(adapter, "recovery_directory", lambda: tmp_path / "config/recovery")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(interaction, "can_prompt", lambda args: not args.yes)
    return tmp_path


def answers(monkeypatch, values):
    iterator = iter(values)
    prompts = []

    def reply(prompt):
        # These Step 2 cases decline the optional post-success Step 3 action.
        # Dedicated index integration cases exercise acceptance and exact prompts.
        if prompt == "Would you like to rebuild the destination archive indexes? [y/N] ":
            print(prompt + "n")
            return "n"
        prompts.append(prompt)
        print(prompt, end="")
        try:
            answer = next(iterator)
        except StopIteration:
            pytest.fail(f"Unexpected prompt: {prompt}")
        if isinstance(answer, BaseException):
            raise answer
        print(answer)
        return answer

    monkeypatch.setattr(builtins, "input", reply)
    return prompts


def invoke(root, *options):
    return cli.main(
        [
            "reorganise",
            str(root / "source"),
            str(root / "destination"),
            "--hierarchy",
            "{target}",
            *options,
        ]
    )


def records(root):
    return list((root / "config/recovery").glob("*.json"))


def conflicting(root, files=("user",)):
    source = observation(root / "source")
    destination = make_observation(root / "destination")
    for name in files:
        (source / name).write_text("source")
        (destination / name).write_text("destination")
    return source, destination


@pytest.mark.parametrize("action", ["copy", "move"])
def test_interactive_successful_execution(session, monkeypatch, capsys, action):
    source = observation(session / "source")
    answers(monkeypatch, ["yes"])
    assert invoke(session, "--source-action", action) == 0
    output = capsys.readouterr().out
    assert "Preview" in output and f"Action: {action}" in output
    assert "Overall observations: complete=1" in output
    assert "Directory" in output and "transferred=1" in output
    assert not source.exists() and not records(session)
    if action == "copy":
        assert source.with_name(source.name + "_copied").exists()
        assert "Source marker:" in output
    else:
        assert "Source entries removed:" in output


@pytest.mark.parametrize("reply", ["no", "", EOFError(), KeyboardInterrupt()])
def test_initial_refusal_is_non_destructive(session, monkeypatch, capsys, reply):
    observation(session / "source")
    before = snapshot(session)
    answers(monkeypatch, [reply])
    assert invoke(session) == 1
    assert snapshot(session) == before
    assert not adapter.recovery_directory().exists()


def test_dry_run_preview_is_accurate_and_never_prompts(session, monkeypatch, capsys):
    source, dest = conflicting(session)
    (source / "same").write_text("same")
    (dest / "same").write_text("same")
    (source / "relative").symlink_to("../outside")
    answers(monkeypatch, [])
    before = snapshot(session)
    assert invoke(session, "--dry-run") == 0
    output = capsys.readouterr().out
    assert "observations=1" in output and "conflicts=1" in output
    assert "identical_files=2" in output and "Relative symbolic link" in output
    assert "Proposed placement:" in output and "Directory" in output
    assert "same" not in output and "Light.fit" not in output
    assert snapshot(session) == before and not adapter.recovery_directory().exists()


@pytest.mark.parametrize(
    "choice", ["Keep both", "Overwrite", "Ignore", "Keep both all", "Overwrite all", "Ignore all"]
)
@pytest.mark.parametrize("action", ["copy", "move"])
def test_conflict_choices_and_move_consequences(session, monkeypatch, capsys, choice, action):
    source, dest = conflicting(session, ("user", "user2"))
    replies = ["y", choice] + ([] if choice.endswith("all") else [choice])
    prompts = answers(monkeypatch, replies)
    assert invoke(session, "--source-action", action) == 0
    output = capsys.readouterr().out
    assert "Conflict:" in output
    if action == "move":
        assert "Ignore and Ignore all delete" in output
        assert not source.exists()
    else:
        assert source.with_name(source.name + "_copied").exists()
    assert len(prompts) == (2 if choice.endswith("all") else 3)
    for name in ("user", "user2"):
        assert (dest / name).read_text() == (
            "source" if choice.startswith("Overwrite") else "destination"
        )
        if choice.startswith("Keep both"):
            assert (dest / (name + "_v01")).read_text() == "source"
    assert not records(session)


def test_bulk_choice_resets_for_next_observation(session, monkeypatch):
    source, dest = conflicting(session)
    another = make_observation(session / "source", number="02", name="Other.fit", hour=23)
    # Use the same source hierarchy as the first observation.
    relocated = source.parent / another.name
    another.rename(relocated)
    target = make_observation(session / "destination", number="02", name="Other.fit", hour=23)
    (relocated / "user").write_text("new source")
    (target / "user").write_text("new destination")
    prompts = answers(monkeypatch, ["y", "Ignore all", "Keep both all"])
    assert invoke(session) == 0
    assert len(prompts) == 3
    assert (dest / "user").read_text() == "destination"
    assert (target / "user_v01").read_text() == "new source"


@pytest.mark.parametrize("response", ["Cancel", EOFError(), KeyboardInterrupt()])
def test_conflict_cancellation_retains_record(session, monkeypatch, response):
    source, dest = conflicting(session)
    answers(monkeypatch, ["y", response])
    assert invoke(session) == 1
    assert source.exists() and (dest / "user").read_text() == "destination"
    assert len(records(session)) == 1
    assert json.loads(records(session)[0].read_text())["cancelled"] is True


def test_yes_is_unattended_and_conflicts_preserve_content(session, monkeypatch, capsys):
    source, dest = conflicting(session)
    answers(monkeypatch, [])
    assert invoke(session, "--yes") == 1
    assert (source / "user").read_text() == "source"
    assert (dest / "user").read_text() == "destination" and records(session)
    assert "conflicting=1" in capsys.readouterr().out


def failed_operation(root, monkeypatch):
    observation(root / "source")

    def fail(*args, **kwargs):
        raise OSError("injected interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        result = adapter.execute(adapter.prepare(request(root)), initial_confirmed=True)
    return result.record


def test_matching_recovery_is_offered_and_resumed(session, monkeypatch, capsys):
    record = failed_operation(session, monkeypatch)
    answers(monkeypatch, ["y"])
    assert invoke(session) == 0
    output = capsys.readouterr().out
    assert record.stem in output and "observations complete: 0/1" in output
    assert "recovered=1" in output and not record.exists()


def test_matching_recovery_is_never_silently_replaced(session, monkeypatch):
    record = failed_operation(session, monkeypatch)
    before = record.read_bytes()
    answers(monkeypatch, [])
    assert invoke(session, "--yes") == 1
    assert record.read_bytes() == before and records(session) == [record]


@pytest.mark.parametrize("reply", ["n", "y"])
def test_cancelled_resume_needs_separate_authorisation(session, monkeypatch, reply):
    record = failed_operation(session, monkeypatch)
    data = json.loads(record.read_text())
    data["cancelled"] = True
    record.write_text(json.dumps(data))
    answers(monkeypatch, ["y", reply])
    result = cli.main(["reorganise", "--resume", record.stem])
    assert result == (0 if reply == "y" else 1)
    assert record.exists() == (reply != "y")


def reduced(monkeypatch, destination):
    real = execution.probe_destination

    def probe(roots, directory):
        return replace(real(roots, directory), hard_links=False)

    monkeypatch.setattr(execution, "probe_destination", probe)


@pytest.mark.parametrize("reply", ["n", "y"])
def test_publication_gate_uses_same_record_after_authorisation(session, monkeypatch, capsys, reply):
    source = observation(session / "source")
    reduced(monkeypatch, session / "destination")
    prompts = answers(monkeypatch, ["y", reply])
    assert invoke(session) == (0 if reply == "y" else 1)
    output = capsys.readouterr().out
    assert "incomplete bytes may be visible" in output
    assert "SHA-256" in output and "Publication location:" in output
    assert len(prompts) == 2
    if reply == "n":
        assert source.exists() and not list((session / "destination").rglob("observation_*"))
        assert len(records(session)) == 1
    else:
        assert source.with_name(source.name + "_copied").exists() and not records(session)
        assert "recovered=1" in output


@pytest.mark.parametrize("allow", [False, True])
def test_unattended_publication_is_separately_authorised(session, monkeypatch, capsys, allow):
    source = observation(session / "source")
    reduced(monkeypatch, session / "destination")
    answers(monkeypatch, [])
    assert invoke(session, "--yes", *(["--allow-reduced-publication"] if allow else [])) == (
        0 if allow else 1
    )
    output = capsys.readouterr().out
    assert "incomplete bytes may be visible" in output
    assert source.exists() == (not allow)
    assert bool(records(session)) == (not allow)


@pytest.mark.parametrize("verbose", [False, True])
def test_identical_names_only_verbose_and_metadata_differences_separate(
    session, monkeypatch, capsys, verbose
):
    source = observation(session / "source")
    dest = make_observation(session / "destination")
    (source / "same").write_text("same")
    (dest / "same").write_text("same")
    (source / "same").chmod(0o640)
    (dest / "same").chmod(0o600)
    answers(monkeypatch, ["y"])
    argv = [
        "reorganise",
        str(session / "source"),
        str(session / "destination"),
        "--hierarchy",
        "{target}",
    ]
    assert cli.main((["--verbose"] if verbose else []) + argv) == 0
    output = capsys.readouterr().out
    assert "Metadata differences" in output and "conflicting=0" in output
    assert ("Light.fit" in output) == verbose
    assert ("/same" in output) == verbose


def test_cancelled_operation_cannot_be_resumed_by_yes(session, monkeypatch, capsys):
    record = failed_operation(session, monkeypatch)
    data = json.loads(record.read_text())
    data["cancelled"] = True
    record.write_text(json.dumps(data))
    before = record.read_bytes()
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes"]) == 1
    assert record.read_bytes() == before
    assert "Cancelled operation requires explicit authorisation" in capsys.readouterr().err


def test_matching_recovery_refusal_keeps_record_and_archives(session, monkeypatch):
    record = failed_operation(session, monkeypatch)
    before = record.read_bytes(), snapshot(session / "source"), snapshot(session / "destination")
    answers(monkeypatch, ["n"])
    assert invoke(session) == 1
    assert (
        record.read_bytes(),
        snapshot(session / "source"),
        snapshot(session / "destination"),
    ) == before


@pytest.mark.parametrize("reply", ["n", "y"])
def test_explicit_resume_publication_gate_and_same_record(session, monkeypatch, capsys, reply):
    record = failed_operation(session, monkeypatch)
    reduced(monkeypatch, session / "destination")
    before = snapshot(session / "source")
    answers(monkeypatch, ["y", reply])
    assert cli.main(["reorganise", "--resume", record.stem]) == (0 if reply == "y" else 1)
    output = capsys.readouterr().out
    assert "Publication location:" in output and "incomplete bytes may be visible" in output
    if reply == "n":
        assert record.exists() and records(session) == [record]
        assert snapshot(session / "source") == before
    else:
        assert not record.exists() and not records(session)


def test_initial_and_conflict_input_reprompt_without_default_policy(session, monkeypatch):
    _, dest = conflicting(session)
    prompts = answers(monkeypatch, ["invalid", "y", "invalid", "Keep both"])
    assert invoke(session) == 0
    assert len(prompts) == 4
    assert (dest / "user_v01").read_text() == "source"


def other_target(root, monkeypatch, name="M 43"):
    from .test_reorganisation import TOKENS, VALUES

    with monkeypatch.context() as guard:
        guard.setitem(VALUES, "target", name)
        return make_observation(root, TOKENS, OBJECT=name, name="Other.fit")


def test_unattended_conflict_failure_continues_independent_work(session, monkeypatch, capsys):
    source, dest = conflicting(session)
    other = other_target(session / "source", monkeypatch)
    answers(monkeypatch, [])
    assert invoke(session, "--yes") == 1
    output = capsys.readouterr().out
    assert "complete=1" in output and "failed=1" in output
    assert other.with_name(other.name + "_copied").exists()
    assert source.exists() and records(session)
    assert (dest / "user").read_text() == "destination"


def test_cancellation_reports_completed_work_and_stops_next_observation(
    session, monkeypatch, capsys
):
    from .test_reorganisation import TOKENS

    first = make_observation(session / "source", TOKENS, hour=20)
    second = make_observation(session / "source", TOKENS, number="02", name="Second.fit", hour=22)
    third = make_observation(session / "source", TOKENS, number="03", name="Third.fit", hour=23)
    target = make_observation(session / "destination", name="Second.fit", hour=22)
    (second / "user").write_text("source")
    (target / "user").write_text("destination")
    answers(monkeypatch, ["y", "Cancel"])
    assert invoke(session) == 1
    output = capsys.readouterr().out
    assert "complete=1" in output and "cancelled=1" in output and "skipped=1" in output
    assert "Renumbered:" in output
    assert first.with_name(first.name + "_copied").exists()
    assert second.exists() and third.exists()
    assert not (session / "destination/M 42/observation_03").exists()
    assert json.loads(records(session)[0].read_text())["cancelled"] is True


def test_partial_move_reporting_matches_actual_removals(session, monkeypatch, capsys):
    source = observation(session / "source")
    (source / "user").write_text("valuable")
    real = execution.os.unlink

    def fail(path, *a, **kw):
        if str(path) == "user":
            raise PermissionError("injected partial removal")
        return real(path, *a, **kw)

    monkeypatch.setattr(execution.os, "unlink", fail)
    answers(monkeypatch, ["y"])
    assert invoke(session, "--source-action", "move") == 1
    output = capsys.readouterr().out
    assert "incomplete=1" in output and "Source entries removed:" in output
    assert (source / "user").exists() and not (source / "fits_images/lights/Light.fit").exists()
    assert records(session) and "Recovery record retained:" in output


def test_metadata_warning_is_visible_on_successful_move(session, monkeypatch, capsys):
    from seestar_toolkit.archive import reorganisation_preservation as preservation

    source = observation(session / "source")

    def fail(*a, **kw):
        raise PermissionError("injected optional permission preservation failure")

    monkeypatch.setattr(preservation.os, "fchmod", fail)
    answers(monkeypatch, ["y"])
    assert invoke(session, "--source-action", "move") == 0
    assert "permissions: failed" in capsys.readouterr().out
    assert not source.exists() and not records(session)


def test_symbolic_link_counts_and_exact_target_preservation(session, monkeypatch, capsys):
    import os

    source = observation(session / "source")
    (source / "link").symlink_to("../outside")
    answers(monkeypatch, ["y"])
    assert invoke(session) == 0
    output = capsys.readouterr().out
    assert "Symbolic-link result entries: 1" in output
    assert "Relative symbolic link" in output
    assert os.readlink(session / "destination/M 42/observation_01/link") == "../outside"


def test_historical_results_are_reported_separately_from_new_transfers(
    session, monkeypatch, capsys
):
    from datetime import UTC, datetime

    observation(session / "source")
    directory = adapter.recovery_directory()
    directory.mkdir(mode=0o700, parents=True)
    record = directory / ("a" * 32 + ".json")
    plan = adapter.prepare(request(session)).plan
    adapter.start_reorganisation(
        plan,
        record,
        cli_context={
            "source_scope": str(plan.selection),
            "destination_hierarchy": plan.destination_hierarchy,
            "started_at": datetime.now(UTC).isoformat(),
        },
    )
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes"]) == 0
    output = capsys.readouterr().out
    assert "previously_completed=1" in output
    assert "Overall executed content: transferred=0" in output
    assert "Previously recorded content (not new transfers): transferred=1" in output
    assert not record.exists()


def test_keyboard_interrupt_during_execution_marks_record_cancelled(session, monkeypatch, capsys):
    source = observation(session / "source")

    def interrupt(*a, **kw):
        raise KeyboardInterrupt()

    monkeypatch.setattr(execution, "reconcile_contents", interrupt)
    answers(monkeypatch, ["y"])
    assert invoke(session) == 1
    assert json.loads(records(session)[0].read_text())["cancelled"] is True
    assert source.exists()
    output = capsys.readouterr()
    assert "Cancelled" in output.out + output.err


def test_explicit_index_execution_is_available_after_success(session, monkeypatch, capsys):
    source = observation(session / "source")
    answers(monkeypatch, [])
    assert invoke(session, "--rebuild-index", "--yes") == 0
    assert "Destination index rebuilding completed" in capsys.readouterr().out
    assert source.with_name(source.name + "_copied").exists()
    assert (session / "destination/M 42/INDEX.md").exists()


@pytest.mark.parametrize(
    "stdin,stdout,yes,expected",
    [
        (True, True, False, True),
        (False, True, False, False),
        (True, False, False, False),
        (True, True, True, False),
    ],
)
def test_terminal_detection_prevents_unattended_prompts(monkeypatch, stdin, stdout, yes, expected):
    from types import SimpleNamespace

    monkeypatch.setattr(
        interaction,
        "sys",
        SimpleNamespace(
            stdin=SimpleNamespace(isatty=lambda: stdin),
            stdout=SimpleNamespace(isatty=lambda: stdout),
        ),
    )
    assert interaction.can_prompt(SimpleNamespace(yes=yes)) is expected


def test_no_terminal_initial_confirmation_is_safe(session, monkeypatch, capsys):
    source = observation(session / "source")
    monkeypatch.setattr(interaction, "can_prompt", lambda args: False)
    answers(monkeypatch, [])
    before = snapshot(source)
    assert invoke(session) == 1
    assert "use --yes" in capsys.readouterr().err
    assert snapshot(source) == before and not adapter.recovery_directory().exists()


@pytest.mark.parametrize("reply", ["n", "y"])
def test_operation_wide_publication_interaction_precedes_all_group_changes(
    session, monkeypatch, capsys, reply
):
    first = observation(session / "source")
    second = other_target(session / "source", monkeypatch)
    for name in ("M 42", "M 43"):
        (session / "destination" / name).mkdir(parents=True)
    real = execution.probe_destination

    def probe(roots, directory):
        cap = real(roots, directory)
        return (
            replace(cap, hard_links=False)
            if directory.is_relative_to(session / "destination/M 43")
            else cap
        )

    monkeypatch.setattr(execution, "probe_destination", probe)
    before = snapshot(session / "source")
    starts, resumes = [], []
    real_start, real_resume = adapter.start_reorganisation, adapter.resume_reorganisation

    def start(*args, **kwargs):
        starts.append(args[1])
        return real_start(*args, **kwargs)

    def resume(*args, **kwargs):
        resumes.append(args[0])
        return real_resume(*args, **kwargs)

    monkeypatch.setattr(adapter, "start_reorganisation", start)
    monkeypatch.setattr(adapter, "resume_reorganisation", resume)
    answers(monkeypatch, ["y", reply])
    assert invoke(session) == (0 if reply == "y" else 1)
    assert len(starts) == 1
    output = capsys.readouterr().out
    assert "Publication location:" in output and "M 43" in output
    if reply == "n":
        assert snapshot(session / "source") == before
        assert not list((session / "destination").rglob("observation_*"))
        assert records(session) == starts and not resumes
    else:
        assert resumes == starts and not records(session)
        assert first.with_name(first.name + "_copied").exists()
        assert second.with_name(second.name + "_copied").exists()
        assert "recovered=2" in output


def test_result_reports_retained_replacement_artifacts_without_success(
    session, monkeypatch, capsys
):
    from pathlib import Path

    from seestar_toolkit.archive import reorganisation_reconciliation as reconciliation

    source, destination = conflicting(session)
    real = reconciliation.os.link

    def fail(src, dest, *args, **kwargs):
        if isinstance(src, Path) and src.name == "replacement":
            raise OSError("injected publication interruption")
        return real(src, dest, *args, **kwargs)

    monkeypatch.setattr(reconciliation.os, "link", fail)
    answers(monkeypatch, ["y", "Overwrite"])
    assert invoke(session) == 1
    output = capsys.readouterr().out
    assert "artifacts:" in output and "overwritten=0" in output
    assert "Recovery record retained:" in output
    assert list(destination.glob(".seestar-reconcile-*"))
    assert (source / "user").read_text() == "source" and records(session)


def test_internal_execution_still_requires_confirmation(session):
    observation(session / "source")
    with pytest.raises(ValueError, match="initial confirmation"):
        adapter.execute(adapter.prepare(request(session, "--yes")))
    assert not adapter.recovery_directory().exists()


@pytest.mark.parametrize(
    "report",
    [
        0,
        [{}],
        [{"source": None, "destination": "/tmp/dest", "outcome": "unknown"}],
        [{"source": None, "destination": "/tmp/dest", "outcome": "failed", "warnings": "invalid"}],
    ],
)
def test_invalid_optional_report_is_diagnosed_safely(session, monkeypatch, capsys, report):
    record = failed_operation(session, monkeypatch)
    data = json.loads(record.read_text())
    data["observations"][0]["report"] = report
    record.write_text(json.dumps(data))
    before = record.read_bytes()
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes"]) == 1
    assert "Invalid recovery record" in capsys.readouterr().err
    assert record.read_bytes() == before


def test_new_observation_directory_metadata_warning_reaches_cli(session, monkeypatch, capsys):
    import os

    from seestar_toolkit.archive import reorganisation_preservation as preservation

    observation(session / "source")
    root = session / "destination/M 42/observation_01"
    real = preservation.os.fchmod

    def fail_root(descriptor, mode):
        if root.exists() and os.fstat(descriptor).st_ino == root.stat().st_ino:
            raise PermissionError("observation root permissions unavailable")
        return real(descriptor, mode)

    monkeypatch.setattr(preservation.os, "fchmod", fail_root)
    answers(monkeypatch, ["y"])
    assert invoke(session) == 0
    assert "observation root permissions unavailable" in capsys.readouterr().out
    assert not records(session)
