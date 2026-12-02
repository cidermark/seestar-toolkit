"""End-to-end CLI evidence using synthetic archived observations."""

import pytest
from tests.unit.archive.test_index_rebuilding import observation
from tests.unit.archive.test_index_rebuilding_dry_run import snapshot

from seestar_toolkit import cli
from seestar_toolkit.archive import config as archive_config


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    monkeypatch.setattr(archive_config, "default_archive_config_path", lambda: tmp_path / "absent")


@pytest.mark.parametrize(
    "arguments", [["--help"], ["index", "--help"], ["index", "rebuild", "--help"]]
)
def test_help(arguments, capsys):
    with pytest.raises(SystemExit) as raised:
        cli.main(arguments)
    assert raised.value.code == 0
    output = capsys.readouterr().out
    assert "index" in output
    if "rebuild" in arguments:
        for option in ("ARCHIVE_ROOT", "--hierarchy", "--dry-run", "--config"):
            assert option in output


@pytest.mark.parametrize(
    "arguments",
    [["index"], ["index", "missing"], ["index", "rebuild"], ["index", "rebuild", "root", "--bad"]],
)
def test_usage_errors(arguments):
    with pytest.raises(SystemExit) as raised:
        cli.main(arguments)
    assert raised.value.code == 2


def test_options_and_real_reporting(tmp_path, capsys):
    observation(tmp_path)
    before = snapshot(tmp_path)
    base = ["index", "rebuild", str(tmp_path)]
    assert cli.main([*base, "--dry-run"]) == 0
    output = capsys.readouterr().out
    for line in (
        "Dry-run: proposed outcomes",
        f"Archive root: {tmp_path}",
        "Hierarchy (identified): {target}/{location}/{session_end_date}",
        "Observations discovered: 1",
        "Observations indexed (proposed): 1",
        "Observations not indexed (proposed): 0",
        "Indexes created (proposed): 1",
        "Indexes updated (proposed): 0",
        "Indexes unchanged (proposed): 0",
        "Obsolete indexes removed (proposed): 0",
        "Filesystem failures: 0",
    ):
        assert line in output
    assert "would create:" not in output
    assert snapshot(tmp_path) == before
    assert cli.main(["--verbose", *base, "--dry-run"]) == 0
    assert f"would create: {tmp_path}/M 42/INDEX.md" in capsys.readouterr().out
    assert cli.main(base) == 0
    assert "Indexes created: 1" in capsys.readouterr().out
    before = snapshot(tmp_path)
    assert cli.main(["--verbose", *base]) == 0
    output = capsys.readouterr().out
    assert "Indexes unchanged: 1" in output
    assert f"unchanged: {tmp_path}/M 42/INDEX.md" in output
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("dry_run", [False, True])
def test_mixed_observation_failure_totals_and_exit(tmp_path, capsys, dry_run):
    observation(tmp_path)
    damaged = observation(tmp_path, number="02")
    (damaged / "fits_images/lights/Light.fit").write_bytes(b"broken")
    args = ["index", "rebuild", str(tmp_path)] + (["--dry-run"] if dry_run else [])
    assert cli.main(args) == 1
    captured = capsys.readouterr()
    qualifier = " (proposed)" if dry_run else ""
    assert "Observations discovered: 2" in captured.out
    assert f"Observations indexed{qualifier}: 1" in captured.out
    assert f"Observations not indexed{qualifier}: 1" in captured.out
    assert f"Indexes created{qualifier}: 1" in captured.out
    assert "Filesystem failures: 0" in captured.out
    assert "observation_02" in captured.err
    assert "Cannot inspect Light.fit" in captured.err


@pytest.mark.parametrize("template", ["{date}", "{target}/{target}", "{telescope}"])
def test_invalid_hierarchy_preserves_archive(tmp_path, template, capsys):
    observation(tmp_path)
    before = snapshot(tmp_path)
    assert cli.main(["index", "rebuild", str(tmp_path), "--hierarchy", template]) == 1
    assert snapshot(tmp_path) == before
    assert "Error:" in capsys.readouterr().err


def test_explicit_override_and_current_config(tmp_path, capsys):
    observation(tmp_path, ("target",), OBJECT=None)
    settings = tmp_path / "settings.toml"
    settings.write_text('[archive]\nhierarchy = "{telescope}"\nobservation_date_policy = "start"\n')
    base = ["index", "rebuild", str(tmp_path), "--config", str(settings)]
    assert cli.main(base) == 1  # Configuration hierarchy must not resolve ambiguity.
    capsys.readouterr()
    assert cli.main([*base, "--hierarchy", "{target}"]) == 0
    assert "Hierarchy (explicitly validated): {target}" in capsys.readouterr().out
    assert "## unknown — 2026-01-03" in (tmp_path / "M 42/INDEX.md").read_text()


@pytest.mark.parametrize("dry_run", [False, True])
def test_filesystem_failure_exit_and_details(tmp_path, capsys, dry_run):
    observation(tmp_path)
    index = tmp_path / "M 42/INDEX.md"
    index.mkdir()
    args = ["index", "rebuild", str(tmp_path)] + (["--dry-run"] if dry_run else [])
    assert cli.main(args) == 1
    output = capsys.readouterr()
    assert "Filesystem failures: 1" in output.out
    assert str(index) in output.err
    assert "Index generation failed:" in output.err


def test_missing_root_and_configuration_failure(tmp_path, capsys):
    assert cli.main(["index", "rebuild", str(tmp_path / "missing")]) == 1
    assert "not an existing directory" in capsys.readouterr().err
    assert cli.main(["index", "rebuild", str(tmp_path), "--config", str(tmp_path / "missing")]) == 1
    assert "configuration file does not exist" in capsys.readouterr().err


def test_verbose_removal_and_update(tmp_path, capsys):
    observation(tmp_path)
    index = tmp_path / "M 42/INDEX.md"
    index.write_text("outdated")
    old = tmp_path / "INDEX.md"
    old.write_text("legacy")
    base = ["--verbose", "index", "rebuild", str(tmp_path)]
    for dry in (True, False):
        assert cli.main([*base, *(["--dry-run"] if dry else [])]) == 0
        output = capsys.readouterr().out
        assert f"{'would update' if dry else 'updated'}: {index}" in output
        assert f"{'would remove' if dry else 'removed'}: {old}" in output


def test_actual_removal_failure_continues_other_cleanup(tmp_path, monkeypatch, capsys):
    from pathlib import Path

    observation(tmp_path)
    blocked = tmp_path / "INDEX.md"
    independent = tmp_path / "Empty/INDEX.md"
    independent.parent.mkdir()
    for path in (blocked, independent):
        path.write_text("obsolete")
    original = Path.unlink

    def unlink(path, *args, **kwargs):
        if path == blocked:
            raise PermissionError("removal denied")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", unlink)
    assert cli.main(["index", "rebuild", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert "Obsolete indexes removed: 1" in captured.out
    assert "Filesystem failures: 1" in captured.out
    assert f"{blocked}: Index removal failed: removal denied" in captured.err
    assert blocked.read_text() == "obsolete"
    assert not independent.exists()
