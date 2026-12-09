"""ENH-008c Step 1 CLI wiring and persistent record management."""

import json
import stat

import pytest

from seestar_toolkit import cli
from seestar_toolkit.archive import reorganisation_cli as adapter
from seestar_toolkit.archive import reorganisation_observations as execution
from seestar_toolkit.archive.config import ArchiveConfig

from .test_reorganisation import TOKENS, VALUES, snapshot
from .test_reorganisation import observation as make_observation


def observation(root):
    return make_observation(root, TOKENS)


def original_path(root):
    return root.joinpath(*(VALUES[t] for t in TOKENS), "observation_01")


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(adapter, "recovery_directory", lambda: tmp_path / "config/recovery")
    monkeypatch.setattr(adapter, "load_archive_config", lambda path=None: ArchiveConfig())
    return tmp_path


def request(root, *options):
    return cli.build_parser().parse_args(
        [
            "reorganise",
            str(root / "source"),
            str(root / "destination"),
            "--hierarchy",
            "{target}",
            *options,
        ]
    )


@pytest.mark.parametrize("options", [[], ["--yes"], ["--yes", "--allow-reduced-publication"]])
def test_initial_confirmation_policy(isolated, options, capsys, monkeypatch):
    from seestar_toolkit.archive import reorganisation_interaction

    monkeypatch.setattr(reorganisation_interaction, "can_prompt", lambda args: False)
    original = observation(isolated / "source")
    before = snapshot(isolated)
    assert cli.main(
        [
            "reorganise",
            str(isolated / "source"),
            str(isolated / "destination"),
            "--hierarchy",
            "{target}",
            *options,
        ]
    ) == (0 if "--yes" in options else 1)
    if "--yes" in options:
        assert original.with_name(original.name + "_copied").exists()
        assert not list(adapter.recovery_directory().glob("*.json"))
    else:
        assert "confirmation" in capsys.readouterr().err
        assert snapshot(isolated) == before


@pytest.mark.parametrize("options", [[], ["--rebuild-index"], ["--allow-reduced-publication"]])
def test_dry_run_only_plans(isolated, options, monkeypatch):
    observation(isolated / "source")
    before = snapshot(isolated)
    monkeypatch.setattr(adapter, "start_reorganisation", lambda *a, **k: pytest.fail("execution"))
    result = adapter.prepare(request(isolated, "--dry-run", *options))
    assert result.plan.observations and not result.plan.failures
    assert (
        cli.main(
            [
                "--verbose",
                "reorganise",
                str(isolated / "source"),
                str(isolated / "destination"),
                "--hierarchy",
                "{target}",
                "--dry-run",
                *options,
            ]
        )
        == 0
    )
    assert snapshot(isolated) == before
    assert not adapter.recovery_directory().exists()


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["source"],
        ["--list-recovery", "source", "dest"],
        ["--list-recovery", "--resume", "a"],
        ["--resume", "a", "--hierarchy", "{target}"],
        ["--resume", "a", "--source-action", "move"],
        ["--resume", "a", "--dry-run"],
        ["--list-recovery", "--yes"],
        ["--list-recovery", "--config", "x"],
        ["source", "dest", "--source-action", "delete"],
        ["source", "dest", "--allow-unsafe-publication"],
    ],
)
def test_invalid_invocations(argv):
    with pytest.raises(SystemExit) as error:
        cli.main(["reorganise", *argv])
    assert error.value.code == 2


def test_creation_permissions_context_and_success_cleanup(isolated):
    observation(isolated / "source")
    prepared = adapter.prepare(request(isolated))
    result = adapter.execute(prepared, initial_confirmed=True)
    assert result.items[0].outcome == "complete"
    assert not result.record.exists()
    assert stat.S_IMODE(adapter.recovery_directory().stat().st_mode) == 0o700


def fail_transfer(*args, **kwargs):
    raise OSError("injected failure")


def incomplete(root, monkeypatch, *options):
    observation(root / "source")
    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail_transfer)
        result = adapter.execute(adapter.prepare(request(root, *options)), initial_confirmed=True)
    assert result.record.exists()
    return result.record


def test_retention_listing_and_resume_original_settings(isolated, monkeypatch, capsys):
    record = incomplete(isolated, monkeypatch, "--source-action", "move")
    assert stat.S_IMODE(record.stat().st_mode) == 0o600
    data = json.loads(record.read_text())
    assert data["cli"]["source_scope"] == str(isolated / "source")
    assert data["cli"]["destination_hierarchy"] == "{target}"
    assert data["cli"]["started_at"]
    assert cli.main(["reorganise", "--list-recovery"]) == 0
    output = capsys.readouterr().out
    for value in [
        record.stem,
        str(isolated / "source"),
        str(isolated / "destination"),
        "move",
        "0/1",
        "seestar-toolkit reorganise --resume",
    ]:
        assert value in output
    args = cli.build_parser().parse_args(["reorganise", "--resume", record.stem])
    prepared = adapter.prepare(args)
    assert prepared.recovery.action == "move"
    result = adapter.execute(prepared, initial_confirmed=True)
    assert result.items[0].outcome == "recovered"
    assert not record.exists()
    assert not original_path(isolated / "source").exists()


def test_matching_discovery_precedes_planning_of_changed_source(isolated, monkeypatch):
    record = incomplete(isolated, monkeypatch)
    original = original_path(isolated / "source")
    original.rename(original.with_name(original.name + "_copied"))
    monkeypatch.setattr(
        adapter, "plan_archive_reorganisation", lambda *a, **k: pytest.fail("must discover first")
    )
    prepared = adapter.prepare(request(isolated))
    assert prepared.matches[0].path == record
    with pytest.raises(ValueError, match="resume"):
        adapter.execute(prepared, initial_confirmed=True)


@pytest.mark.parametrize("mode", ["invalid", "missing", "permissions", "symlink", "ambiguous"])
def test_unsafe_records_fail_closed(isolated, monkeypatch, mode):
    record = incomplete(isolated, monkeypatch)
    if mode == "invalid":
        record.write_text('{"version": 1}')
    elif mode == "missing":
        record.unlink()
    elif mode == "permissions":
        record.chmod(0o644)
    elif mode == "symlink":
        target = record.with_suffix(".saved")
        record.rename(target)
        record.symlink_to(target)
    else:
        other = record.with_name("f" * 32 + ".json")
        other.write_bytes(record.read_bytes())
        other.chmod(0o600)
        with pytest.raises(ValueError, match="[Aa]mbiguous"):
            adapter.prepare(request(isolated))
        return
    args = cli.build_parser().parse_args(["reorganise", "--resume", record.stem])
    with pytest.raises((ValueError, OSError)):
        adapter.prepare(args)


def test_cancelled_resume_needs_separate_authorisation(isolated, monkeypatch):
    record = incomplete(isolated, monkeypatch)
    data = json.loads(record.read_text())
    data["cancelled"] = True
    record.write_text(json.dumps(data))
    args = cli.build_parser().parse_args(["reorganise", "--resume", record.stem, "--yes"])
    prepared = adapter.prepare(args)
    before = record.read_bytes()
    with pytest.raises(ValueError, match="[Cc]ancelled"):
        adapter.execute(prepared, initial_confirmed=True)
    assert record.read_bytes() == before
    result = adapter.execute(prepared, initial_confirmed=True, authorise_cancelled=True)
    assert result.items[0].outcome == "recovered"
    assert not record.exists()


@pytest.mark.parametrize("allow", [False, True])
def test_publication_authorisation_is_explicit(isolated, monkeypatch, allow):
    observation(isolated / "source")
    args = request(isolated, "--yes", *(["--allow-reduced-publication"] if allow else []))
    real = adapter.start_reorganisation
    seen = []

    def start(*a, **kw):
        seen.append(kw["allow_reduced_publication"])
        return real(*a, **kw)

    monkeypatch.setattr(adapter, "start_reorganisation", start)
    adapter.execute(adapter.prepare(args), initial_confirmed=True)
    assert seen == [allow]


def test_raw_executor_keeps_index_generation_in_cli(isolated):
    observation(isolated / "source")
    result = adapter.execute(
        adapter.prepare(request(isolated, "--rebuild-index")), initial_confirmed=True
    )
    assert result.items[0].outcome == "complete"
    assert not result.record.exists()
    assert not list((isolated / "destination").rglob("INDEX.md"))


@pytest.mark.parametrize("explicit", [False, True])
def test_configuration_loading_and_cli_precedence(tmp_path, monkeypatch, explicit):
    source = tmp_path / "source"
    observation(source)
    config = tmp_path / "config.toml"
    config.write_text('[archive]\nhierarchy = "{telescope}/{target}"\nsource_action = "move"\n')
    monkeypatch.setattr(adapter, "recovery_directory", lambda: tmp_path / "recovery")
    # Exercise the real existing loader, including its default path.
    from seestar_toolkit.archive import config as config_module

    monkeypatch.setattr(config_module, "default_archive_config_path", lambda: config)
    argv = ["reorganise", str(source), str(tmp_path / "destination")]
    if explicit:
        argv.extend(["--config", str(config)])
    args = cli.build_parser().parse_args(argv)
    prepared = adapter.prepare(args)
    assert prepared.action == "move"
    assert prepared.plan.destination_hierarchy == "{telescope}/{target}"
    args = cli.build_parser().parse_args(
        [*argv, "--hierarchy", "{target}", "--source-action", "copy"]
    )
    prepared = adapter.prepare(args)
    assert prepared.action == "copy" and prepared.plan.destination_hierarchy == "{target}"


def test_builtin_configuration_defaults(tmp_path, monkeypatch):
    from seestar_toolkit.archive import config as config_module

    monkeypatch.setattr(config_module, "default_archive_config_path", lambda: tmp_path / "absent")
    monkeypatch.setattr(adapter, "recovery_directory", lambda: tmp_path / "recovery")
    observation(tmp_path / "source")
    args = cli.build_parser().parse_args(
        ["reorganise", str(tmp_path / "source"), str(tmp_path / "destination")]
    )
    prepared = adapter.prepare(args)
    assert prepared.action == "copy"
    assert prepared.plan.destination_hierarchy == config_module.DEFAULT_HIERARCHY


@pytest.mark.parametrize("selection", ["archive", "subdirectory", "observation"])
def test_discovery_after_partial_move_uses_original_scope(isolated, monkeypatch, selection):
    original = observation(isolated / "source")
    (original / "user").write_text("valuable")
    selected = {
        "archive": isolated / "source",
        "subdirectory": isolated / "source/M 42",
        "observation": original,
    }[selection]
    args = request(isolated, "--source-action", "move")
    args.source = selected
    real = execution.os.unlink

    def fail(path, *a, **kw):
        if str(path) == "user":
            raise PermissionError("injected partial move")
        return real(path, *a, **kw)

    with monkeypatch.context() as guard:
        guard.setattr(execution.os, "unlink", fail)
        result = adapter.execute(adapter.prepare(args), initial_confirmed=True)
    assert result.items[0].outcome == "incomplete"
    assert not (original / "fits_images/lights/Light.fit").exists()
    prepared = adapter.prepare(args)
    assert prepared.plan is None and prepared.matches[0].path == result.record
    resume = cli.build_parser().parse_args(["reorganise", "--resume", result.record.stem])
    assert (
        adapter.execute(adapter.prepare(resume), initial_confirmed=True).items[0].outcome
        == "recovered"
    )
    assert not result.record.exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("source", "elsewhere"),
        ("destination", "elsewhere"),
        ("hierarchy", "{telescope}/{target}"),
        ("source_action", "move"),
    ],
)
def test_discovery_requires_all_four_settings(isolated, monkeypatch, field, value):
    incomplete(isolated, monkeypatch)
    args = request(isolated)
    if field in {"source", "destination"}:
        value = isolated / value
    setattr(args, field, value)
    assert not adapter.prepare(args).matches


def test_existing_record_found_after_preparation_is_not_replaced(isolated, monkeypatch):
    observation(isolated / "source")
    prepared = adapter.prepare(request(isolated))
    with monkeypatch.context() as guard:
        guard.setattr(execution, "reconcile_contents", fail_transfer)
        first = adapter.execute(prepared, initial_confirmed=True)
    before = first.record.read_bytes()
    with pytest.raises(ValueError, match="resume"):
        adapter.execute(prepared, initial_confirmed=True)
    assert first.record.read_bytes() == before
    assert len(list(adapter.recovery_directory().glob("*.json"))) == 1


@pytest.mark.parametrize("root", ["source", "destination"])
def test_recovery_storage_inside_archive_rejected_before_creation(isolated, monkeypatch, root):
    observation(isolated / "source")
    monkeypatch.setattr(adapter, "recovery_directory", lambda: isolated / root / "recovery")
    prepared = adapter.prepare(request(isolated))
    before = snapshot(isolated)
    with pytest.raises(ValueError, match="outside"):
        adapter.execute(prepared, initial_confirmed=True)
    assert snapshot(isolated) == before


@pytest.mark.parametrize("mode", ["directory-permissions", "unreadable", "malformed-json"])
def test_invalid_records_produce_cli_diagnostics(isolated, monkeypatch, capsys, mode):
    record = incomplete(isolated, monkeypatch)
    if mode == "directory-permissions":
        record.parent.chmod(0o755)
    elif mode == "malformed-json":
        record.write_text("{invalid")
    else:
        real = adapter.Path.read_text

        def unreadable(path, *a, **kw):
            if path == record:
                raise PermissionError("injected unreadable record")
            return real(path, *a, **kw)

        monkeypatch.setattr(adapter.Path, "read_text", unreadable)
    assert cli.main(["reorganise", "--list-recovery"]) == 1
    assert "Error:" in capsys.readouterr().err
    assert record.exists()


def test_default_recovery_directory_uses_existing_configuration_area(monkeypatch, tmp_path):
    monkeypatch.setattr(adapter, "default_archive_config_path", lambda: tmp_path / "config.toml")
    assert adapter.recovery_directory() == tmp_path / "recovery"
    assert not adapter.recovery_directory().exists()


def test_unattended_conflict_remains_unresolved_and_retains_record(isolated):
    original = observation(isolated / "source")
    # Destination has a recognised single-component hierarchy.
    destination = make_observation(isolated / "destination")
    (original / "user").write_text("source")
    (destination / "user").write_text("destination")
    prepared = adapter.prepare(request(isolated, "--yes"))
    result = adapter.execute(prepared, initial_confirmed=True)
    assert result.items[0].outcome not in {"complete", "recovered"}
    assert result.record.exists()
    assert (original / "user").read_text() == "source"
    assert (destination / "user").read_text() == "destination"


def test_explicit_unattended_resume_uses_existing_record(isolated, monkeypatch, capsys):
    record = incomplete(isolated, monkeypatch)
    assert cli.main(["reorganise", "--resume", record.stem, "--yes"]) == 0
    assert "recovered=1" in capsys.readouterr().out
    assert not record.exists()
    assert (isolated / "destination/M 42/observation_01/fits_images/lights/Light.fit").is_file()
