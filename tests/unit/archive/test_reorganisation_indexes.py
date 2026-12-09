"""ENH-008c Step 3: ENH-009 integration and copied observation compatibility."""

import builtins
import json
import shlex
from dataclasses import replace

import pytest

from seestar_toolkit import cli
from seestar_toolkit.archive import config as configuration
from seestar_toolkit.archive import reorganisation_cli as adapter
from seestar_toolkit.archive import reorganisation_interaction as interaction
from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive.index_rebuilding import IndexRebuildFailure, rebuild_archive_indexes
from seestar_toolkit.archive.recognition import (
    _is_observation_name,
    infer_archived_light_destination,
    resolve_archive_batch_input,
)
from seestar_toolkit.archive.reorganisation_recognition import is_observation_name

from .test_index_rebuilding import observation as index_observation
from .test_reorganisation import snapshot
from .test_reorganisation_cli import observation, request


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(adapter, "recovery_directory", lambda: tmp_path / "config/recovery")
    monkeypatch.setattr(
        configuration, "default_archive_config_path", lambda: tmp_path / "config.toml"
    )
    monkeypatch.setattr(interaction, "can_prompt", lambda args: not args.yes)
    return tmp_path


def answers(monkeypatch, values):
    iterator = iter(values)
    prompts = []

    def reply(prompt):
        prompts.append(prompt)
        print(prompt, end="")
        try:
            answer = next(iterator)
        except StopIteration:
            pytest.fail(f"Unexpected prompt: {prompt}")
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


@pytest.mark.parametrize("reply", ["y", "n"])
def test_successful_interactive_operation_offers_destination_rebuild(
    session, monkeypatch, capsys, reply
):
    source = observation(session / "source")
    prompts = answers(monkeypatch, ["y", reply])
    assert invoke(session) == 0
    assert prompts[-1] == "Would you like to rebuild the destination archive indexes? [y/N] "
    output = capsys.readouterr().out
    assert (session / "destination/M 42/INDEX.md").exists() == (reply == "y")
    assert source.with_name(source.name + "_copied").exists() and not records(session)
    assert "Source archive indexes may require rebuilding" in output
    assert not list((session / "source").rglob("INDEX.md"))
    if reply == "n":
        assert "Destination index command:" in output


@pytest.mark.parametrize("yes", [False, True])
@pytest.mark.parametrize("rebuild", [False, True])
def test_explicit_and_unattended_index_policy(session, monkeypatch, yes, rebuild):
    observation(session / "source")
    replies = [] if yes else (["y"] if rebuild else ["y", "n"])
    prompts = answers(monkeypatch, replies)
    assert (
        invoke(session, *(["--yes"] if yes else []), *(["--rebuild-index"] if rebuild else [])) == 0
    )
    assert (session / "destination/M 42/INDEX.md").exists() == rebuild
    assert len(prompts) == (0 if yes else (1 if rebuild else 2))
    assert not records(session)


def test_actual_destination_hierarchy_and_config_are_passed(session, monkeypatch, capsys):
    observation(session / "source")
    config = session / "personal config.toml"
    config.write_text('[archive]\nobservation_date_policy="start"\n')
    answers(monkeypatch, [])
    assert (
        cli.main(
            [
                "reorganise",
                str(session / "source"),
                str(session / "destination"),
                "--hierarchy",
                "{location}/{target}",
                "--config",
                str(config),
                "--yes",
                "--rebuild-index",
            ]
        )
        == 0
    )
    assert (session / "destination/Home/INDEX.md").is_file()
    assert not (session / "destination/Home/M 42/INDEX.md").exists()
    assert "2026-01-03" in (session / "destination/Home/INDEX.md").read_text()
    assert "Destination index rebuilding completed" in capsys.readouterr().out


@pytest.mark.parametrize("mode", ["raise", "incomplete", "interrupt"])
def test_index_failure_isolated_from_success_and_cleanup(session, monkeypatch, capsys, mode):
    from seestar_toolkit.archive import reorganisation_indexes as integration

    source = observation(session / "source")
    real = integration.rebuild_archive_indexes
    calls = []

    def fail(root, **kwargs):
        assert not records(session), "Recovery cleanup must precede index rebuilding"
        calls.append(root)
        if mode == "raise":
            raise OSError("injected index publication failure")
        if mode == "interrupt":
            raise KeyboardInterrupt()
        result = real(root, **kwargs)
        return replace(
            result,
            observations_indexed=0,
            observations_not_indexed=1,
            failures=(IndexRebuildFailure(root, "injected incomplete index"),),
        )

    monkeypatch.setattr(integration, "rebuild_archive_indexes", fail)
    answers(monkeypatch, [])
    assert invoke(session, "--yes", "--rebuild-index") == 0
    output = capsys.readouterr().out
    assert "reorganisation remains successful" in output
    assert "Destination index command:" in output
    assert source.with_name(source.name + "_copied").exists() and not records(session)
    assert calls == [session / "destination"]


def test_no_rebuild_after_failures_cancellation_or_dry_run(session, monkeypatch):
    from seestar_toolkit.archive import reorganisation_indexes as integration

    observation(session / "source")
    monkeypatch.setattr(
        integration,
        "rebuild_archive_indexes",
        lambda *a, **kw: pytest.fail("Unexpected index rebuild"),
    )
    answers(monkeypatch, [])
    before = snapshot(session)
    assert invoke(session, "--dry-run", "--rebuild-index") == 0
    assert snapshot(session) == before

    def fail(*a, **kw):
        raise OSError("injected reorganisation failure")

    monkeypatch.setattr(execution, "reconcile_contents", fail)
    assert invoke(session, "--yes", "--rebuild-index") == 1
    assert records(session) and not list((session / "destination").rglob("INDEX.md"))


def test_resume_reuses_configuration_selection_and_indexes(session, monkeypatch):
    observation(session / "source")
    config = session / "saved config.toml"
    config.write_text('[archive]\nobservation_date_policy="start"\n')

    def fail(*a, **kw):
        raise OSError("injected interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        adapter.execute(
            adapter.prepare(request(session, "--config", str(config))), initial_confirmed=True
        )
    (record,) = records(session)
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes", "--rebuild-index"]) == 0
    assert "2026-01-03" in (session / "destination/M 42/INDEX.md").read_text()
    assert not record.exists()


def test_manual_commands_round_trip_paths_spaces_and_quotes(session, monkeypatch, capsys):
    observation(session / "source")
    config = session / "config's file.toml"
    config.write_text("[archive]\n")
    destination = session / "archive's destination"
    answers(monkeypatch, [])
    assert (
        cli.main(
            [
                "reorganise",
                str(session / "source"),
                str(destination),
                "--hierarchy",
                "{location}/{target}",
                "--config",
                str(config),
                "--yes",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    commands = [
        line.split(": ", 1)[1]
        for line in output.splitlines()
        if line.startswith(("Destination index command:", "Source index command:"))
    ]
    assert len(commands) == 2
    source_args, destination_args = map(shlex.split, commands)
    assert destination_args == [
        "seestar-toolkit",
        "index",
        "rebuild",
        str(destination),
        "--hierarchy",
        "{location}/{target}",
        "--config",
        str(config),
    ]
    assert source_args[3] == str(session / "source")
    assert (
        source_args[source_args.index("--hierarchy") + 1]
        == "{target}/{location}/{session_end_date}/{telescope}"
    )
    assert cli.main(destination_args[1:]) == 0
    assert cli.main(source_args[1:]) == 0


@pytest.mark.parametrize("layout", ["current", "historical", "stack"])
def test_standalone_indexing_preserves_copied_and_unmarked_observations(tmp_path, layout):
    first = index_observation(tmp_path, number="01", layout=layout)
    copied = first.rename(first.with_name(first.name + "_copied"))
    unmarked = index_observation(tmp_path, number="02", layout=layout)
    before = snapshot(copied), snapshot(unmarked)
    result = rebuild_archive_indexes(tmp_path)
    assert not result.failures and result.observations_indexed == 2
    assert (snapshot(copied), snapshot(unmarked)) == before
    text = (tmp_path / "M 42/INDEX.md").read_text()
    assert "### Observation 01\\_copied" in text and "### Observation 02" in text


@pytest.mark.parametrize(
    "name,valid",
    [
        ("observation_01", True),
        ("observation_123_copied", True),
        ("observation_01_copied", True),
        ("observation_1_copied", False),
        ("observation_00_copied", False),
        ("observation_01_copied_copied", False),
        ("observation_01_ignored", False),
        ("observation_01_copied_ignored", False),
    ],
)
def test_observation_name_compatibility_preserves_numbering_rules(name, valid):
    assert _is_observation_name(name) is valid
    assert is_observation_name(name) is valid


def test_copied_batch_and_single_light_inference_preserve_boundaries(tmp_path):
    original = index_observation(tmp_path)
    copied = original.rename(original.with_name(original.name + "_copied"))
    for path in (copied, copied / "fits_images", copied / "fits_images/lights"):
        assert resolve_archive_batch_input(path).observation_directory == copied
    result = infer_archived_light_destination(copied / "fits_images/lights/Light.fit")
    assert result.output_path == copied / "tiff_images/lights/Light.tiff"
    assert not (copied / "tiff_images").exists()


@pytest.mark.parametrize("mode", ["cancelled", "incomplete"])
def test_no_indexes_for_cancelled_or_partial_execution(session, monkeypatch, capsys, mode):
    from seestar_toolkit.archive import reorganisation_indexes as integration

    from .test_reorganisation import observation as make_observation

    source = observation(session / "source")
    (source / "user").write_text("source")
    monkeypatch.setattr(
        integration, "rebuild_archive_indexes", lambda *a, **kw: pytest.fail("Unexpected rebuild")
    )
    if mode == "cancelled":
        destination = make_observation(session / "destination")
        (destination / "user").write_text("destination")
        answers(monkeypatch, ["y", "Cancel"])
        assert invoke(session, "--rebuild-index") == 1
    else:
        real = execution.os.unlink

        def fail(path, *args, **kwargs):
            if str(path) == "user":
                raise PermissionError("injected partial move")
            return real(path, *args, **kwargs)

        monkeypatch.setattr(execution.os, "unlink", fail)
        answers(monkeypatch, [])
        assert invoke(session, "--source-action", "move", "--yes", "--rebuild-index") == 1
    assert "not fully successful" in capsys.readouterr().out
    assert records(session) and not list((session / "destination").rglob("INDEX.md"))


def test_resume_can_offer_rebuild_interactively(session, monkeypatch):
    observation(session / "source")

    def fail(*args, **kwargs):
        raise OSError("initial interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        adapter.execute(adapter.prepare(request(session)), initial_confirmed=True)
    (record,) = records(session)
    prompts = answers(monkeypatch, ["y", "y"])
    assert cli.main(["reorganise", "--resume", record.stem]) == 0
    assert len(prompts) == 2
    assert (session / "destination/M 42/INDEX.md").exists() and not record.exists()


def test_missing_resume_config_is_an_isolated_index_failure(session, monkeypatch, capsys):
    observation(session / "source")
    config = session / "selected.toml"
    config.write_text("[archive]\n")

    def fail(*args, **kwargs):
        raise OSError("initial interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        adapter.execute(
            adapter.prepare(request(session, "--config", str(config))), initial_confirmed=True
        )
    (record,) = records(session)
    config.unlink()
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes", "--rebuild-index"]) == 0
    assert "reorganisation remains successful" in capsys.readouterr().out
    assert not record.exists()


def test_legacy_record_without_index_context_uses_default_config(session, monkeypatch):
    observation(session / "source")

    def fail(*args, **kwargs):
        raise OSError("initial interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        adapter.execute(adapter.prepare(request(session)), initial_confirmed=True)
    (record,) = records(session)
    data = json.loads(record.read_text())
    data["cli"].pop("config_path")
    data["cli"].pop("source_hierarchy")
    record.write_text(json.dumps(data))
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes", "--rebuild-index"]) == 0
    assert (session / "destination/M 42/INDEX.md").exists() and not record.exists()


def test_marked_source_is_not_proof_of_a_second_destination(session, monkeypatch):
    source = observation(session / "source")
    answers(monkeypatch, [])
    assert invoke(session, "--yes") == 0
    second = session / "second archive"
    assert (
        cli.main(
            [
                "reorganise",
                str(session / "source"),
                str(second),
                "--hierarchy",
                "{target}",
                "--yes",
                "--rebuild-index",
            ]
        )
        == 0
    )
    assert (second / "M 42/observation_01/fits_images/lights/Light.fit").is_file()
    assert source.with_name(source.name + "_copied").exists()
    assert not source.with_name(source.name + "_copied_copied").exists()


def test_source_index_is_not_automatically_rebuilt_after_move(session, monkeypatch, capsys):
    observation(session / "source")
    old_index = session / "source/M 42/INDEX.md"
    old_index.write_text("old source index")
    answers(monkeypatch, [])
    assert invoke(session, "--source-action", "move", "--yes", "--rebuild-index") == 0
    output = capsys.readouterr().out
    assert old_index.read_text() == "old source index"
    (command,) = [
        line.split(": ", 1)[1]
        for line in output.splitlines()
        if line.startswith("Source index command:")
    ]
    assert cli.main(shlex.split(command)[1:]) == 0
    assert not old_index.exists()


def test_copied_inference_preserves_symlink_escape_rejection(tmp_path):
    from seestar_toolkit.archive.exceptions import ArchivePathSafetyError

    original = index_observation(tmp_path / "archive")
    copied = original.rename(original.with_name(original.name + "_copied"))
    (copied / "tiff_images").symlink_to(tmp_path / "outside", target_is_directory=True)
    with pytest.raises(ArchivePathSafetyError, match="escapes"):
        resolve_archive_batch_input(copied)
    assert not (tmp_path / "outside").exists()


def test_copied_index_discovery_does_not_follow_symbolic_observation(tmp_path):
    root = tmp_path / "archive"
    ordinary = index_observation(root)
    outside = index_observation(tmp_path / "outside")
    before = snapshot(outside)
    ordinary.with_name("observation_02_copied").symlink_to(outside, target_is_directory=True)
    result = rebuild_archive_indexes(root)
    assert not result.failures and result.observations_indexed == 1
    assert snapshot(outside) == before
    assert not list((tmp_path / "outside").rglob("INDEX.md"))


def test_actual_index_publication_failure_reports_api_diagnostics(session, monkeypatch, capsys):
    from seestar_toolkit.archive import indexing

    source = observation(session / "source")

    def fail(*args, **kwargs):
        raise PermissionError("controlled INDEX.md write failure")

    monkeypatch.setattr(indexing, "_write_index", fail)
    answers(monkeypatch, [])
    assert invoke(session, "--yes", "--rebuild-index") == 0
    output = capsys.readouterr().out
    assert "Index diagnostic:" in output and "controlled INDEX.md write failure" in output
    assert "Destination index rebuilding incomplete" in output
    assert not records(session) and source.with_name(source.name + "_copied").exists()
    assert not list((session / "destination").rglob("INDEX.md"))


@pytest.mark.parametrize("interruption", [EOFError, KeyboardInterrupt])
def test_index_prompt_interruption_does_not_change_success(
    session, monkeypatch, capsys, interruption
):
    observation(session / "source")

    def reply(prompt):
        if prompt == "Would you like to rebuild the destination archive indexes? [y/N] ":
            raise interruption()
        return "y"

    monkeypatch.setattr(builtins, "input", reply)
    assert invoke(session) == 0
    assert "Destination index command:" in capsys.readouterr().out
    assert not records(session) and not list((session / "destination").rglob("INDEX.md"))


def test_resume_config_path_with_parent_component_remains_valid(session, monkeypatch):
    observation(session / "source")
    (session / "child").mkdir()
    config = session / "child/../preferences.toml"
    config.write_text("[archive]\n")

    def fail(*args, **kwargs):
        raise OSError("initial interruption")

    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail)
        adapter.execute(
            adapter.prepare(request(session, "--config", str(config))), initial_confirmed=True
        )
    (record,) = records(session)
    assert adapter.read_operation(record).data["cli"]["config_path"] == str(config.resolve())
    answers(monkeypatch, [])
    assert cli.main(["reorganise", "--resume", record.stem, "--yes", "--rebuild-index"]) == 0
    assert not record.exists()


def test_recovery_listing_still_rejects_rebuild_option():
    with pytest.raises(SystemExit) as error:
        cli.main(["reorganise", "--list-recovery", "--rebuild-index"])
    assert error.value.code == 2
