"""Standalone rebuilding contracts using synthetic archives only."""

from itertools import permutations
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

from seestar_toolkit.archive import ArchiveConfig, SavedLocation, indexing, rebuild_archive_indexes

TOKENS = ("target", "location", "session_end_date", "telescope")
ORDERS = tuple(p for n in range(1, 5) for p in permutations(TOKENS, n))
VALUES = dict(zip(TOKENS, ("M 42", "Home", "20260104", "S50_B90071DF"), strict=True))


def observation(root, tokens=TOKENS[:3], number="01", layout="current", **headers):
    directory = root.joinpath(*(VALUES[t] for t in tokens), f"observation_{number}")
    subdirectory = {
        "current": "fits_images/lights",
        "historical": "lights",
        "stack": "seestar_stacked",
    }[layout]
    path = directory / subdirectory / ("Stacked_12_M42.fit" if layout == "stack" else "Light.fit")
    path.parent.mkdir(parents=True, exist_ok=True)
    header = fits.Header(
        {
            "OBJECT": "M 42",
            "TELESCOP": "S50_b90071df",
            "DATE-OBS": "2026-01-03T23:00:00",
            "EXPTIME": 10,
            "SITELAT": 10.0,
            "SITELONG": 20.0,
            "EQMODE": 1,
        }
    )
    for key, value in headers.items():
        if value is None:
            header.remove(key, ignore_missing=True)
        else:
            header[key] = value
    fits.PrimaryHDU(np.zeros((4, 4), dtype=np.uint16), header).writeto(path)
    return directory


def hierarchy(tokens):
    return "/".join("{" + t + "}" for t in tokens)


@pytest.mark.parametrize("tokens", ORDERS)
def test_every_hierarchy_is_identified_and_rebuilt(tmp_path, tokens):
    directory = observation(tmp_path, tokens)
    result = rebuild_archive_indexes(tmp_path)
    assert not result.failures
    assert result.hierarchy_template == hierarchy(tokens)
    assert result.observations_discovered == result.observations_indexed == 1
    index = tmp_path / VALUES[tokens[0]] / "INDEX.md"
    assert index.exists()
    before = index.stat().st_mtime_ns
    again = rebuild_archive_indexes(tmp_path)
    assert not again.failures
    assert again.indexes[0].outcome.name == "UNCHANGED"
    assert index.stat().st_mtime_ns == before
    assert directory.exists()


@pytest.mark.parametrize("layout", ["current", "historical", "stack"])
@pytest.mark.parametrize("policy,date", [("start", "20260103"), ("end", "20260104")])
def test_layouts_and_both_date_policies(tmp_path, layout, policy, date):
    directory = observation(tmp_path, layout=layout)
    directory.parent.rename(directory.parent.with_name(date))
    result = rebuild_archive_indexes(tmp_path, config=ArchiveConfig(observation_date_policy=policy))
    assert not result.failures
    assert result.observations_indexed == 1


def test_ambiguity_and_invalid_override_never_write(tmp_path):
    observation(tmp_path, ("target",), OBJECT=None, TELESCOP=None, **{"DATE-OBS": None})
    old = tmp_path / "INDEX.md"
    old.write_text("old")
    assert rebuild_archive_indexes(tmp_path).failures
    assert rebuild_archive_indexes(tmp_path, hierarchy_template="{telescope}").failures
    assert old.read_text() == "old"
    result = rebuild_archive_indexes(tmp_path, hierarchy_template="{target}")
    assert not result.failures
    assert not old.exists()


def test_revision4_empty_conforming_scopes_and_nonconforming_scopes(tmp_path):
    observation(tmp_path)
    empty = [tmp_path / name / "Home/20260104/INDEX.md" for name in ("M 31", "Personal")]
    empty += [tmp_path / "Empty/INDEX.md", tmp_path / "INDEX.md"]
    for path in empty:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("manual")
    protected = tmp_path / "Personal/Home/not-a-date/INDEX.md"
    protected.parent.mkdir(parents=True)
    protected.write_text("unrelated")
    result = rebuild_archive_indexes(tmp_path)
    assert not result.failures
    assert set(result.removed_indexes) == set(empty)
    assert all(not p.exists() and p.parent.is_dir() for p in empty)
    assert protected.read_text() == "unrelated"
    assert (tmp_path / "M 42/INDEX.md").exists()
    assert not (tmp_path / "Personal/INDEX.md").exists()


def test_empty_recognised_archive_requires_explicit_valid_hierarchy(tmp_path):
    path = tmp_path / "Personal/Home/20260104/INDEX.md"
    path.parent.mkdir(parents=True)
    path.write_text("old")
    (tmp_path / "INDEX.md").write_text("root")
    assert rebuild_archive_indexes(tmp_path).failures
    result = rebuild_archive_indexes(tmp_path, hierarchy_template=hierarchy(TOKENS[:3]))
    assert not result.failures
    assert result.observations_discovered == 0
    assert not path.exists()
    assert not (tmp_path / "INDEX.md").exists()


def test_current_config_only_changes_omitted_metadata_and_preserves_number_gaps(tmp_path):
    observation(tmp_path, ("target",), number="01")
    observation(tmp_path, ("target",), number="07", layout="stack")
    config = ArchiveConfig(
        hierarchy="{telescope}",
        observation_date_policy="start",
        saved_locations=(SavedLocation("New Home", 10, 20, 10),),
    )
    result = rebuild_archive_indexes(tmp_path, config=config)
    assert not result.failures
    content = (tmp_path / "M 42/INDEX.md").read_text()
    assert "## New Home — 2026-01-03" in content
    assert "Observation 01" in content and "Observation 07" in content
    assert "Observation 02" not in content
    assert result.observations_indexed == 2


def test_existing_hierarchy_metadata_overrides_current_config(tmp_path):
    observation(tmp_path)
    config = ArchiveConfig(
        observation_date_policy="start", saved_locations=(SavedLocation("New Home", 10, 20, 10),)
    )
    result = rebuild_archive_indexes(tmp_path, config=config)
    assert not result.failures
    assert "## Home — 2026-01-04" in (tmp_path / "M 42/INDEX.md").read_text()


@pytest.mark.parametrize("old_location", ["root", "nested", "correct"])
def test_historical_target_recovered_before_replacement_and_removal(tmp_path, old_location):
    directory = observation(tmp_path, ("location", "session_end_date"), OBJECT=None)
    index = {
        "root": tmp_path / "INDEX.md",
        "nested": directory.parent / "INDEX.md",
        "correct": tmp_path / "Home/INDEX.md",
    }[old_location]
    index.write_text(
        "# Old\n\n### Observation 01\n\n- Target: Historical Target\n"
        f"- Archive path: {directory.relative_to(tmp_path).as_posix()}\n"
    )
    result = rebuild_archive_indexes(tmp_path, hierarchy_template="{location}/{session_end_date}")
    assert not result.failures
    assert "- Target: Historical Target" in (tmp_path / "Home/INDEX.md").read_text()
    if old_location != "correct":
        assert not index.exists()


def test_literal_unknown_target_is_usable_without_historical_index(tmp_path):
    observation(tmp_path, ("telescope",), OBJECT="Unknown")
    result = rebuild_archive_indexes(tmp_path)
    assert not result.failures
    assert "- Target: Unknown" in (tmp_path / VALUES["telescope"] / "INDEX.md").read_text()


def test_historical_and_modern_stack_metadata_coexist(tmp_path):
    old = observation(tmp_path, ("target",), layout="stack", TELESCOP="Seestar S50", EQMODE=None)
    stack = old / "seestar_stacked/Stacked_12_M42.fit"
    stack.rename(stack.with_name("Stacked_M42.fit"))
    observation(tmp_path, ("target",), number="05", layout="stack")
    result = rebuild_archive_indexes(
        tmp_path, config=ArchiveConfig(saved_locations=(SavedLocation("Configured", 10, 20, 5),))
    )
    assert not result.failures
    content = (tmp_path / "M 42/INDEX.md").read_text()
    assert "Seestar S50" in content and "S50_b90071df" in content
    assert "- Capture mode: unknown" in content and "- Capture mode: Equatorial" in content
    assert "- Seestar stack count: unknown" in content and "- Seestar stack count: 12" in content
    assert "Configured" in content
    assert not (tmp_path / "unidentified").exists()


def test_empty_and_damaged_observations_are_reported_without_regrouping(tmp_path):
    observation(tmp_path)
    bad = observation(tmp_path, number="03")
    (bad / "fits_images/lights/Light.fit").write_bytes(b"damaged")
    empty = bad.with_name("observation_09")
    empty.mkdir()
    result = rebuild_archive_indexes(tmp_path)
    assert result.observations_discovered == 3
    assert result.observations_indexed == 1
    assert result.observations_not_indexed == 2
    content = (tmp_path / "M 42/INDEX.md").read_text()
    assert "## Observations not indexed" in content
    assert "observation\\_03" in content and "observation\\_09" in content
    assert bad.exists() and empty.exists()


def test_failed_publication_preserves_dependencies_and_continues_independent_index(
    tmp_path, monkeypatch
):
    directory = observation(tmp_path)
    other = observation(tmp_path / "incoming", number="02", OBJECT="Good")
    other.parent.parent.parent.rename(tmp_path / "Good")
    (tmp_path / "incoming").rmdir()
    for path in (tmp_path / "INDEX.md", tmp_path / "M 42/INDEX.md", directory.parent / "INDEX.md"):
        path.write_text("old")
    real_replace = indexing.os.replace

    def fail_one(source, destination):
        if destination == tmp_path / "M 42/INDEX.md":
            raise OSError("injected publication failure")
        real_replace(source, destination)

    monkeypatch.setattr(indexing.os, "replace", fail_one)
    result = rebuild_archive_indexes(tmp_path, hierarchy_template=hierarchy(TOKENS[:3]))
    assert result.failures
    assert (tmp_path / "M 42/INDEX.md").read_text() == "old"
    assert (tmp_path / "INDEX.md").read_text() == "old"
    assert (directory.parent / "INDEX.md").read_text() == "old"
    assert not list(tmp_path.rglob(".INDEX.md.*.tmp"))
    assert (tmp_path / "Good/INDEX.md").is_file()


@pytest.mark.parametrize("failure_at", ["hierarchy", "observation"])
def test_incomplete_discovery_preserves_affected_and_root_indexes(
    tmp_path, monkeypatch, failure_at
):
    directory = observation(tmp_path)
    other = observation(tmp_path / "incoming", OBJECT="Good")
    other.parent.parent.parent.rename(tmp_path / "Good")
    (tmp_path / "incoming").rmdir()
    paths = [tmp_path / "INDEX.md", tmp_path / "M 42/INDEX.md", directory.parent / "INDEX.md"]
    for path in paths:
        path.write_text("preserve")
    blocked = directory.parent if failure_at == "hierarchy" else directory / "fits_images/lights"
    real_iterdir = Path.iterdir

    def fail_listing(self):
        if self == blocked:
            raise PermissionError("injected discovery failure")
        return real_iterdir(self)

    monkeypatch.setattr(Path, "iterdir", fail_listing)
    result = rebuild_archive_indexes(tmp_path)
    assert result.failures
    assert any("discovery" in failure.reason.casefold() for failure in result.failures)
    assert all(path.read_text() == "preserve" for path in paths)
    assert (tmp_path / "Good/INDEX.md").is_file()


def test_removal_failure_continues_independent_cleanup(tmp_path, monkeypatch):
    observation(tmp_path)
    paths = [tmp_path / name / "Home/20260104/INDEX.md" for name in ("M 31", "Personal")]
    for path in paths:
        path.parent.mkdir(parents=True)
        path.write_text("old")
    real_unlink = Path.unlink

    def fail_one(self, *args, **kwargs):
        if self == paths[0]:
            raise PermissionError("injected removal failure")
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_one)
    result = rebuild_archive_indexes(tmp_path)
    assert result.failures
    assert paths[0].read_text() == "old"
    assert not paths[1].exists()
    assert (tmp_path / "M 42/INDEX.md").exists()


def test_links_are_ignored_and_non_index_content_is_unchanged(tmp_path):
    root = tmp_path / "archive"
    directory = observation(root)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "INDEX.md").write_text("outside")
    (root / "Linked").symlink_to(outside, target_is_directory=True)
    (directory / "linked.fit").symlink_to(outside / "INDEX.md")
    (root / "INDEX.md").symlink_to(outside / "INDEX.md")
    for path in [
        root / "MASTER_INDEX.md",
        directory / "notes.txt",
        directory / "tiff_images/lights/image.tiff",
        directory / "personal/INDEX.md",
    ]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"unchanged")
    before = {
        p: (p.read_bytes(), p.stat().st_mtime_ns)
        for p in root.rglob("*")
        if p.is_file() and not p.is_symlink()
    }
    result = rebuild_archive_indexes(root)
    assert not result.failures
    assert (root / "INDEX.md").is_symlink()
    assert (outside / "INDEX.md").read_text() == "outside"
    assert all((p.read_bytes(), p.stat().st_mtime_ns) == value for p, value in before.items())
    assert rebuild_archive_indexes(root / "Linked").failures
    assert rebuild_archive_indexes(root / ".." / "archive").failures


def test_correct_destination_symlink_is_not_replaced_or_used_for_recovery(tmp_path):
    root = tmp_path / "archive"
    observation(root)
    outside = tmp_path / "outside.md"
    outside.write_text("outside")
    (root / "M 42/INDEX.md").symlink_to(outside)
    (root / "INDEX.md").write_text("legacy")
    result = rebuild_archive_indexes(root)
    assert result.failures
    assert (root / "M 42/INDEX.md").is_symlink()
    assert (root / "INDEX.md").read_text() == "legacy"
    assert outside.read_text() == "outside"


@pytest.mark.parametrize(
    "template", ["", "{target}/{target}", "../{target}", "{unknown}", "{location}/{telescope}"]
)
def test_invalid_explicit_hierarchies_preserve_all_indexes(tmp_path, template):
    observation(tmp_path)
    path = tmp_path / "INDEX.md"
    path.write_text("legacy")
    result = rebuild_archive_indexes(tmp_path, hierarchy_template=template)
    assert result.failures
    assert path.read_text() == "legacy"
    assert not (tmp_path / "M 42/INDEX.md").exists()


def test_stack_selection_and_light_precedence_are_preserved(tmp_path):
    directory = observation(tmp_path, ("location",), OBJECT="Z Light Target")
    stack = directory / "seestar_stacked/Stacked_2.fit"
    stack.parent.mkdir()
    fits.PrimaryHDU(
        np.zeros((4, 4), dtype=np.uint16), fits.Header({"OBJECT": "A Stack Target"})
    ).writeto(stack)
    result = rebuild_archive_indexes(tmp_path, hierarchy_template="{location}")
    assert not result.failures
    content = (tmp_path / "Home/INDEX.md").read_text()
    assert "- Target: Z Light Target" in content
    assert "- Seestar stack: Stacked_2.fit" in content
    assert "- Light subs: 1" in content


def test_rebuilt_target_preserves_hierarchy_value_over_fits_metadata(tmp_path):
    observation(tmp_path, ("location", "target"))
    changed = observation(
        tmp_path, ("location", "target"), number="07", OBJECT="Changed FITS Target"
    )
    archived = changed.parent.with_name("Archived Target")
    archived.mkdir()
    changed.rename(archived / changed.name)

    result = rebuild_archive_indexes(tmp_path, hierarchy_template="{location}/{target}")

    assert not result.failures
    assert result.observations_indexed == 2
    content = (tmp_path / "Home/INDEX.md").read_text()
    assert "- Target: Archived Target\n" in content
    assert "- Archive path: Home/Archived Target/observation_07\n" in content
    assert "Changed FITS Target" not in content
    assert "- Target: M 42\n" in content


def test_nonconforming_observations_do_not_get_indexed_or_cleaned(tmp_path):
    observation(tmp_path)
    directory = observation(tmp_path / "extra")
    old = directory.parent / "INDEX.md"
    old.write_text("unrelated")
    result = rebuild_archive_indexes(tmp_path, hierarchy_template=hierarchy(TOKENS[:3]))
    assert not result.failures
    assert result.observations_discovered == 1
    assert old.read_text() == "unrelated"


def test_metadata_mismatch_is_never_treated_as_an_empty_scope(tmp_path):
    observation(tmp_path)
    directory = observation(tmp_path / "incoming", OBJECT="Different")
    directory.parent.parent.parent.rename(tmp_path / "Renamed")
    (tmp_path / "incoming").rmdir()
    old = tmp_path / "Renamed/Home/20260104/INDEX.md"
    old.write_text("previous")
    result = rebuild_archive_indexes(tmp_path)
    assert result.observations_discovered == 2
    assert (tmp_path / "Renamed/INDEX.md").is_file()
    assert not old.exists()


def test_manual_index_is_updated_missing_index_created_and_unchanged_left_alone(tmp_path):
    observation(tmp_path)
    index = tmp_path / "M 42/INDEX.md"
    index.write_text("manually created index")
    first = rebuild_archive_indexes(tmp_path)
    assert not first.failures and first.indexes[0].outcome.name == "UPDATED"
    assert first.indexes[0].published
    before = (index.read_bytes(), index.stat().st_mtime_ns)
    second = rebuild_archive_indexes(tmp_path)
    assert not second.failures and second.indexes[0].outcome.name == "UNCHANGED"
    assert (index.read_bytes(), index.stat().st_mtime_ns) == before
    index.unlink()
    third = rebuild_archive_indexes(tmp_path)
    assert not third.failures and third.indexes[0].outcome.name == "CREATED"
    assert index.read_bytes() == before[0]


@pytest.mark.parametrize("policy", ["start", "end"])
def test_identification_is_independent_of_configured_date_policy(tmp_path, policy):
    observation(tmp_path)
    result = rebuild_archive_indexes(tmp_path, config=ArchiveConfig(observation_date_policy=policy))
    assert not result.failures
    assert result.hierarchy_template == hierarchy(TOKENS[:3])


def test_empty_scopes_are_cleaned_even_with_nonconforming_observations(tmp_path):
    observation(tmp_path / "extra")
    empty = tmp_path / "Personal/Home/20260104/INDEX.md"
    empty.parent.mkdir(parents=True)
    empty.write_text("empty")
    unrelated = tmp_path / "extra/M 42/Home/20260104/INDEX.md"
    unrelated.write_text("unrelated")
    result = rebuild_archive_indexes(tmp_path, hierarchy_template=hierarchy(TOKENS[:3]))
    assert not result.failures
    assert not empty.exists() and empty.parent.is_dir()
    assert unrelated.read_text() == "unrelated"


def test_failed_metadata_is_not_mistaken_for_an_empty_index(tmp_path):
    directory = observation(tmp_path)
    (directory / "fits_images/lights/Light.fit").write_bytes(b"broken")
    index = tmp_path / "M 42/INDEX.md"
    index.write_text("old")
    result = rebuild_archive_indexes(tmp_path, hierarchy_template=hierarchy(TOKENS[:3]))
    assert result.failures and result.observations_discovered == 1
    assert result.observations_not_indexed == 1
    assert "## Observations not indexed" in index.read_text()
    assert index not in result.removed_indexes


def test_best_effort_historical_recovery_failure_is_isolated_without_sidecars(tmp_path):
    directory = observation(tmp_path, ("location",), OBJECT=None)
    observation(tmp_path, ("location",), number="03", OBJECT="Good")
    legacy = tmp_path / "INDEX.md"
    legacy.write_text(
        "# Old\n\n### Observation 01\n\n- Target: Historical\n"
        f"- Archive path: {directory.relative_to(tmp_path).as_posix()}\n"
    )
    (directory / "fits_images/lights/Light.fit").write_bytes(b"damaged")
    result = rebuild_archive_indexes(tmp_path, hierarchy_template="{location}")
    assert result.failures
    content = (tmp_path / "Home/INDEX.md").read_text()
    assert "- Target: Good" in content and "Observations not indexed" in content
    assert not legacy.exists()  # Approved D05d exceptional loss after a metadata failure.
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))


def test_no_observation_regrouping_and_ignored_symbolic_light(tmp_path):
    root = tmp_path / "archive"
    directory = observation(root, number="08")
    outside = tmp_path / "outside.fit"
    outside.write_bytes(b"not FITS; must never be inspected")
    (directory / "fits_images/lights/Linked.fit").symlink_to(outside)
    (directory.parent / "observation_99").symlink_to(directory, target_is_directory=True)
    result = rebuild_archive_indexes(root)
    assert not result.failures
    assert result.observations_discovered == result.observations_indexed == 1
    content = (root / "M 42/INDEX.md").read_text()
    assert "Observation 08" in content and "Observation 99" not in content
    assert "- Light subs: 1" in content
    assert outside.read_bytes() == b"not FITS; must never be inspected"


def test_observation_name_can_also_be_a_hierarchy_value(tmp_path, monkeypatch):
    monkeypatch.setitem(VALUES, "target", "observation_01")
    directory = observation(tmp_path, OBJECT="observation_01")
    result = rebuild_archive_indexes(tmp_path)
    assert not result.failures
    assert result.observations_discovered == result.observations_indexed == 1
    assert (tmp_path / "observation_01/INDEX.md").exists()
    assert directory.exists()
