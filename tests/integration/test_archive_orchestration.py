"""Integration tests for library-level Seestar archive orchestration."""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest
import tifffile
from astropy.io import fits

from seestar_toolkit import cli
from seestar_toolkit.archive import (
    ArchiveConfig,
    ArchiveFileOutcome,
    ArchiveIndexOutcome,
    ArchivePlanningProblem,
    ArchiveTiffOutcome,
    CollisionPolicy,
    LightTiffCollisionDecision,
    LightTiffOutcome,
    ObservationReconstructionResult,
    ObservationStatus,
    SavedLocation,
    SeestarArchiveStatus,
    SourceAction,
    archive_seestar_session,
    discover_seestar_inputs,
    execute_archive_plan,
    indexing,
    light_tiff,
    orchestration,
    plan_seestar_archive,
    reconstruct_seestar_observations,
)
from seestar_toolkit.conversion import convert_fits_to_tiff

CAPTURED_AT = datetime(2026, 9, 3, 1, 0)
REAL_DATA = Path(__file__).parents[1] / "data/seestar"


def _header(*, captured_at: datetime, total_exposure: float | None = None) -> fits.Header:
    header = fits.Header()
    header["IMAGETYP"] = "Light"
    header["OBJECT"] = "Target"
    header["EXPTIME"] = 10.0
    header["FILTER"] = "LP"
    header["DATE-OBS"] = captured_at.isoformat()
    header["EQMODE"] = 0
    header["TELESCOP"] = "S50_12345678"
    header["SITELAT"] = 51.4
    header["SITELONG"] = -0.7
    if total_exposure is not None:
        header["TOTALEXP"] = total_exposure
    return header


def _write_raw(path: Path, captured_at: datetime = CAPTURED_AT) -> None:
    header = _header(captured_at=captured_at)
    header["BAYERPAT"] = "GRBG"
    mosaic = np.arange(80, dtype=np.uint16).reshape(8, 10) * 100
    fits.writeto(path, mosaic, header=header)


def _write_stack(path: Path, captured_at: datetime = CAPTURED_AT + timedelta(seconds=12)) -> None:
    header = _header(captured_at=captured_at, total_exposure=10.0)
    rgb_planes = np.stack(
        (
            np.full((8, 10), 1000, dtype=np.uint16),
            np.full((8, 10), 2000, dtype=np.uint16),
            np.full((8, 10), 3000, dtype=np.uint16),
        )
    )
    fits.writeto(path, rgb_planes, header=header)


def _source_tree(tmp_path: Path, *, light_count: int = 1, include_stack: bool = True):
    root = tmp_path / "My Works"
    product = root / "Target"
    lights = root / "Target_sub"
    product.mkdir(parents=True)
    lights.mkdir()
    light_paths = []
    for index in range(light_count):
        captured_at = CAPTURED_AT + timedelta(seconds=index * 11)
        path = lights / f"Light_{index + 1}_Target_20260903-0100{index:02d}.fit"
        _write_raw(path, captured_at)
        light_paths.append(path)
    stack_path = None
    if include_stack:
        stack_at = CAPTURED_AT + timedelta(seconds=light_count * 11 + 1)
        stack_path = product / "Stacked_1_Target_20260903-010030.fit"
        _write_stack(stack_path, stack_at)
    return root, tuple(light_paths), stack_path


def _planned(root: Path, archive_root: Path):
    discovery = discover_seestar_inputs(root)
    reconstruction = reconstruct_seestar_observations(discovery)
    return plan_seestar_archive(reconstruction, archive_root=archive_root)


def test_start_date_policy_flows_through_archive_reconciliation_and_index(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"

    result = archive_seestar_session(
        root, archive_root=archive_root, observation_date_policy="start"
    )
    prepared = orchestration.prepare_seestar_archive(
        root, archive_root=archive_root, observation_date_policy="start"
    )

    assert result.status is SeestarArchiveStatus.COMPLETE
    assert (archive_root / "Target/unknown/20260902/observation_01").is_dir()
    assert prepared.plan.observations[0].observation_name == "observation_01"
    assert "unknown — 2026-09-02" in (archive_root / "Target/INDEX.md").read_text()


def _fingerprint(path: Path) -> tuple[int, str]:
    content = path.read_bytes()
    return len(content), hashlib.sha256(content).hexdigest()


def test_real_seestar_copy_cli_reopens_tiffs_and_verifies_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "My Works"
    product = root / "IC 434"
    lights = root / "IC 434_sub"
    product.mkdir(parents=True)
    lights.mkdir()
    source_light = lights / "Light_IC 434.fit"
    source_stack = product / "Stacked_195_IC 434.fit"
    shutil.copyfile(REAL_DATA / "light.fit", source_light)
    shutil.copyfile(REAL_DATA / "stacked.fit", source_stack)
    jpeg = product / "Stacked_195_IC 434.jpg"
    jpeg.write_bytes(b"representative jpeg remains untouched")
    before = {path: _fingerprint(path) for path in (source_light, source_stack, jpeg)}
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--non-interactive"])

    assert status == 0
    assert {path: _fingerprint(path) for path in before} == before
    archived_light = next(archive_root.rglob("fits_images/lights/*.fit"))
    archived_stack = next(archive_root.rglob("seestar_stacked/*.fit"))
    assert _fingerprint(archived_light) == _fingerprint(source_light)
    assert _fingerprint(archived_stack) == _fingerprint(source_stack)
    stack_tiff = tifffile.imread(next(archive_root.rglob("seestar_stacked/*.tiff")))
    assert stack_tiff.shape == (3840, 2160, 3)
    assert stack_tiff.dtype == np.uint16
    assert not tuple(archive_root.rglob("tiff_images"))
    index = (archive_root / "IC 434/INDEX.md").read_text()
    assert "# IC 434" in index
    assert "### Observation 01" in index
    assert "S50_00000001" in index
    assert "Light subs: 1" in index
    assert "Stacked_195_IC 434.fit" in index
    assert "Seestar stack count: 195" in index
    assert "Archive complete" in capsys.readouterr().out


def test_full_copy_workflow_preserves_light_without_tiff_and_generates_stack_tiff(
    tmp_path: Path,
) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    jpeg = root / "Target/Stacked_1_Target.jpg"
    jpeg.write_bytes(b"jpeg remains ignored")
    before = {path: _fingerprint(path) for path in (*lights, stack, jpeg)}

    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.status is SeestarArchiveStatus.COMPLETE
    assert result.execution.copied_count == 2
    assert len(result.tiffs) == 1
    assert result.tiffs[0].outcome is ArchiveTiffOutcome.CREATED
    planned = result.plan.observations[0]
    assert planned.lights[0].tiff_destination is None
    assert result.tiffs[0].tiff_destination == planned.stack.tiff_destination
    assert not planned.tiff_directory.exists()
    assert planned.stack.tiff_destination.parent.name == "seestar_stacked"
    stack_tiff = tifffile.imread(planned.stack.tiff_destination)
    assert stack_tiff.shape == (8, 10, 3)
    assert stack_tiff.dtype == np.uint16
    assert planned.lights[0].fits_destination.read_bytes() == lights[0].read_bytes()
    assert (
        planned.lights[0].fits_destination.parent
        == planned.observation_directory / "fits_images/lights"
    )
    assert planned.stack.fits_destination.read_bytes() == stack.read_bytes()
    assert {path: _fingerprint(path) for path in (*lights, stack, jpeg)} == before
    assert tuple(archive_root.rglob("INDEX.md")) == (archive_root / "Target/INDEX.md",)
    index = (archive_root / "Target/INDEX.md").read_text()
    assert "Light subs: 1" in index
    assert "Stacked_1_Target_20260903-010030.fit" in index


def test_convert_lights_flag_creates_individual_light_tiff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        ["archive", str(root), str(archive_root), "--convert-lights", "--non-interactive"]
    )

    assert status == 0
    observation = archive_root / "Target/unknown/20260903/observation_01"
    assert tuple((observation / "fits_images/lights").glob("*.fit"))
    assert tuple((observation / "tiff_images/lights").glob("*.tiff"))
    assert not (observation / "tmp").exists()
    assert tuple((observation / "seestar_stacked").glob("*.tiff"))


def test_library_convert_lights_uses_archived_fits_after_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, lights, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    inputs = []
    real_convert = light_tiff.convert_fits_to_tiff

    def record(input_path, output_path):
        inputs.append(Path(input_path))
        real_convert(input_path, output_path)

    monkeypatch.setattr(light_tiff, "convert_fits_to_tiff", record)
    result = archive_seestar_session(
        root,
        archive_root=archive_root,
        source_action=SourceAction.MOVE,
        convert_lights=True,
    )

    assert result.light_tiffs[0].outcome is LightTiffOutcome.CREATED
    assert inputs == [result.execution.files[0].destination_path]
    assert not lights[0].exists()
    assert result.execution.files[0].destination_path.exists()


def test_telescope_hierarchy_light_conversion_uses_archived_fits_and_observation_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, lights, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    converted_inputs = []
    real_convert = light_tiff.convert_fits_to_tiff

    def record(input_path, output_path):
        converted_inputs.append(Path(input_path))
        real_convert(input_path, output_path)

    monkeypatch.setattr(light_tiff, "convert_fits_to_tiff", record)
    result = archive_seestar_session(
        root,
        archive_root=archive_root,
        hierarchy_template="{telescope}/{target}",
        source_action=SourceAction.MOVE,
        convert_lights=True,
    )

    observation = result.plan.observations[0]
    assert result.status is SeestarArchiveStatus.COMPLETE
    assert observation.observation_directory == (
        archive_root / "S50_12345678/Target/observation_01"
    )
    assert converted_inputs == [observation.lights[0].fits_destination]
    assert result.light_tiffs[0].tiff_destination == (
        observation.observation_directory
        / "tiff_images/lights"
        / observation.lights[0].source_path.with_suffix(".tiff").name
    )
    assert not lights[0].exists()


def test_repeat_identical_lights_use_one_aggregate_decision_and_verify_tiff(
    tmp_path: Path,
) -> None:
    root, _, _ = _source_tree(tmp_path, light_count=2, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root, convert_lights=True)
    calls = []

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        convert_lights=True,
        process_existing_lights=lambda total, create, compare: (
            calls.append((total, create, compare)) or True
        ),
    )

    assert calls == [(2, 0, 2)]
    assert all(item.outcome is LightTiffOutcome.ALREADY_PRESENT for item in second.light_tiffs)
    assert all(item.tiff_destination.exists() for item in first.light_tiffs)
    assert second.status is SeestarArchiveStatus.COMPLETE


def test_declined_existing_lights_are_unchanged_and_not_skipped(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    observation = first.plan.observations[0]

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        convert_lights=True,
        process_existing_lights=lambda *_: False,
    )

    assert second.existing_lights_declined == 1
    assert second.light_tiffs == ()
    assert not observation.tiff_directory.exists()
    assert second.status is SeestarArchiveStatus.COMPLETE


def test_declining_existing_lights_does_not_suppress_new_light_conversion(tmp_path: Path) -> None:
    root, lights, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    existing_destination = first.execution.files[0].destination_path
    new_source = lights[0].with_name("Light_2_Target_20260903-010011.fit")
    _write_raw(new_source, CAPTURED_AT + timedelta(seconds=11))
    decisions = []

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        convert_lights=True,
        process_existing_lights=lambda total, create, compare: (
            decisions.append((total, create, compare)) or False
        ),
    )

    assert decisions == [(1, 1, 0)]
    assert second.existing_lights_declined == 1
    assert [item.outcome for item in second.light_tiffs] == [LightTiffOutcome.CREATED]
    assert second.light_tiffs[0].archived_fits_path.name == new_source.name
    existing_tiff = (
        existing_destination.parents[2]
        / "tiff_images/lights"
        / existing_destination.with_suffix(".tiff").name
    )
    assert not existing_tiff.exists()
    assert not any(item.outcome is LightTiffOutcome.SKIPPED for item in second.light_tiffs)


def test_broken_primary_symlink_counts_as_existing_tiff_for_aggregate(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    archived_fits = first.execution.files[0].destination_path
    primary = (
        archived_fits.parents[2] / "tiff_images/lights" / archived_fits.with_suffix(".tiff").name
    )
    primary.parent.mkdir(parents=True)
    primary.symlink_to(tmp_path / "missing.tiff")
    decisions = []

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        convert_lights=True,
        process_existing_lights=lambda total, create, compare: (
            decisions.append((total, create, compare)) or False
        ),
    )

    assert decisions == [(1, 0, 1)]
    assert second.existing_lights_declined == 1
    assert second.light_tiffs == ()
    assert primary.is_symlink()


def test_cli_non_interactive_repeat_processes_existing_and_safely_skips_collision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root, convert_lights=True)
    primary = first.light_tiffs[0].tiff_destination
    primary.write_bytes(b"different existing primary")
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())
    input_mock = Mock(side_effect=AssertionError("non-interactive archive prompted"))
    monkeypatch.setattr("builtins.input", input_mock)

    status = cli.main(
        [
            "archive",
            str(root),
            str(archive_root),
            "--convert-lights",
            "--non-interactive",
        ]
    )

    assert status == 0
    input_mock.assert_not_called()
    assert primary.read_bytes() == b"different existing primary"
    assert not primary.with_name(f"{primary.name}.duplicate").exists()
    output = capsys.readouterr().out
    assert "  1 skipped" in output
    assert "Process these existing FITS?" not in output


@pytest.mark.parametrize(
    ("decision", "outcome"),
    [
        (LightTiffCollisionDecision.KEEP_BOTH, LightTiffOutcome.DUPLICATE_CREATED),
        (LightTiffCollisionDecision.REPLACE_EXISTING, LightTiffOutcome.PRIMARY_REPLACED),
        (LightTiffCollisionDecision.SKIP, LightTiffOutcome.SKIPPED),
    ],
)
def test_repeat_differing_light_tiff_uses_collision_decision(
    tmp_path: Path,
    decision: LightTiffCollisionDecision,
    outcome: LightTiffOutcome,
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root, convert_lights=True)
    primary = first.light_tiffs[0].tiff_destination
    primary.write_bytes(b"different")

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        convert_lights=True,
        light_tiff_collision_decider=lambda *_: decision,
    )

    assert second.light_tiffs[0].outcome is outcome
    assert second.status is SeestarArchiveStatus.COMPLETE
    assert not primary.with_name(f"{primary.name}.duplicate.2").exists()


def test_light_conversion_failure_continues_and_makes_archive_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path, light_count=2, include_stack=False)
    archive_root = tmp_path / "archive"
    real_convert = light_tiff.convert_fits_to_tiff
    calls = 0

    def fail_first(input_path, output_path):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("representative writer failure")
        real_convert(input_path, output_path)

    monkeypatch.setattr(light_tiff, "convert_fits_to_tiff", fail_first)
    result = archive_seestar_session(root, archive_root=archive_root, convert_lights=True)

    assert [item.outcome for item in result.light_tiffs] == [
        LightTiffOutcome.FAILED,
        LightTiffOutcome.CREATED,
    ]
    assert result.status is SeestarArchiveStatus.PARTIAL
    assert all(item.destination_path.exists() for item in result.execution.files)


def test_convert_lights_dry_run_reports_plan_without_converter_or_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())
    converter = Mock(side_effect=AssertionError("converter called during dry run"))
    monkeypatch.setattr(light_tiff, "convert_fits_to_tiff", converter)

    status = cli.main(
        [
            "archive",
            str(root),
            str(archive_root),
            "--dry-run",
            "--convert-lights",
            "--non-interactive",
        ]
    )

    assert status == 0
    assert not archive_root.exists()
    converter.assert_not_called()
    output = capsys.readouterr().out
    assert "Light TIFF candidates" in output
    assert "Candidates with no existing destination TIFF: 1" in output
    assert "Existing TIFF destinations requiring comparison during real conversion: 0" in output
    assert "Previously archived light FITS reliably identified: 0" in output


def test_convert_lights_dry_run_existing_primary_requires_later_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root, convert_lights=True)
    primary = first.light_tiffs[0].tiff_destination
    before = {path: _fingerprint(path) for path in archive_root.rglob("*") if path.is_file()}
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())
    converter = Mock(side_effect=AssertionError("converter called during dry run"))
    candidate_hash = Mock(side_effect=AssertionError("candidate digest compared during dry run"))
    collision_prompt = Mock(side_effect=AssertionError("TIFF collision prompt issued"))
    existing_prompt = Mock(side_effect=AssertionError("existing-FITS prompt issued"))
    monkeypatch.setattr(light_tiff, "convert_fits_to_tiff", converter)
    monkeypatch.setattr(light_tiff, "sha256_file", candidate_hash)
    monkeypatch.setattr(cli, "_prompt_light_tiff_collision", collision_prompt)
    monkeypatch.setattr(cli, "_prompt_process_existing_lights", existing_prompt)

    status = cli.main(
        [
            "archive",
            str(root),
            str(archive_root),
            "--dry-run",
            "--convert-lights",
            "--non-interactive",
        ]
    )

    assert status == 0
    converter.assert_not_called()
    candidate_hash.assert_not_called()
    collision_prompt.assert_not_called()
    existing_prompt.assert_not_called()
    assert {
        path: _fingerprint(path) for path in archive_root.rglob("*") if path.is_file()
    } == before
    assert not (primary.parents[2] / "tmp").exists()
    output = capsys.readouterr().out
    assert "Candidates with no existing destination TIFF: 0" in output
    assert "Existing TIFF destinations requiring comparison during real conversion: 1" in output


def test_light_derivative_failure_composes_with_original_collision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path, light_count=2, include_stack=False)
    archive_root = tmp_path / "archive"
    real_execute = execute_archive_plan

    def execute_with_collision(plan, **kwargs):
        execution = real_execute(plan, **kwargs)
        files = list(execution.files)
        files[1] = replace(
            files[1],
            outcome=ArchiveFileOutcome.COLLISION,
            destination_established=False,
            diagnostic="representative original collision",
        )
        return replace(execution, files=tuple(files))

    monkeypatch.setattr(orchestration, "execute_archive_plan", execute_with_collision)
    monkeypatch.setattr(
        light_tiff,
        "convert_fits_to_tiff",
        Mock(side_effect=OSError("representative derivative failure")),
    )

    result = archive_seestar_session(root, archive_root=archive_root, convert_lights=True)

    assert [item.outcome for item in result.execution.files] == [
        ArchiveFileOutcome.COPIED,
        ArchiveFileOutcome.COLLISION,
    ]
    assert [item.outcome for item in result.light_tiffs] == [LightTiffOutcome.FAILED]
    assert result.execution.files[0].destination_path.exists()
    assert result.status is SeestarArchiveStatus.PARTIAL


def test_stack_processing_is_independent_of_convert_lights(tmp_path: Path) -> None:
    plain_root, _, _ = _source_tree(tmp_path / "plain")
    converted_root, _, _ = _source_tree(tmp_path / "converted")

    plain = archive_seestar_session(plain_root, archive_root=tmp_path / "plain-archive")
    converted = archive_seestar_session(
        converted_root,
        archive_root=tmp_path / "converted-archive",
        convert_lights=True,
    )

    assert [item.outcome for item in plain.tiffs] == [ArchiveTiffOutcome.CREATED]
    assert [item.outcome for item in converted.tiffs] == [ArchiveTiffOutcome.CREATED]
    assert _fingerprint(plain.tiffs[0].tiff_destination) == _fingerprint(
        converted.tiffs[0].tiff_destination
    )
    assert plain.tiffs[0].tiff_destination.parent.name == "seestar_stacked"
    assert converted.tiffs[0].tiff_destination.parent.name == "seestar_stacked"


def test_target_index_contains_required_structured_metadata(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"

    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.indexes[0].outcome is ArchiveIndexOutcome.CREATED
    content = result.indexes[0].index_path.read_text()
    assert content == (
        "# Target\n\n"
        "## unknown — 2026-09-03\n\n"
        "### Observation 01\n\n"
        "- Telescope: S50_12345678\n"
        "- First light: 2026-09-03 01:00:00\n"
        "- Last light: 2026-09-03 01:00:00\n"
        "- Exposure: 10.0 s\n"
        "- Filter: LP\n"
        "- Light subs: 1\n"
        "- Seestar stack: Stacked_1_Target_20260903-010030.fit\n"
        "- Seestar stack count: 1\n"
        "- Capture mode: Alt-Az\n"
        "- GPS: 51.400000, -0.700000\n"
    )


def test_index_placement_follows_alternative_hierarchy(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"

    result = archive_seestar_session(
        root,
        archive_root=archive_root,
        hierarchy_template="{location}/{session_end_date}/{target}",
        explicit_location="Home",
    )

    assert result.indexes[0].index_path == archive_root / "Home/INDEX.md"
    assert result.indexes[0].index_path.is_file()


def test_index_rerun_is_unchanged_and_does_not_duplicate_observation(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    content = first.indexes[0].index_path.read_bytes()

    second = archive_seestar_session(root, archive_root=archive_root)

    assert second.indexes[0].outcome is ArchiveIndexOutcome.UNCHANGED
    assert second.indexes[0].index_path.read_bytes() == content
    assert content.count(b"### Observation 01") == 1


def test_index_failure_is_partial_and_preserves_previous_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    index_path = first.indexes[0].index_path
    index_path.write_text("previous index\n")

    monkeypatch.setattr(indexing.os, "replace", Mock(side_effect=OSError("replace failed")))
    second = archive_seestar_session(root, archive_root=archive_root)

    assert second.indexes[0].outcome is ArchiveIndexOutcome.FAILED
    assert second.status is SeestarArchiveStatus.PARTIAL
    assert index_path.read_text() == "previous index\n"
    assert all(item.destination_path.exists() for item in second.execution.files)
    assert all(item.tiff_destination.exists() for item in first.tiffs)
    assert not tuple(index_path.parent.glob(".INDEX.md.*.tmp"))


def test_move_archives_originals_before_tiff_generation(tmp_path: Path) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    original_content = {path.name: path.read_bytes() for path in (*lights, stack)}

    result = archive_seestar_session(
        root,
        archive_root=archive_root,
        source_action=SourceAction.MOVE,
    )

    assert result.status is SeestarArchiveStatus.COMPLETE
    assert result.execution.moved_count == 2
    assert not any(path.exists() for path in (*lights, stack))
    assert all(item.archived_fits_path.exists() for item in result.tiffs)
    assert {
        item.destination_path.name: item.destination_path.read_bytes()
        for item in result.execution.files
    } == original_content
    assert all(item.tiff_destination.exists() for item in result.tiffs)


def test_incremental_real_archive_allocates_next_observation_and_preserves_history(
    tmp_path: Path,
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)

    later_root = tmp_path / "Later Works"
    product = later_root / "Target"
    lights = later_root / "Target_sub"
    product.mkdir(parents=True)
    lights.mkdir()
    _write_raw(
        lights / "Light_2_Target_20260903-020000.fit",
        CAPTURED_AT + timedelta(hours=1),
    )
    _write_stack(
        product / "Stacked_1_Target_20260903-020012.fit",
        CAPTURED_AT + timedelta(hours=1, seconds=12),
    )

    second = archive_seestar_session(later_root, archive_root=archive_root)

    assert first.plan.observations[0].observation_name == "observation_01"
    assert second.plan.observations[0].observation_name == "observation_02"
    assert (archive_root / "Target/unknown/20260903/observation_01").is_dir()
    assert (archive_root / "Target/unknown/20260903/observation_02").is_dir()
    content = (archive_root / "Target/INDEX.md").read_text()
    assert content.count("### Observation 01") == 1
    assert content.count("### Observation 02") == 1


def test_lights_only_and_stack_only_workflows_do_not_invent_missing_frames(
    tmp_path: Path,
) -> None:
    lights_root, _, _ = _source_tree(tmp_path / "lights-case", include_stack=False)
    lights_result = archive_seestar_session(lights_root, archive_root=tmp_path / "lights-archive")

    stack_root = tmp_path / "stack-case/My Works"
    product = stack_root / "Target"
    product.mkdir(parents=True)
    _write_stack(product / "Stacked_3_Target_20260903-010012.fit")
    stack_result = archive_seestar_session(stack_root, archive_root=tmp_path / "stack-archive")

    assert lights_result.status is SeestarArchiveStatus.COMPLETE
    assert lights_result.plan.observations[0].stack is None
    assert lights_result.tiffs == ()
    assert not lights_result.plan.observations[0].tiff_directory.exists()
    assert "Seestar stack: none" in lights_result.indexes[0].index_path.read_text()
    assert stack_result.status is SeestarArchiveStatus.COMPLETE
    assert stack_result.plan.observations[0].lights == ()
    assert len(stack_result.tiffs) == 1
    assert stack_result.tiffs[0].outcome is ArchiveTiffOutcome.CREATED
    assert stack_result.tiffs[0].tiff_destination.is_file()
    assert "Light subs: 0" in stack_result.indexes[0].index_path.read_text()
    assert "Stacked_3_Target" in stack_result.indexes[0].index_path.read_text()


def test_multiple_observations_have_separate_outputs_and_one_complete_index(
    tmp_path: Path,
) -> None:
    root = tmp_path / "My Works"
    product = root / "Target"
    lights = root / "Target_sub"
    product.mkdir(parents=True)
    lights.mkdir()
    for number, offset in ((1, 0), (2, 3600)):
        captured = CAPTURED_AT + timedelta(seconds=offset)
        _write_raw(lights / f"Light_{number}_Target_20260903-0{number}0000.fit", captured)
        _write_stack(
            product / f"Stacked_1_Target_20260903-0{number}0012.fit",
            captured + timedelta(seconds=12),
        )

    result = archive_seestar_session(root, archive_root=tmp_path / "archive")

    assert result.status is SeestarArchiveStatus.COMPLETE
    assert [item.observation_name for item in result.plan.observations] == [
        "observation_01",
        "observation_02",
    ]
    assert all(item.observation_directory.is_dir() for item in result.plan.observations)
    assert len(result.tiffs) == 2
    assert all(item.tiff_destination.is_file() for item in result.tiffs)
    content = result.indexes[0].index_path.read_text()
    assert content.count("### Observation") == 2


def test_archive_cli_dry_run_plans_without_any_filesystem_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    jpeg = root / "Target/preview.jpg"
    jpeg.write_bytes(b"untouched jpeg")
    sources = (*lights, stack, jpeg)
    before = {path: (_fingerprint(path), path.stat().st_mtime_ns) for path in sources}
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--dry-run", "--non-interactive"])

    assert status == 0
    assert not archive_root.exists()
    assert {path: (_fingerprint(path), path.stat().st_mtime_ns) for path in sources} == before
    assert not tuple(tmp_path.rglob("*.tiff"))
    assert not tuple(tmp_path.rglob("*.tmp"))
    assert not tuple(tmp_path.rglob("INDEX.md"))
    output = capsys.readouterr().out
    assert "Archive dry run" in output
    assert "Summary: 1 observations; 1 light FITS; 1 stacked FITS; action=copy; " in output
    assert output.count("Hierarchy: {target}/{location}/{session_end_date}") == 1
    assert "Observation observation_01" in output
    assert "Target: Target" in output
    assert "Location: unknown" in output
    assert "Session end: " in output
    assert "Telescope: S50_12345678" in output
    assert "Files: 1 light FITS; 1 stacked FITS" in output
    assert "Warnings: none (0 observation metadata, 0 planning, 0 discovery)" in output
    assert "FITS " not in output
    assert f"Index: {archive_root / 'Target/INDEX.md'}" in output


def test_archive_cli_dry_run_reports_telescope_hierarchy_and_resolved_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    hierarchy = "{telescope}/{target}/{session_end_date}"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        [
            "archive",
            str(root),
            str(archive_root),
            "--hierarchy",
            hierarchy,
            "--dry-run",
            "--non-interactive",
        ]
    )

    assert status == 0
    assert not archive_root.exists()
    output = capsys.readouterr().out
    assert f"Hierarchy: {hierarchy}" in output
    assert f"Destination: {archive_root / 'S50_12345678/Target/20260903/observation_01'}" in output
    assert f"Index: {archive_root / 'S50_12345678/INDEX.md'}" in output


def test_archive_cli_verbose_dry_run_groups_complete_mappings_by_observation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        [
            "--verbose",
            "archive",
            str(root),
            str(archive_root),
            "--dry-run",
            "--non-interactive",
        ]
    )

    assert status == 0
    output = capsys.readouterr().out
    observation = output.index("Observation observation_01")
    mappings = output.index("Planned mappings:", observation)
    assert mappings > observation
    assert f"FITS {lights[0]} ->" in output[mappings:]
    assert f"FITS {stack} ->" in output[mappings:]
    assert "; TIFF ->" in output[mappings:]


def test_archive_cli_dry_run_retains_raw_telescope_without_inference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    _set_device(root, "Unrecognised Scope_42")
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    assert (
        cli.main(
            ["archive", str(root), str(tmp_path / "archive"), "--dry-run", "--non-interactive"]
        )
        == 0
    )

    output = capsys.readouterr().out
    assert "Telescope: Unrecognised Scope_42" in output


def test_archive_cli_dry_run_keeps_multiple_observation_details_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, lights, _ = _source_tree(tmp_path, light_count=2, include_stack=False)
    devices = ("S50_99643794", "S50 Pro_edfe7fb2")
    for path, device in zip(lights, devices, strict=True):
        with fits.open(path, mode="update") as hdus:
            hdus[0].header["TELESCOP"] = device
    archive_root = tmp_path / "archive"
    prepared = orchestration.prepare_seestar_archive(root, archive_root=archive_root)
    assert len(prepared.plan.observations) == 2
    monkeypatch.setattr(cli, "prepare_seestar_archive", Mock(return_value=prepared))
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--dry-run", "--non-interactive"])

    assert status == 0
    captured = capsys.readouterr()
    assert "Observation warning — observation_01:" in captured.err
    assert "Observation warning — observation_02:" in captured.err
    blocks = captured.out.split("\nObservation ")[1:]
    assert len(blocks) == 2
    for block, observation, device in zip(blocks, prepared.plan.observations, devices, strict=True):
        assert block.startswith(observation.observation_name)
        assert f"Telescope: {device}" in block
        assert f"Destination: {observation.observation_directory}" in block
        assert "Files: 1 light FITS; 0 stacked FITS" in block
        assert all(other not in block for other in devices if other != device)


def test_archive_cli_dry_run_displays_unknown_for_missing_telescope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    _set_device(root, None)
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        [
            "archive",
            str(root),
            str(tmp_path / "archive"),
            "--dry-run",
            "--non-interactive",
        ]
    )

    assert status == 0
    captured = capsys.readouterr()
    telescope_lines = [
        line.strip() for line in captured.out.splitlines() if line.strip().startswith("Telescope:")
    ]
    assert telescope_lines == ["Telescope: unknown"]


@pytest.mark.parametrize(
    ("include_stack", "expected_summary", "expected_files"),
    [
        (False, "1 light FITS; 0 stacked FITS", "Files: 1 light FITS; 0 stacked FITS"),
        (True, "1 light FITS; 1 stacked FITS", "Files: 1 light FITS; 1 stacked FITS"),
    ],
)
def test_archive_cli_dry_run_counts_planned_lights_and_stack_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    include_stack: bool,
    expected_summary: str,
    expected_files: str,
) -> None:
    root, _, stack = _source_tree(tmp_path, include_stack=include_stack)
    if stack is not None:
        stack.rename(stack.with_name(stack.name.replace("Stacked_1_", "Stacked_195_")))
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        [
            "archive",
            str(root),
            str(tmp_path / "archive"),
            "--dry-run",
            "--non-interactive",
        ]
    )

    assert status == 0
    captured = capsys.readouterr()
    assert expected_summary in captured.out
    assert expected_files in captured.out
    if include_stack:
        assert "195 stacked FITS" not in captured.out


def test_archive_cli_empty_dry_run_reports_clean_zero_plan_without_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source_root = tmp_path / "empty"
    source_root.mkdir()
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        [
            "archive",
            str(source_root),
            str(archive_root),
            "--dry-run",
            "--non-interactive",
        ]
    )

    assert status == 0
    assert tuple(source_root.iterdir()) == ()
    assert not archive_root.exists()
    captured = capsys.readouterr()
    assert "Summary: 0 observations; 0 light FITS; 0 stacked FITS" in captured.out
    assert captured.out.count("Hierarchy: {target}/{location}/{session_end_date}") == 1
    assert "Warnings: none (0 observation metadata, 0 planning, 0 discovery)" in captured.out
    assert captured.err == ""


@pytest.mark.parametrize(
    ("policy", "expected_create", "expected_existing"),
    [
        ("skip-identical", 1, 1),
        ("overwrite", 1, 1),
        ("error", 0, 0),
    ],
)
def test_archive_cli_dry_run_reports_only_reliably_identified_archived_lights(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    policy: str,
    expected_create: int,
    expected_existing: int,
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    assert first.status is SeestarArchiveStatus.COMPLETE
    before = _tree_fingerprint(archive_root)
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())
    converter = Mock(side_effect=AssertionError("converter called during dry run"))
    collision_prompt = Mock(side_effect=AssertionError("TIFF collision prompt issued"))
    existing_prompt = Mock(side_effect=AssertionError("existing-FITS prompt issued"))
    monkeypatch.setattr(light_tiff, "convert_fits_to_tiff", converter)
    monkeypatch.setattr(cli, "_prompt_light_tiff_collision", collision_prompt)
    monkeypatch.setattr(cli, "_prompt_process_existing_lights", existing_prompt)

    status = cli.main(
        [
            "archive",
            str(root),
            str(archive_root),
            "--dry-run",
            "--convert-lights",
            "--collision-policy",
            policy,
            "--non-interactive",
        ]
    )

    assert status == 0
    assert _tree_fingerprint(archive_root) == before
    converter.assert_not_called()
    collision_prompt.assert_not_called()
    existing_prompt.assert_not_called()
    captured = capsys.readouterr()
    assert f"Candidates with no existing destination TIFF: {expected_create}" in captured.out
    assert (
        "Existing TIFF destinations requiring comparison during real conversion: 0" in captured.out
    )
    assert (
        f"Previously archived light FITS reliably identified: {expected_existing}" in captured.out
    )
    assert "would be created" not in captured.out
    assert "converted" not in captured.out


def test_archive_cli_dry_run_reports_one_prepared_result_without_reprocessing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    prepared = orchestration.prepare_seestar_archive(root, archive_root=archive_root)
    prepare = Mock(return_value=prepared)
    discover = Mock(side_effect=AssertionError("reporting rediscovered inputs"))
    reconstruct = Mock(side_effect=AssertionError("reporting reconstructed observations"))
    plan = Mock(side_effect=AssertionError("reporting replanned destinations"))
    monkeypatch.setattr(cli, "prepare_seestar_archive", prepare)
    monkeypatch.setattr(cli, "plan_seestar_archive", plan)
    monkeypatch.setattr(orchestration, "discover_seestar_inputs", discover)
    monkeypatch.setattr(orchestration, "reconstruct_seestar_observations", reconstruct)
    monkeypatch.setattr(orchestration, "plan_seestar_archive", plan)
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--dry-run", "--non-interactive"])

    assert status == 0
    assert "Observation observation_01" in capsys.readouterr().out
    prepare.assert_called_once()
    discover.assert_not_called()
    reconstruct.assert_not_called()
    plan.assert_not_called()


@pytest.mark.parametrize(
    ("diagnostic", "logical_target"),
    [
        ("Conflicting FITS target evidence: ('Target A', 'Target B')", "Target A"),
        ("Conflicting source GPS evidence: [(51.4, -0.7), (52.0, -1.0)]", "Target"),
        ("No target evidence; using explicit unknown fallback", "unknown"),
    ],
)
def test_archive_cli_dry_run_preserves_observation_metadata_diagnostics(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    diagnostic: str,
    logical_target: str,
) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    prepared = orchestration.prepare_seestar_archive(root, archive_root=archive_root)
    observation = prepared.plan.observations[0]
    metadata = replace(
        observation.metadata,
        logical_target=logical_target,
        target_component=logical_target,
        diagnostics=(diagnostic,),
    )
    prepared = replace(
        prepared,
        plan=replace(
            prepared.plan,
            observations=(replace(observation, metadata=metadata),),
        ),
    )
    prepare = Mock(return_value=prepared)
    monkeypatch.setattr(cli, "prepare_seestar_archive", prepare)
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--dry-run", "--non-interactive"])

    assert status == 0
    prepare.assert_called_once()
    captured = capsys.readouterr()
    assert f"Target: {logical_target}" in captured.out
    assert "Warnings: 1 (details reported below for observation_01)" in captured.out
    assert "Warnings: 1 total (1 observation metadata, 0 planning, 0 discovery)" in captured.out
    assert diagnostic not in captured.out
    assert captured.err.splitlines() == [f"Observation warning — observation_01: {diagnostic}"]


def test_archive_cli_dry_run_reports_all_warning_categories_once_without_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, lights, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    before = {path: (_fingerprint(path), path.stat().st_mtime_ns) for path in lights}
    prepared = orchestration.prepare_seestar_archive(root, archive_root=archive_root)
    observation = prepared.plan.observations[0]
    metadata_diagnostic = "retained observation metadata diagnostic"
    planning_diagnostic = "retained planning diagnostic"
    discovery_diagnostic = "retained discovery diagnostic"
    planned_observation = replace(
        observation,
        metadata=replace(observation.metadata, diagnostics=(metadata_diagnostic,)),
    )
    discovery_item = replace(prepared.discovery.items[0], problem=discovery_diagnostic)
    prepared = replace(
        prepared,
        discovery=replace(
            prepared.discovery,
            items=(discovery_item, *prepared.discovery.items[1:]),
        ),
        plan=replace(
            prepared.plan,
            observations=(planned_observation,),
            problems=(
                ArchivePlanningProblem(
                    observation=observation.reconstructed,
                    messages=(planning_diagnostic,),
                ),
            ),
        ),
    )
    monkeypatch.setattr(cli, "prepare_seestar_archive", Mock(return_value=prepared))
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--dry-run", "--non-interactive"])

    assert status == 1
    assert not archive_root.exists()
    assert {path: (_fingerprint(path), path.stat().st_mtime_ns) for path in lights} == before
    captured = capsys.readouterr()
    assert "Warnings: 3 total (1 observation metadata, 1 planning, 1 discovery)" in captured.out
    assert captured.err.splitlines() == [
        f"Planning problem: {planning_diagnostic}",
        f"Discovery problem: {discovery_item.source_path}: {discovery_diagnostic}",
        f"Observation warning — observation_01: {metadata_diagnostic}",
    ]


@pytest.mark.parametrize(
    ("arguments", "source_exists", "summary"),
    [([], True, "2 copied"), (["--source-action", "move"], False, "2 moved")],
)
def test_archive_cli_real_copy_and_move_workflows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    source_exists: bool,
    summary: str,
) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--non-interactive", *arguments])

    assert status == 0
    assert all(path.exists() is source_exists for path in (*lights, stack))
    assert len(tuple(archive_root.rglob("*.fit"))) == 2
    assert len(tuple(archive_root.rglob("*.tiff"))) == 1
    assert not tuple(archive_root.rglob("tiff_images"))
    output = capsys.readouterr().out
    assert summary in output
    assert tuple(archive_root.rglob("INDEX.md")) == (archive_root / "Target/INDEX.md",)
    assert "Indexes: 1 created" in output


def test_archive_cli_verbose_does_not_change_normal_archive_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    plain_root, _, _ = _source_tree(tmp_path / "plain")
    verbose_root, _, _ = _source_tree(tmp_path / "verbose")
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    plain_status = cli.main(
        [
            "archive",
            str(plain_root),
            str(tmp_path / "plain-archive"),
            "--non-interactive",
        ]
    )
    plain = capsys.readouterr()
    verbose_status = cli.main(
        [
            "--verbose",
            "archive",
            str(verbose_root),
            str(tmp_path / "verbose-archive"),
            "--non-interactive",
        ]
    )
    verbose = capsys.readouterr()

    assert plain_status == verbose_status == 0
    assert plain.out == verbose.out
    assert "Archive complete: 2 copied" in plain.out
    assert "Indexes: 1 created" in plain.out
    assert "Archive dry run" not in plain.out
    assert "Planned mappings:" not in plain.out
    assert plain.err == verbose.err == ""


@pytest.mark.parametrize(
    ("answers", "expected_location"),
    [([""], "Warfield"), (["n", "  Manual Site  "], "Manual Site"), (["n", ""], "unknown")],
)
def test_archive_cli_interactive_saved_match_accept_reject_or_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers: list[str],
    expected_location: str,
) -> None:
    root, _, _ = _source_tree(tmp_path)
    config = ArchiveConfig(saved_locations=(SavedLocation("Warfield", 51.4, -0.7, 100),))
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: config)
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    prompt = Mock(side_effect=answers)
    monkeypatch.setattr("builtins.input", prompt)

    status = cli.main(["archive", str(root), str(tmp_path / "archive"), "--dry-run"])

    assert status == 0
    assert f"Location: {expected_location}" in capsys.readouterr().out
    assert prompt.call_count == len(answers)


@pytest.mark.parametrize(
    ("extra_arguments", "expected_location"),
    [([], "Warfield"), (["--location", "Explicit Place"], "Explicit Place")],
)
def test_archive_cli_noninteractive_saved_match_and_explicit_precedence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    extra_arguments: list[str],
    expected_location: str,
) -> None:
    root, _, _ = _source_tree(tmp_path)
    config = ArchiveConfig(saved_locations=(SavedLocation("Warfield", 51.4, -0.7, 100),))
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: config)
    prompt = Mock(side_effect=AssertionError("must not prompt"))
    monkeypatch.setattr("builtins.input", prompt)

    status = cli.main(
        [
            "archive",
            str(root),
            str(tmp_path / "archive"),
            "--dry-run",
            "--non-interactive",
            *extra_arguments,
        ]
    )

    assert status == 0
    assert f"Location: {expected_location}" in capsys.readouterr().out
    prompt.assert_not_called()


def test_archive_cli_loads_real_config_and_cli_location_overrides_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, _ = _source_tree(tmp_path)
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        """
[archive]
hierarchy = "{location}/{session_end_date}/{target}"
source_action = "move"
collision_policy = "error"

[[locations]]
name = "GPS Home"
latitude = 51.4
longitude = -0.7
radius_m = 100
""".strip()
    )

    saved_status = cli.main(
        [
            "archive",
            str(root),
            str(tmp_path / "saved-archive"),
            "--config",
            str(config_path),
            "--dry-run",
            "--non-interactive",
        ]
    )
    saved_output = capsys.readouterr().out
    explicit_status = cli.main(
        [
            "archive",
            str(root),
            str(tmp_path / "explicit-archive"),
            "--config",
            str(config_path),
            "--location",
            "CLI Place",
            "--collision-policy",
            "skip-identical",
            "--dry-run",
            "--non-interactive",
        ]
    )
    explicit_output = capsys.readouterr().out

    assert saved_status == explicit_status == 0
    assert saved_output.count("Hierarchy: {location}/{session_end_date}/{target}") == 1
    assert "Location: GPS Home" in saved_output
    assert (
        f"Destination: {tmp_path / 'saved-archive/GPS Home/20260903/Target/observation_01'}"
        in saved_output
    )
    assert "action=move" in saved_output
    assert "collision=error" in saved_output
    assert explicit_output.count("Hierarchy: {location}/{session_end_date}/{target}") == 1
    assert "Location: CLI Place" in explicit_output
    assert (
        f"Destination: {tmp_path / 'explicit-archive/CLI Place/20260903/Target/observation_01'}"
        in explicit_output
    )
    assert "collision=skip_identical" in explicit_output


def test_archive_cli_empty_and_malformed_workflows_have_established_exit_codes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())
    empty = tmp_path / "empty"
    empty.mkdir()

    assert (
        cli.main(["archive", str(empty), str(tmp_path / "empty-archive"), "--non-interactive"]) == 0
    )
    assert not (tmp_path / "empty-archive").exists()

    malformed = tmp_path / "malformed"
    malformed.mkdir()
    (malformed / "broken.fit").write_text("not a FITS file")
    status = cli.main(
        ["archive", str(malformed), str(tmp_path / "bad-archive"), "--non-interactive"]
    )

    assert status == 1
    assert "Archive failed" in capsys.readouterr().out
    assert not (tmp_path / "bad-archive").exists()


def test_archive_cli_partial_result_returns_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())
    arguments = ["archive", str(root), str(archive_root), "--non-interactive"]

    assert cli.main(arguments) == 0
    assert cli.main(arguments) == 1
    content = (archive_root / "Target/INDEX.md").read_text()
    assert content.count("### Observation 01") == 1


def test_identical_archived_fits_can_generate_missing_tiffs(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    for item in first.tiffs:
        item.tiff_destination.unlink()

    second = archive_seestar_session(root, archive_root=archive_root)

    assert second.execution.skipped_count == 2
    assert all(
        item.original_execution.outcome is ArchiveFileOutcome.SKIPPED_IDENTICAL
        for item in second.tiffs
    )
    assert all(item.outcome is ArchiveTiffOutcome.CREATED for item in second.tiffs)
    assert second.status is SeestarArchiveStatus.COMPLETE


def test_existing_light_tiff_is_not_deleted_or_migrated(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    plan = _planned(root, archive_root)
    legacy_tiff = plan.observations[0].tiff_directory / "Light_1_Target_20260903-010000.tiff"
    legacy_tiff.parent.mkdir(parents=True)
    legacy_tiff.write_bytes(b"existing light TIFF")

    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.status is SeestarArchiveStatus.COMPLETE
    assert legacy_tiff.read_bytes() == b"existing light TIFF"
    assert len(result.tiffs) == 1
    assert result.tiffs[0].tiff_destination.parent.name == "seestar_stacked"


def test_original_collision_is_ineligible_for_tiff(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    plan = _planned(root, archive_root)
    planned_file = plan.observations[0].stack
    assert planned_file is not None
    planned_file.fits_destination.parent.mkdir(parents=True)
    _write_stack(planned_file.fits_destination)
    with fits.open(planned_file.fits_destination, mode="update") as hdus:
        hdus[0].data[0, 0, 0] += 1

    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.execution.files[1].outcome is ArchiveFileOutcome.COLLISION
    assert result.tiffs[0].outcome is ArchiveTiffOutcome.INELIGIBLE
    assert not planned_file.tiff_destination.exists()
    assert result.status is SeestarArchiveStatus.PARTIAL


def test_explicit_overwrite_replaces_different_fits_via_existing_safe_path(
    tmp_path: Path,
) -> None:
    root, lights, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    destination = first.execution.files[0].destination_path
    lights[0].unlink()
    header = _header(captured_at=CAPTURED_AT)
    header["BAYERPAT"] = "GRBG"
    fits.writeto(lights[0], np.full((8, 10), 4321, dtype=np.uint16), header=header)
    replacement = lights[0].read_bytes()

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        collision_policy=CollisionPolicy.OVERWRITE,
    )

    assert second.execution.files[0].outcome is ArchiveFileOutcome.COPIED
    assert destination.read_bytes() == replacement
    assert lights[0].read_bytes() == replacement
    assert second.tiffs == ()
    assert second.indexes[0].outcome in {
        ArchiveIndexOutcome.UPDATED,
        ArchiveIndexOutcome.UNCHANGED,
    }
    assert second.status is SeestarArchiveStatus.COMPLETE


def test_failed_original_archive_operation_does_not_generate_tiff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    real_execute = execute_archive_plan

    def remove_source_then_execute(plan, **kwargs):
        plan.observations[0].stack.source_path.unlink()
        return real_execute(plan, **kwargs)

    monkeypatch.setattr(orchestration, "execute_archive_plan", remove_source_then_execute)
    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.execution.files[1].outcome is ArchiveFileOutcome.FAILED
    assert result.tiffs[0].outcome is ArchiveTiffOutcome.INELIGIBLE
    assert not result.tiffs[0].tiff_destination.exists()
    assert result.status is SeestarArchiveStatus.PARTIAL


def test_existing_tiff_is_preserved_and_reported(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    destination = first.tiffs[0].tiff_destination
    before = _fingerprint(destination)

    second = archive_seestar_session(root, archive_root=archive_root)

    assert second.execution.files[0].outcome is ArchiveFileOutcome.SKIPPED_IDENTICAL
    assert second.tiffs[0].outcome is ArchiveTiffOutcome.COLLISION
    assert _fingerprint(destination) == before
    assert second.status is SeestarArchiveStatus.PARTIAL


def test_tiff_failure_after_move_preserves_archived_fits_without_restoring_source(
    tmp_path: Path,
) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    plan = _planned(root, archive_root)
    tiff_destination = plan.observations[0].stack.tiff_destination
    assert tiff_destination is not None
    tiff_destination.parent.mkdir(parents=True)
    tiff_destination.write_bytes(b"existing TIFF")

    result = archive_seestar_session(
        root,
        archive_root=archive_root,
        source_action=SourceAction.MOVE,
    )

    assert result.execution.files[0].outcome is ArchiveFileOutcome.MOVED
    assert result.tiffs[0].outcome is ArchiveTiffOutcome.COLLISION
    assert result.tiffs[0].archived_fits_path.exists()
    assert not lights[0].exists() and not stack.exists()
    assert tiff_destination.read_bytes() == b"existing TIFF"
    assert result.indexes[0].outcome is ArchiveIndexOutcome.CREATED
    assert "### Observation 01" in result.indexes[0].index_path.read_text()
    assert result.status is SeestarArchiveStatus.PARTIAL


def test_stack_tiff_conversion_failure_preserves_archived_originals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path, light_count=2)
    archive_root = tmp_path / "archive"
    real_convert = convert_fits_to_tiff

    def fail_stack(input_path: Path, output_path: Path) -> Path:
        if input_path.name.startswith("Stacked_"):
            raise ValueError("simulated conversion failure")
        return real_convert(input_path, output_path)

    monkeypatch.setattr(orchestration, "convert_fits_to_tiff", fail_stack)
    result = archive_seestar_session(root, archive_root=archive_root)

    assert [item.outcome for item in result.tiffs] == [
        ArchiveTiffOutcome.FAILED,
    ]
    assert all(item.archived_fits_path.exists() for item in result.tiffs)
    assert result.indexes[0].outcome is ArchiveIndexOutcome.CREATED
    assert "- Light subs: 2" in result.indexes[0].index_path.read_text()
    assert result.status is SeestarArchiveStatus.PARTIAL


def test_planning_ambiguity_remains_visible_and_unexecuted(tmp_path: Path) -> None:
    root, lights, _ = _source_tree(tmp_path, light_count=1, include_stack=False)
    second = root / "Target_sub/Light_2_Target_20260903-030000.fit"
    _write_raw(second, CAPTURED_AT + timedelta(hours=2))
    archive_root = tmp_path / "archive"

    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.reconstruction.observations[0].status is ObservationStatus.AMBIGUOUS
    assert result.plan.problems
    assert result.execution.files == result.tiffs == ()
    assert result.status is SeestarArchiveStatus.FAILED
    assert lights[0].exists() and second.exists()
    assert not archive_root.exists()


def test_empty_source_is_complete_without_creating_archive(tmp_path: Path) -> None:
    root = tmp_path / "My Works"
    root.mkdir()
    archive_root = tmp_path / "archive"

    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.discovery.items == ()
    assert result.reconstruction.observations == ()
    assert result.plan.observations == ()
    assert result.execution.files == result.tiffs == ()
    assert result.status is SeestarArchiveStatus.COMPLETE
    assert not archive_root.exists()


def test_malformed_fits_only_workflow_is_failed(tmp_path: Path) -> None:
    root = tmp_path / "My Works"
    root.mkdir()
    source = root / "broken.fit"
    source.write_text("not FITS")

    result = archive_seestar_session(root, archive_root=tmp_path / "archive")

    assert result.status is SeestarArchiveStatus.FAILED
    assert source.read_text() == "not FITS"


def test_forged_tiff_destination_escape_is_not_executed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    outside = tmp_path / "outside.tiff"
    real_plan = plan_seestar_archive

    def forge_tiff_destination(reconstruction, **kwargs):
        plan = real_plan(reconstruction, **kwargs)
        observation = plan.observations[0]
        forged_stack = replace(observation.stack, tiff_destination=outside)
        forged_observation = replace(observation, stack=forged_stack)
        return replace(plan, observations=(forged_observation,))

    monkeypatch.setattr(orchestration, "plan_seestar_archive", forge_tiff_destination)
    result = archive_seestar_session(root, archive_root=archive_root)

    assert result.execution.files[0].outcome is ArchiveFileOutcome.COPIED
    assert result.tiffs[0].outcome is ArchiveTiffOutcome.FAILED
    assert "escapes archive root" in (result.tiffs[0].diagnostic or "")
    assert not outside.exists()
    assert result.status is SeestarArchiveStatus.PARTIAL


def test_source_policies_are_passed_through_to_execution(tmp_path: Path) -> None:
    root, _, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)

    second = archive_seestar_session(
        root,
        archive_root=archive_root,
        collision_policy=CollisionPolicy.ERROR,
    )

    assert first.execution.action is SourceAction.COPY
    assert first.execution.collision_policy is CollisionPolicy.SKIP_IDENTICAL
    assert second.execution.collision_policy is CollisionPolicy.ERROR
    assert second.execution.files[0].outcome is ArchiveFileOutcome.COLLISION
    assert second.tiffs == ()


def test_telescope_hierarchy_preserves_copy_collision_and_source_safety(tmp_path: Path) -> None:
    root, lights, _ = _source_tree(tmp_path, include_stack=False)
    archive_root = tmp_path / "archive"
    hierarchy = "{target}/{telescope}"
    first = archive_seestar_session(root, archive_root=archive_root, hierarchy_template=hierarchy)
    destination = first.execution.files[0].destination_path
    archived_before = destination.read_bytes()
    with fits.open(lights[0], mode="update") as hdus:
        hdus[0].data[0, 0] += 1
    source_after = lights[0].read_bytes()

    second = archive_seestar_session(root, archive_root=archive_root, hierarchy_template=hierarchy)

    assert second.status is SeestarArchiveStatus.FAILED
    assert second.plan.observations[0].observation_name == "observation_01"
    assert second.execution.files[0].outcome is ArchiveFileOutcome.COLLISION
    assert destination.read_bytes() == archived_before
    assert lights[0].read_bytes() == source_after
    assert len(tuple(archive_root.rglob("observation_*"))) == 1


def test_target_free_collision_preserves_complete_existing_root_index(tmp_path: Path) -> None:
    archive_root = tmp_path / "archive"
    hierarchy = "{location}/{telescope}"
    first_root, _, _ = _source_tree(tmp_path / "first", include_stack=False)
    second_root, second_lights, _ = _source_tree(tmp_path / "second", include_stack=False)
    _set_device(first_root, "S50_00000001")
    _set_device(second_root, "S50_00000002")
    for path in first_root.rglob("*.fit"):
        with fits.open(path, mode="update") as hdus:
            hdus[0].header["OBJECT"] = "First Target"
    for path in second_root.rglob("*.fit"):
        with fits.open(path, mode="update") as hdus:
            hdus[0].header["OBJECT"] = "Second Target"

    first = archive_seestar_session(
        first_root,
        archive_root=archive_root,
        hierarchy_template=hierarchy,
        explicit_location="Home",
    )
    second = archive_seestar_session(
        second_root,
        archive_root=archive_root,
        hierarchy_template=hierarchy,
        explicit_location="Home",
    )
    assert first.status is SeestarArchiveStatus.COMPLETE
    assert second.status is SeestarArchiveStatus.COMPLETE
    index_path = archive_root / "Home/INDEX.md"
    index_before = index_path.read_bytes()
    assert b"First Target" in index_before
    assert b"Second Target" in index_before
    archived_destination = second.execution.files[0].destination_path
    archived_before = archived_destination.read_bytes()
    with fits.open(second_lights[0], mode="update") as hdus:
        hdus[0].data[0, 0] += 1
    source_after = second_lights[0].read_bytes()

    collided = archive_seestar_session(
        second_root,
        archive_root=archive_root,
        hierarchy_template=hierarchy,
        explicit_location="Home",
    )

    assert collided.status is SeestarArchiveStatus.FAILED
    assert collided.execution.files[0].outcome is ArchiveFileOutcome.COLLISION
    assert collided.indexes[0].outcome is ArchiveIndexOutcome.FAILED
    assert collided.indexes[0].diagnostic is not None
    assert "Home/S50_00000002/observation_01" in collided.indexes[0].diagnostic
    assert "collision" in collided.indexes[0].diagnostic
    assert b"First Target" in index_path.read_bytes()
    assert "## Observations not indexed" in index_path.read_text()
    assert archived_destination.read_bytes() == archived_before
    assert second_lights[0].read_bytes() == source_after


def _reconstruction_with_conflict_and_valid_observation(root: Path):
    discovery = discover_seestar_inputs(root)
    reconstruction = reconstruct_seestar_observations(discovery)
    valid = reconstruction.observations[0]
    assert valid.stack is not None
    assert valid.stack.fits_inspection is not None
    conflicting_stack = replace(
        valid.stack,
        fits_inspection=replace(
            valid.stack.fits_inspection,
            telescope="S50 Pro_87654321",
        ),
    )
    conflicting = replace(valid, stack=conflicting_stack)
    return ObservationReconstructionResult(
        observations=(conflicting, valid),
        excluded_items=reconstruction.excluded_items,
    )


def test_integrity_conflict_skips_observation_continues_valid_work_and_returns_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    reconstruction = _reconstruction_with_conflict_and_valid_observation(root)
    monkeypatch.setattr(
        orchestration,
        "reconstruct_seestar_observations",
        lambda _discovery: reconstruction,
    )
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--non-interactive"])

    assert status == 1
    archived_fits = tuple(archive_root.rglob("*.fit"))
    assert len(archived_fits) == 2
    assert tuple(archive_root.rglob("observation_*")) == (
        archive_root / "Target/unknown/20260903/observation_01",
    )
    assert tuple(archive_root.rglob("INDEX.md")) == (archive_root / "Target/INDEX.md",)
    captured = capsys.readouterr()
    assert "Archive partial" in captured.out
    assert "observation skipped" in captured.err
    assert "S50_12345678" in captured.err
    assert "S50_Pro_87654321" in captured.err


def test_dry_run_integrity_conflict_reports_exit_one_without_mutation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, lights, stack = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    sources = (*lights, stack)
    before = {path: (_fingerprint(path), path.stat().st_mtime_ns) for path in sources}
    reconstruction = _reconstruction_with_conflict_and_valid_observation(root)
    monkeypatch.setattr(
        orchestration,
        "reconstruct_seestar_observations",
        lambda _discovery: reconstruction,
    )
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(["archive", str(root), str(archive_root), "--dry-run", "--non-interactive"])

    assert status == 1
    assert not archive_root.exists()
    assert {path: (_fingerprint(path), path.stat().st_mtime_ns) for path in sources} == before
    captured = capsys.readouterr()
    assert "Summary: 1 observations" in captured.out
    assert "Warnings: 1 total (0 observation metadata, 1 planning, 0 discovery)" in captured.out
    assert "observation skipped" in captured.err
    assert "S50_12345678" in captured.err
    assert "S50_Pro_87654321" in captured.err


def _set_device(root: Path, telescope: str | None) -> None:
    for path in root.rglob("*.fit"):
        with fits.open(path, mode="update") as hdus:
            if telescope is None:
                hdus[0].header.pop("TELESCOP", None)
            else:
                hdus[0].header["TELESCOP"] = telescope


def _tree_fingerprint(root: Path):
    return {
        path.relative_to(root): (
            path.stat().st_mtime_ns,
            hashlib.sha256(path.read_bytes()).digest(),
        )
        for path in root.rglob("*")
        if path.is_file()
    }


def _remove_object_metadata(root: Path) -> None:
    for path in root.rglob("*.fit"):
        with fits.open(path, mode="update") as hdus:
            hdus[0].header.pop("OBJECT", None)


def test_target_free_incremental_archive_recovers_historical_target_from_index(
    tmp_path: Path,
) -> None:
    archive_root = tmp_path / "archive"
    hierarchy = "{location}/{telescope}"
    historical, _, _ = _source_tree(tmp_path / "historical")
    _set_device(historical, "S50_00000001")
    _remove_object_metadata(historical)
    historical_sources = _tree_fingerprint(historical)
    first = archive_seestar_session(
        historical,
        archive_root=archive_root,
        hierarchy_template=hierarchy,
        explicit_location="Home",
    )
    assert first.status is SeestarArchiveStatus.COMPLETE

    incoming, _, _ = _source_tree(tmp_path / "incoming")
    _set_device(incoming, "S50_00000002")
    for path in incoming.rglob("*.fit"):
        with fits.open(path, mode="update") as hdus:
            hdus[0].header["OBJECT"] = "Current Target"
    incoming_sources = _tree_fingerprint(incoming)
    second = archive_seestar_session(
        incoming,
        archive_root=archive_root,
        hierarchy_template=hierarchy,
        explicit_location="Home",
    )

    assert second.status is SeestarArchiveStatus.COMPLETE
    content = (archive_root / "Home/INDEX.md").read_text()
    assert content.count("- Target: Target") == 1
    assert content.count("- Target: Current Target") == 1
    assert "- Archive path: Home/S50_00000001/observation_01" in content
    assert "- Archive path: Home/S50_00000002/observation_01" in content
    assert _tree_fingerprint(historical) == historical_sources
    assert _tree_fingerprint(incoming) == incoming_sources


def test_target_free_recovery_failure_preserves_index_and_returns_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    archive_root = tmp_path / "archive"
    hierarchy = "{location}/{telescope}"
    historical, _, _ = _source_tree(tmp_path / "historical")
    _set_device(historical, "S50_00000001")
    _remove_object_metadata(historical)
    first = archive_seestar_session(
        historical,
        archive_root=archive_root,
        hierarchy_template=hierarchy,
        explicit_location="Home",
    )
    assert first.status is SeestarArchiveStatus.COMPLETE
    index_path = archive_root / "Home/INDEX.md"
    assert "- Archive path: Home/S50_00000001/observation_01" in index_path.read_text()

    malformed = b"# Archive\n\n### Observation 01\n\n- Target: Target\n"
    index_path.write_bytes(malformed)
    archived_before = {path: _fingerprint(path) for path in archive_root.rglob("*.fit")}
    incoming, incoming_lights, incoming_stack = _source_tree(tmp_path / "incoming")
    _set_device(incoming, "S50_00000002")
    sources = (*incoming_lights, incoming_stack)
    source_before = {path: _fingerprint(path) for path in sources}
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: ArchiveConfig())

    status = cli.main(
        [
            "archive",
            str(incoming),
            str(archive_root),
            "--hierarchy",
            hierarchy,
            "--location",
            "Home",
            "--non-interactive",
        ]
    )

    assert status == 1
    assert "## Observations not indexed" in index_path.read_text()
    assert {path: _fingerprint(path) for path in archived_before} == archived_before
    assert {path: _fingerprint(path) for path in sources} == source_before
    assert len(tuple(archive_root.rglob("*.fit"))) == 4
    captured = capsys.readouterr()
    assert "Archive partial" in captured.out
    assert "Index failed" in captured.err
    assert "Home/S50_00000001/observation_01" in captured.err
    assert "malformed" in captured.err


@pytest.mark.parametrize(
    "devices",
    [
        ("S50_99643794", "S50_b90071df"),
        ("S50_b90071df", "S50_99643794"),
    ],
)
@pytest.mark.parametrize(
    "hierarchy",
    [
        "{target}/{location}/{session_end_date}",
        "{location}/{session_end_date}/{target}",
    ],
)
def test_sequential_devices_with_shared_names_and_reruns(
    tmp_path: Path,
    devices: tuple[str, str],
    hierarchy: str,
) -> None:
    archive_root = tmp_path / "archive"
    sources = []
    for n, device in enumerate(devices):
        root, _, _ = _source_tree(tmp_path / str(n), light_count=15)
        _set_device(root, device)
        sources.append(root)
    original = [_tree_fingerprint(root) for root in sources]
    kwargs = dict(archive_root=archive_root, hierarchy_template=hierarchy)
    first = archive_seestar_session(sources[0], **kwargs)
    before = _tree_fingerprint(archive_root)
    dry = orchestration.prepare_seestar_archive(sources[1], **kwargs)
    assert _tree_fingerprint(archive_root) == before
    second = archive_seestar_session(sources[1], **kwargs)
    assert dry.plan == second.plan
    for n, result in enumerate((first, second), start=1):
        assert result.status is SeestarArchiveStatus.COMPLETE
        observation = result.plan.observations[0]
        assert observation.observation_name == f"observation_{n:02}"
        assert len(observation.lights) == 15
        assert all(item.outcome is ArchiveFileOutcome.COPIED for item in result.execution.files)
        for item in result.execution.files:
            assert item.source_path.read_bytes() == item.destination_path.read_bytes()
            assert fits.getheader(item.destination_path)["TELESCOP"] == devices[n - 1]
        assert observation.stack.fits_destination.parent == observation.seestar_stacked_directory
        assert observation.stack.tiff_destination.is_file()
        assert observation.stack.tiff_destination.parent == observation.seestar_stacked_directory
    assert (
        first.plan.observations[0].hierarchy_directory
        == second.plan.observations[0].hierarchy_directory
    )
    index = second.indexes[0].index_path
    content = index.read_bytes()
    for n, root in enumerate(sources, start=1):
        repeated = archive_seestar_session(root, **kwargs)
        assert repeated.plan.observations[0].observation_name == f"observation_{n:02}"
        assert all(
            item.outcome is ArchiveFileOutcome.SKIPPED_IDENTICAL
            for item in repeated.execution.files
        )
        assert index.read_bytes() == content
    assert len(list(archive_root.rglob("observation_*"))) == 2
    for device in devices:
        assert content.count(f"- Telescope: {device}".encode()) == 1
    assert content.count(b"- Light subs: 15") == 2
    index.unlink()
    regenerated = indexing.generate_archive_indexes(second.plan, second.execution)
    assert regenerated[0].outcome is ArchiveIndexOutcome.CREATED
    assert index.read_bytes() == content
    assert [_tree_fingerprint(root) for root in sources] == original


def test_telescope_hierarchy_reconciles_each_device_directory_independently(
    tmp_path: Path,
) -> None:
    archive_root = tmp_path / "archive"
    hierarchy = "{target}/{telescope}/{location}/{session_end_date}"
    sources = []
    for number, device in enumerate(("S50_99643794", "S50_b90071df")):
        root, _, _ = _source_tree(tmp_path / str(number))
        _set_device(root, device)
        sources.append(root)

    first = archive_seestar_session(
        sources[0], archive_root=archive_root, hierarchy_template=hierarchy
    )
    second = archive_seestar_session(
        sources[1], archive_root=archive_root, hierarchy_template=hierarchy
    )

    assert first.plan.observations[0].observation_name == "observation_01"
    assert second.plan.observations[0].observation_name == "observation_01"
    assert first.plan.observations[0].hierarchy_directory != (
        second.plan.observations[0].hierarchy_directory
    )
    for source, expected in zip(sources, (first, second), strict=True):
        repeated = archive_seestar_session(
            source, archive_root=archive_root, hierarchy_template=hierarchy
        )
        assert repeated.plan.observations[0].observation_directory == (
            expected.plan.observations[0].observation_directory
        )
        assert all(
            item.outcome is ArchiveFileOutcome.SKIPPED_IDENTICAL
            for item in repeated.execution.files
        )
    assert len(tuple(archive_root.rglob("observation_*"))) == 2


@pytest.mark.parametrize(
    ("archived", "incoming"),
    [
        ("S50_99643794", "S50_99643794"),
        (" s50_99643794 ", "S50_99643794"),
        ("Seestar S50", "S50_99643794"),
        (None, "S50_99643794"),
        ("S50_99643794", None),
        ("S50_99643794", "Seestar S50"),
        ("other", "S50_99643794"),
        (None, "Seestar S50"),
    ],
)
def test_sequential_noncontradictory_device_evidence_reuses_filename_match(
    tmp_path: Path,
    archived: str | None,
    incoming: str | None,
) -> None:
    root, _, _ = _source_tree(tmp_path / "first")
    other, _, _ = _source_tree(tmp_path / "second")
    _set_device(root, archived)
    _set_device(other, incoming)
    archive_root = tmp_path / "archive"
    archive_seestar_session(root, archive_root=archive_root)
    prepared = orchestration.prepare_seestar_archive(other, archive_root=archive_root)
    assert prepared.plan.observations[0].observation_name == "observation_01"


@pytest.mark.parametrize("problem", ["generic-first", "mixed", "corrupt"])
def test_sequential_reconciliation_checks_all_archived_fits(tmp_path: Path, problem: str) -> None:
    root, _, _ = _source_tree(tmp_path / "first")
    other, _, _ = _source_tree(tmp_path / "second")
    _set_device(root, "S50_99643794")
    _set_device(other, "S50_b90071df" if problem == "generic-first" else "S50_99643794")
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    directory = first.plan.observations[0].lights_directory
    extra = directory / "A_extra.fit"
    if problem == "corrupt":
        extra.write_bytes(b"not FITS")
    else:
        _write_raw(extra)
        with fits.open(extra, mode="update") as hdus:
            hdus[0].header["TELESCOP"] = (
                "Seestar S50" if problem == "generic-first" else "S50_b90071df"
            )
    before = _tree_fingerprint(archive_root)
    prepared = orchestration.prepare_seestar_archive(other, archive_root=archive_root)
    assert prepared.plan.observations[0].observation_name == "observation_02"
    assert _tree_fingerprint(archive_root) == before


@pytest.mark.parametrize("dimension", ["target", "location", "night"])
def test_sequential_reconciliation_stays_within_hierarchy_scope(
    tmp_path: Path, dimension: str
) -> None:
    root, _, _ = _source_tree(tmp_path / "first")
    other, _, _ = _source_tree(tmp_path / "second")
    archive_root = tmp_path / "archive"
    first = archive_seestar_session(root, archive_root=archive_root)
    kwargs = {}
    if dimension == "location":
        kwargs["explicit_location"] = "Another site"
    else:
        for path in other.rglob("*.fit"):
            with fits.open(path, mode="update") as hdus:
                if dimension == "target":
                    hdus[0].header["OBJECT"] = "Other target"
                else:
                    time = datetime.fromisoformat(hdus[0].header["DATE-OBS"])
                    hdus[0].header["DATE-OBS"] = (time + timedelta(days=1)).isoformat()
    second = orchestration.prepare_seestar_archive(other, archive_root=archive_root, **kwargs)
    assert second.plan.observations[0].observation_name == "observation_01"
    assert (
        second.plan.observations[0].hierarchy_directory
        != first.plan.observations[0].hierarchy_directory
    )


@pytest.mark.parametrize("archived_device", ["Seestar S50", "S50_b90071df"])
def test_reconciliation_reserves_selections_across_incoming_observations(
    tmp_path: Path,
    archived_device: str,
) -> None:
    archive_root = tmp_path / "archive"
    history, _, _ = _source_tree(tmp_path / "history")
    _set_device(history, archived_device)
    archive_seestar_session(history, archive_root=archive_root)
    observations = []
    for n, device in enumerate(("S50_99643794", "S50_b90071df"), start=1):
        root, _, _ = _source_tree(tmp_path / str(n))
        _set_device(root, device)
        plan = _planned(root, archive_root)
        observations.append(
            orchestration._rename_planned_observation(plan.observations[0], f"observation_{n:02}")
        )
    combined = replace(plan, observations=tuple(observations))
    reconciled = orchestration._reconcile_incremental_observations(combined)
    names = [observation.observation_name for observation in reconciled.observations]
    assert names == (
        ["observation_01", "observation_02"]
        if archived_device == "Seestar S50"
        else ["observation_02", "observation_01"]
    )
    assert (
        len(
            {
                item.fits_destination
                for observation in reconciled.observations
                for item in (*observation.lights, observation.stack)
            }
        )
        == 4
    )


def test_reconciliation_collects_incoming_identity_after_generic_metadata(tmp_path: Path) -> None:
    history, _, _ = _source_tree(tmp_path / "history")
    _set_device(history, "S50_99643794")
    incoming, lights, _ = _source_tree(tmp_path / "incoming", light_count=2)
    _set_device(incoming, "S50_b90071df")
    with fits.open(lights[0], mode="update") as hdus:
        hdus[0].header["TELESCOP"] = "Seestar S50"
    archive_root = tmp_path / "archive"
    archive_seestar_session(history, archive_root=archive_root)
    prepared = orchestration.prepare_seestar_archive(incoming, archive_root=archive_root)
    assert prepared.plan.observations[0].metadata.telescope == "Seestar S50"
    assert prepared.plan.observations[0].observation_name == "observation_02"


def test_unreadable_archived_metadata_does_not_authorise_filename_reuse(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    archive_seestar_session(root, archive_root=archive_root)
    monkeypatch.setattr(
        orchestration, "inspect_fits", Mock(side_effect=PermissionError("unreadable"))
    )
    prepared = orchestration.prepare_seestar_archive(root, archive_root=archive_root)
    assert prepared.plan.observations[0].observation_name == "observation_02"


def test_historical_lights_directory_does_not_authorise_filename_reuse(tmp_path: Path) -> None:
    root, lights, _ = _source_tree(tmp_path)
    archive_root = tmp_path / "archive"
    historical = archive_root / "Target/unknown/20260903/observation_01/lights"
    historical.mkdir(parents=True)
    shutil.copyfile(lights[0], historical / lights[0].name)

    prepared = orchestration.prepare_seestar_archive(root, archive_root=archive_root)

    assert prepared.plan.observations[0].observation_name == "observation_01"
    assert prepared.plan.observations[0].lights_directory == (
        archive_root / "Target/unknown/20260903/observation_01/fits_images/lights"
    )


@pytest.mark.parametrize("reject_saved", [False, True])
def test_interactive_location_preserves_sequential_device_reconciliation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reject_saved: bool,
) -> None:
    archive_root = tmp_path / "archive"
    first, _, _ = _source_tree(tmp_path / "A", light_count=15)
    second, _, _ = _source_tree(tmp_path / "B", light_count=15)
    _set_device(first, "S50_99643794")
    _set_device(second, "S50_b90071df")
    config = ArchiveConfig(
        saved_locations=(SavedLocation("Other site", 51.4, -0.7, 100),) if reject_saved else ()
    )
    monkeypatch.setattr(cli, "load_archive_config", lambda path=None: config)
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    assert cli.main(["archive", str(first), str(archive_root), "--location", "Bracknell"]) == 0
    capsys.readouterr()
    args = ["archive", str(second), str(archive_root)]
    before = _tree_fingerprint(archive_root)
    assert cli.main([*args, "--location", "Bracknell", "--dry-run"]) == 0
    explicit = capsys.readouterr().out

    def interactive(*options, expected_status=0):
        answers = ["n", "Bracknell"] if reject_saved else ["Bracknell"]
        prompt = Mock(side_effect=answers)
        monkeypatch.setattr("builtins.input", prompt)
        assert cli.main([*args, *options]) == expected_status
        assert prompt.call_count == len(answers)
        return capsys.readouterr().out

    dry = interactive("--dry-run")
    assert dry == explicit
    assert "Observation observation_02" in dry
    assert _tree_fingerprint(archive_root) == before
    output = interactive()
    assert "16 copied" in output
    assert "0 original failures" in output
    hierarchy = archive_root / "Target/Bracknell/20260903"
    for number, device, source in ((1, "S50_99643794", first), (2, "S50_b90071df", second)):
        observation = hierarchy / f"observation_{number:02}"
        files = tuple(observation.rglob("*.fit"))
        assert len(files) == 16
        assert {fits.getheader(path)["TELESCOP"] for path in files} == {device}
        originals = {path.name: path.read_bytes() for path in source.rglob("*.fit")}
        assert {path.name: path.read_bytes() for path in files} == originals
        assert len(tuple(observation.rglob("*.tiff"))) == 1
    before_repeat = _tree_fingerprint(archive_root)
    # Existing stack TIFFs are preserved and reported as partial on reruns.
    repeated = interactive(expected_status=1)
    assert "16 skipped identical" in repeated
    assert "0 original failures" in repeated
    assert not (hierarchy / "observation_03").exists()
    assert _tree_fingerprint(archive_root) == before_repeat
