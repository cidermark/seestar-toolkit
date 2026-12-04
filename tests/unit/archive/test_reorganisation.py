"""ENH-008a contracts: existing observations are planned, never reconstructed."""

import os
from itertools import permutations
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

from seestar_toolkit.archive.reorganisation import plan_archive_reorganisation
from seestar_toolkit.archive.reorganisation_inventory import (
    compare_contents,
    compare_identity,
    inventory_observation,
)

TOKENS = ("target", "location", "session_end_date", "telescope")
ORDERS = tuple(p for n in range(1, 5) for p in permutations(TOKENS, n))
VALUES = dict(zip(TOKENS, ("M 42", "Home", "20260104", "S50_B90071DF"), strict=True))


def hierarchy(tokens):
    return "/".join("{" + t + "}" for t in tokens)


def observation(
    root,
    tokens=("target",),
    number="01",
    name="Light.fit",
    hour=22,
    value=0,
    layout="fits_images/lights",
    **headers,
):
    directory = root.joinpath(*(VALUES[t] for t in tokens), f"observation_{number}")
    path = directory / layout / name
    path.parent.mkdir(parents=True, exist_ok=True)
    header = fits.Header(
        {
            "OBJECT": "M 42",
            "TELESCOP": "S50_b90071df",
            "DATE-OBS": f"2026-01-03T{hour:02}:00:00",
            "EXPTIME": 10,
        }
    )
    for key, value_header in headers.items():
        if value_header is None:
            header.remove(key, ignore_missing=True)
        else:
            header[key] = value_header
    fits.PrimaryHDU(np.full((4, 4), value, dtype=np.uint16), header).writeto(path)
    return directory


def snapshot(root):
    """Capture stored link paths, contents, modes and modification times."""
    result = {}

    def visit(path):
        info = path.lstat()
        if path.is_symlink():
            content = os.readlink(path)
        elif path.is_dir():
            content = None
            for child in path.iterdir():
                visit(child)
        else:
            content = path.read_bytes()
        result[str(path.relative_to(root))] = (info.st_mode, info.st_mtime_ns, content)

    visit(root)
    return result


@pytest.mark.parametrize("tokens", ORDERS)
def test_all_64_source_and_destination_hierarchies(tmp_path, tokens):
    source, destination = tmp_path / "source", tmp_path / "destination"
    original = observation(source, tokens)
    # Explicit source root is the boundary; hierarchy itself is inferred.
    result = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template=hierarchy(tokens)
    )
    assert not result.failures
    assert result.source_hierarchy == hierarchy(tokens)
    assert result.observations[0].source == original
    assert result.observations[0].destination == destination / original.relative_to(source)
    assert not destination.exists()


@pytest.mark.parametrize("selection", ["archive", "subdirectory", "observation"])
@pytest.mark.parametrize("copied", [False, True])
def test_selection_and_copied_boundaries(tmp_path, selection, copied):
    source = tmp_path / "source"
    original = observation(source, TOKENS[:3], number="01_copied" if copied else "01")
    observation(source, TOKENS[:3], number="02", name="Other.fit")
    nested = original / "user/observation_99/fits_images/lights/Custom.fit"
    nested.parent.mkdir(parents=True)
    nested.write_bytes(b"user content")
    selected = {"archive": source, "subdirectory": original.parent, "observation": original}[
        selection
    ]
    result = plan_archive_reorganisation(
        selected,
        tmp_path / "dest",
        source_hierarchy=hierarchy(TOKENS[:3]),
        hierarchy_template="{target}",
    )
    assert not result.failures
    assert result.source_root == source
    assert len(result.observations) == (1 if selection == "observation" else 2)
    assert all(p.source != nested.parent.parent.parent for p in result.observations)
    assert any(
        i.relative_path == Path("user/observation_99/fits_images/lights/Custom.fit")
        for i in result.observations[0].contents
    )


@pytest.mark.parametrize("relation", ["same", "inside", "outside"])
def test_roots_must_be_separate_in_both_directions(tmp_path, relation):
    source = tmp_path / "source"
    original = observation(source)
    destination = {"same": source, "inside": original / "destination", "outside": tmp_path}[
        relation
    ]
    before = snapshot(tmp_path)
    result = plan_archive_reorganisation(
        source,
        destination,
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert result.failures and not result.observations
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("side", ["source", "destination"])
def test_nested_and_inconsistent_archives_rejected(tmp_path, side):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source)
    if side == "source":
        observation(source / "nested")
    else:
        observation(destination)
        observation(destination / "nested")
    result = plan_archive_reorganisation(
        source,
        destination,
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert result.failures and not result.observations


@pytest.mark.parametrize("layout", ["lights", "seestar_stacked", "fits_images/lights"])
def test_historical_and_current_layouts(tmp_path, layout):
    source = tmp_path / "source"
    observation(
        source,
        layout=layout,
        name="Stacked_M42.fit" if layout == "seestar_stacked" else "Light.fit",
    )
    result = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures and len(result.observations) == 1


@pytest.mark.parametrize(
    "kind,expected",
    [
        ("identical", "identical"),
        ("different", "different"),
        ("partial", "ambiguous"),
        ("changed", "ambiguous"),
        ("missing", "unestablished"),
    ],
)
def test_original_identity_rules(tmp_path, kind, expected):
    a = observation(tmp_path / "a")
    b = observation(
        tmp_path / "b",
        name="Other.fit" if kind == "different" else "Light.fit",
        value=1 if kind == "changed" else 0,
        layout="lights",
    )
    if kind == "partial":
        (b / "lights/Extra.fit").write_bytes(b"extra")
    if kind == "missing":
        (b / "lights/Light.fit").unlink()
    (a / "final.tiff").write_bytes(b"one")
    (b / "final.tiff").write_bytes(b"two")
    assert compare_identity(inventory_observation(a), inventory_observation(b)) == expected


def test_content_inventory_hashes_links_types_and_empty_directories(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    for root in (a, b):
        (root / "same").write_bytes(b"same")
        (root / "conflict").write_bytes(root.name.encode())
        (root / "empty").mkdir()
        (root / "link").symlink_to("../missing")
    (a / "only-source").write_text("source")
    (b / "only-destination").write_text("destination")
    (a / "type").mkdir()
    (b / "type").write_text("type")
    (a / "absolute").symlink_to("/unreachable/no-access")
    os.mkfifo(a / "pipe")
    result = compare_contents(inventory_observation(a), inventory_observation(b))
    by_name = {p.relative_path.as_posix(): p for p in result}
    assert by_name["same"].status == "identical_file"
    assert by_name["conflict"].status == "conflict"
    assert by_name["type"].status == "conflict"
    assert by_name["link"].status == "identical_link"
    assert by_name["link"].source.link_target == "../missing"
    assert by_name["link"].relative_link_warning
    assert by_name["absolute"].source.link_target == "/unreachable/no-access"
    assert by_name["empty"].status == "merge_directory"
    assert by_name["only-source"].status == "source_only"
    assert by_name["only-destination"].status == "destination_only"
    assert by_name["pipe"].status == "failure"


def test_chronology_identity_merge_and_non_destructive_preview(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "dest"
    incoming = observation(source, number="04", name="Early.fit", hour=20)
    existing = observation(destination, number="01", name="Late.fit", hour=23)
    duplicate = observation(source, number="09", name="Late.fit", hour=23)
    (duplicate / "processing").write_text("source")
    (existing / "processing").write_text("destination")
    (destination / "unrelated").mkdir()
    before = snapshot(tmp_path)
    result = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures
    assert len(result.observations) == 2
    by_source = {p.source: p for p in result.observations}
    assert by_source[incoming].destination.name == "observation_01"
    assert by_source[duplicate].identity == "identical"
    assert by_source[duplicate].destination.name == "observation_02"
    assert result.renumberings[0].source == existing
    assert result.renumberings[0].destination.name == "observation_02"
    assert result.summary.identical_files == 1
    assert result.summary.conflicts == 1
    assert result.summary.observations == 2
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("tokens", ORDERS)
def test_all_64_existing_destinations_with_different_source_hierarchy(tmp_path, tokens):
    source, destination = tmp_path / "source", tmp_path / "dest"
    original = observation(source, tuple(reversed(tokens)))
    existing = observation(destination, tokens, name="Later.fit", hour=23)
    before = snapshot(tmp_path)
    result = plan_archive_reorganisation(
        source,
        destination,
        source_archive_root=source,
        source_hierarchy=hierarchy(tuple(reversed(tokens))),
        hierarchy_template=hierarchy(tokens),
    )
    assert not result.failures
    expected = destination.joinpath(*(VALUES[t] for t in tokens), "observation_01")
    assert result.observations[0].source == original
    assert result.observations[0].destination == expected
    assert result.renumberings[0].source == existing
    assert result.renumberings[0].destination.name == "observation_02"
    assert snapshot(tmp_path) == before


def test_empty_destination_and_unrelated_directories_are_preserved(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source)
    (destination / "Personal/empty").mkdir(parents=True)
    (destination / "Personal/notes").write_text("keep me")
    before = snapshot(tmp_path)
    plan = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not plan.failures and len(plan.observations) == 1
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("side", ["source", "destination"])
def test_wrong_parent_with_nested_matching_archive_is_rejected(tmp_path, side):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source / "nested" if side == "source" else source)
    if side == "destination":
        observation(destination / "nested")
    before = snapshot(tmp_path)
    plan = plan_archive_reorganisation(
        source,
        destination,
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert plan.failures and not plan.observations
    assert snapshot(tmp_path) == before


def test_ambiguous_source_hierarchy_needs_explicit_override(tmp_path):
    source = tmp_path / "source"
    observation(source, OBJECT=None, TELESCOP=None)
    ambiguous = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert ambiguous.failures and "ambiguous" in ambiguous.failures[0].reason
    explicit = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert not explicit.failures


def test_missing_timestamp_and_originals_are_reported_with_inventory(tmp_path):
    source = tmp_path / "source"
    original = observation(source)
    (original / "fits_images/lights/Light.fit").unlink()
    (original / "final.tiff").write_bytes(b"this cannot establish identity")
    before = snapshot(tmp_path)
    plan = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert plan.failures
    assert plan.observations[0].identity == "unestablished"
    assert plan.observations[0].destination is None
    assert plan.summary.proposed_transfers == 0
    assert any(item.relative_path.name == "final.tiff" for item in plan.observations[0].contents)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("kind", ["partial", "changed", "multiple-identical"])
def test_ambiguous_destination_identity_is_not_merged(tmp_path, kind):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source)
    existing = observation(destination, value=1 if kind == "changed" else 0)
    if kind == "partial":
        (existing / "fits_images/lights/Extra.fit").write_bytes(
            (existing / "fits_images/lights/Light.fit").read_bytes()
        )
    if kind == "multiple-identical":
        observation(destination, number="02")
    before = snapshot(tmp_path)
    plan = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert plan.failures and plan.observations[0].identity == "ambiguous"
    assert plan.observations[0].destination is None
    assert not plan.renumberings
    assert snapshot(tmp_path) == before


def test_distinct_source_boundaries_never_merge_even_with_identical_originals(tmp_path):
    source = tmp_path / "source"
    observation(source, number="02")
    observation(source, number="09")
    plan = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert not plan.failures and len(plan.observations) == 2
    assert {p.destination.name for p in plan.observations} == {"observation_01", "observation_02"}


def test_existing_padding_copied_suffix_and_equal_time_order_are_preserved(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source, number="77", name="Incoming.fit")
    existing = observation(destination, number="001_copied", name="Existing.fit")
    plan = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not plan.failures and not plan.renumberings
    assert plan.observations[0].destination.name == "observation_02"
    assert existing in plan.existing_observations


def test_unreadable_file_is_reported_without_accessing_links(tmp_path, monkeypatch):
    from seestar_toolkit.archive import reorganisation_inventory as inventory_module

    source = tmp_path / "source"
    original = observation(source)
    blocked = original / "processing"
    blocked.write_bytes(b"unreadable")
    (original / "link").symlink_to(blocked)
    original_hash = inventory_module.sha256_file
    seen = []

    def guarded_hash(path):
        seen.append(path)
        if path == blocked:
            raise PermissionError("synthetic unreadable content")
        return original_hash(path)

    monkeypatch.setattr(inventory_module, "sha256_file", guarded_hash)
    plan = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert plan.failures
    assert not plan.observations[0].destination
    assert original / "link" not in seen
    assert any(i.status == "failure" for i in plan.observations[0].contents)


def test_original_identity_ignores_processing_failures(tmp_path):
    a, b = observation(tmp_path / "a"), observation(tmp_path / "b")
    os.mkfifo(a / "unsupported-processing-pipe")
    assert compare_identity(inventory_observation(a), inventory_observation(b)) == "identical"


@pytest.mark.parametrize("position", ["root", "ancestor", "canonical", "observation"])
def test_symlinks_are_never_used_for_recognition_or_original_identity(tmp_path, position):
    source = tmp_path / "source"
    original = observation(source)
    selected, explicit_root = source, source
    if position == "root":
        selected = tmp_path / "linked-root"
        selected.symlink_to(source)
        explicit_root = selected
    elif position == "ancestor":
        ancestor = tmp_path / "linked-parent"
        ancestor.symlink_to(tmp_path)
        selected = ancestor / "source"
        explicit_root = selected
    elif position == "canonical":
        (original / "fits_images/lights").rename(original / "actual-lights")
        (original / "fits_images/lights").symlink_to(original / "actual-lights")
    else:
        (original.parent / "observation_02").symlink_to(original)
    before = snapshot(tmp_path)
    plan = plan_archive_reorganisation(
        selected,
        tmp_path / "dest",
        source_archive_root=explicit_root,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert plan.failures
    assert not any(p.destination for p in plan.observations)
    assert snapshot(tmp_path) == before


def test_relative_links_and_special_files_are_reported_in_full_plan(tmp_path):
    source = tmp_path / "source"
    original = observation(source)
    (original / "relative-link").symlink_to("../../external")
    (original / "dangling-link").symlink_to("/does-not-exist")
    os.mkfifo(original / "fifo")
    plan = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert plan.failures
    assert plan.summary.symbolic_links == 2
    assert plan.summary.proposed_transfers == 0
    assert any(i.relative_link_warning for i in plan.observations[0].contents)
    assert plan.observations[0].directories[0].counts.symbolic_links == 2


def test_selection_inside_user_contents_is_rejected(tmp_path):
    source = tmp_path / "source"
    original = observation(source)
    user = original / "user"
    observation(user)
    plan = plan_archive_reorganisation(
        user, tmp_path / "dest", source_hierarchy="{target}", hierarchy_template="{target}"
    )
    assert plan.failures and not plan.observations


def test_required_metadata_and_invalid_configuration_fail_safely(tmp_path):
    source = tmp_path / "source"
    observation(source, ("location",), OBJECT=None)
    plan = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{location}",
        hierarchy_template="{target}",
    )
    assert plan.failures and plan.observations[0].destination is None
    invalid = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        hierarchy_template="{target}/{target}",
    )
    assert invalid.failures and not invalid.observations


def test_planning_never_calls_filesystem_mutators(tmp_path, monkeypatch):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source, hour=20)
    observation(destination, name="Later.fit", hour=23)

    def forbidden(*args, **kwargs):
        raise AssertionError("planning attempted a filesystem mutation")

    with monkeypatch.context() as guard:
        for method in (
            "mkdir",
            "rename",
            "replace",
            "unlink",
            "write_text",
            "write_bytes",
            "touch",
            "symlink_to",
            "rmdir",
        ):
            guard.setattr(Path, method, forbidden)
        for method in ("mkdir", "rename", "replace", "unlink", "remove", "symlink", "rmdir"):
            guard.setattr(os, method, forbidden)
        result = plan_archive_reorganisation(
            source, destination, source_archive_root=source, hierarchy_template="{target}"
        )
        assert not result.failures
        assert len(result.renumberings) == 1


@pytest.mark.parametrize("where", ["source_hierarchy", "destination_hierarchy", "observation"])
def test_unreadable_directory_fails_safely(tmp_path, monkeypatch, where):
    source, destination = tmp_path / "source", tmp_path / "dest"
    original = observation(source)
    existing = observation(destination, name="Other.fit")
    blocked = {
        "source_hierarchy": original.parent,
        "destination_hierarchy": existing.parent,
        "observation": original / "fits_images/lights",
    }[where]
    iterate = Path.iterdir

    def guarded_iterdir(path):
        if path == blocked:
            raise PermissionError("synthetic directory read failure")
        return iterate(path)

    monkeypatch.setattr(Path, "iterdir", guarded_iterdir)
    result = plan_archive_reorganisation(
        source,
        destination,
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert result.failures
    assert not any(p.destination for p in result.observations)


def test_destination_hierarchy_must_validate_against_metadata(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "dest"
    observation(source)
    observation(destination, ("location",))
    result = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert result.failures and not result.observations
    assert result.failures[0].path == destination


def test_source_selection_does_not_hide_incompatible_destination_branches(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "dest"
    selected = observation(source)
    observation(destination)
    observation(destination, ("location", "target"), number="09")
    result = plan_archive_reorganisation(
        selected, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert result.failures and not result.observations


def test_missing_target_is_irrelevant_to_target_free_hierarchy(tmp_path):
    source = tmp_path / "source"
    observation(source, ("telescope",), OBJECT=None)
    result = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{telescope}"
    )
    assert not result.failures and result.observations[0].destination


def test_target_recovery_uses_existing_exact_path_index(tmp_path):
    source = tmp_path / "source"
    original = observation(source, ("location",), OBJECT=None)
    (source / "INDEX.md").write_text(
        "# Old\n\n### Observation 01\n\n- Target: Historical Target\n"
        f"- Archive path: {original.relative_to(source).as_posix()}\n"
    )
    result = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{location}",
        hierarchy_template="{target}",
    )
    assert not result.failures
    assert result.observations[0].destination.parent.name == "Historical Target"


@pytest.mark.parametrize("policy,date", [("start", "20260103"), ("end", "20260104")])
def test_omitted_date_uses_existing_policy_and_source_date_is_preserved(tmp_path, policy, date):
    from seestar_toolkit.archive import ArchiveConfig

    source = tmp_path / "source"
    observation(source)
    result = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        hierarchy_template="{session_end_date}",
        config=ArchiveConfig(observation_date_policy=policy),
    )
    assert not result.failures and result.observations[0].destination.parent.name == date
    with_date = tmp_path / "with-date"
    observation(with_date, ("session_end_date",))
    preserved = plan_archive_reorganisation(
        with_date,
        tmp_path / "dest",
        source_archive_root=with_date,
        hierarchy_template="{session_end_date}",
        config=ArchiveConfig(observation_date_policy=policy),
    )
    assert not preserved.failures
    assert preserved.observations[0].destination.parent.name == VALUES["session_end_date"]


def test_timestamp_uses_existing_filename_fallback_and_light_precedence(tmp_path):
    source = tmp_path / "source"
    original = observation(source, name="Light_M42_20260103-210000.fit", **{"DATE-OBS": None})
    observation(source, layout="seestar_stacked", name="Stacked_M42.fit", hour=20)
    result = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures
    assert result.observations[0].source == original
    assert result.observations[0].captured_at.hour == 21


def test_observation_named_hierarchy_value_with_explicit_hierarchy(tmp_path, monkeypatch):
    monkeypatch.setitem(VALUES, "target", "observation_07")
    source = tmp_path / "source"
    original = observation(source, OBJECT="observation_07")
    result = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert not result.failures and result.observations[0].source == original


def test_blocked_type_conflict_descendants_are_not_proposed_as_transfers(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    (a / "processing").mkdir(parents=True)
    (a / "processing/output").write_text("keep both requires later resolution")
    b.mkdir()
    (b / "processing").write_text("a file")
    result = compare_contents(inventory_observation(a), inventory_observation(b))
    assert [i.status for i in result] == ["conflict", "blocked"]


def test_unsupported_processing_does_not_establish_or_change_identity(tmp_path):
    a, b = observation(tmp_path / "a"), observation(tmp_path / "b")
    (a / "seestar_stacked").mkdir()
    (a / "seestar_stacked/user-processed.fit").write_bytes(b"not an original stack")
    assert compare_identity(inventory_observation(a), inventory_observation(b)) == "identical"


def test_original_symlinks_cannot_establish_complete_identity(tmp_path):
    a, b = observation(tmp_path / "a"), observation(tmp_path / "b")
    (a / "fits_images/lights/Extra.fit").symlink_to("/unreachable/extra.fit")
    assert compare_identity(inventory_observation(a), inventory_observation(b)) == "unestablished"


def test_new_destination_beneath_a_file_is_reported(tmp_path):
    source = tmp_path / "source"
    observation(source)
    (tmp_path / "file").write_text("keep")
    result = plan_archive_reorganisation(
        source, tmp_path / "file/dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert result.failures and not result.observations
    assert isinstance(result.failures[0].path, Path)


def test_automatic_root_ambiguity_is_reported_without_guessing(tmp_path):
    source = tmp_path / "source"
    observation(source)
    result = plan_archive_reorganisation(source, tmp_path / "dest", hierarchy_template="{target}")
    assert result.failures and not result.observations
    assert "ambiguous" in result.failures[0].reason


def test_numbering_scales_above_99(tmp_path):
    source = tmp_path / "source"
    for number in range(1, 101):
        observation(source, number=f"{number:03}", name=f"Frame{number}.fit")
    result = plan_archive_reorganisation(
        source, tmp_path / "dest", source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures
    assert len(result.observations) == 100
    assert {p.destination.name for p in result.observations} == {
        f"observation_{number:03}" for number in range(1, 101)
    }


def test_preview_counts_complete_processing_contents_and_identical_links(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "dest"
    a = observation(source, number="01_copied")
    b = observation(destination)
    for root in (a, b):
        (root / "siril_processed").mkdir()
        (root / "siril_processed/same").write_text("identical regular file")
        (root / "relative").symlink_to("siril_processed/same")
        (root / "final.tiff").write_bytes(root.name.encode())
    (a / "extra-empty-directory").mkdir()
    (a / "source-only").write_text("source only")
    (b / "destination-only").write_text("destination only")
    before = snapshot(tmp_path)
    result = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures and result.observations[0].identity == "identical"
    assert result.summary.identical_files == 2
    assert result.summary.identical_links == 1
    assert result.summary.conflicts == 1
    assert result.summary.source_only == result.summary.proposed_transfers == 2
    assert result.summary.destination_only == 1
    assert result.observations[0].directories[0].counts.identical_files == 2
    assert result.destination_observations[0].inventory.directory == b
    assert snapshot(tmp_path) == before


def test_numbering_and_failures_are_scoped_to_destination_groups(tmp_path, monkeypatch):
    source, destination = tmp_path / "source", tmp_path / "dest"
    first = observation(source, hour=20)
    observation(destination, name="Later.fit", hour=23)
    monkeypatch.setitem(VALUES, "target", "M 31")
    second = observation(source, OBJECT="M 31", hour=23)
    earlier = observation(destination, OBJECT="M 31", name="Earlier.fit", hour=20)
    result = plan_archive_reorganisation(
        source, destination, source_archive_root=source, hierarchy_template="{target}"
    )
    assert not result.failures
    by_source = {p.source: p for p in result.observations}
    assert by_source[first].destination.name == "observation_01"
    assert by_source[second].destination.name == "observation_02"
    assert earlier not in {p.source for p in result.renumberings}


@pytest.mark.parametrize("selection", ["archive", "subdirectory", "observation"])
def test_unambiguous_source_root_and_hierarchy_are_inferred(tmp_path, selection):
    source = tmp_path / "source"
    original = observation(source, TOKENS)
    selected = {
        "archive": source,
        "subdirectory": source / VALUES["target"],
        "observation": original,
    }[selection]
    result = plan_archive_reorganisation(selected, tmp_path / "dest", hierarchy_template="{target}")
    assert not result.failures
    assert result.source_root == source and result.source_hierarchy == hierarchy(TOKENS)


@pytest.mark.parametrize("selection", ["subdirectory", "observation"])
def test_damaged_observations_remain_boundaries_during_root_discovery(tmp_path, selection):
    source = tmp_path / "source"
    original = source / "M 42/observation_01"
    original.mkdir(parents=True)
    observation(original / "user")
    selected = original if selection == "observation" else original.parent
    result = plan_archive_reorganisation(
        selected, tmp_path / "dest", source_hierarchy="{target}", hierarchy_template="{target}"
    )
    assert result.failures
    assert len(result.observations) == 1
    assert result.observations[0].source == original
    assert result.observations[0].destination is None


def test_identity_compares_filenames_and_hashes_independent_of_original_location(tmp_path):
    a = observation(tmp_path / "a", name="Stacked_M42.fit")
    b = observation(tmp_path / "b", name="Stacked_M42.fit", layout="seestar_stacked")
    assert compare_identity(inventory_observation(a), inventory_observation(b)) == "identical"


@pytest.mark.parametrize("suffix", ["", "_copied"])
@pytest.mark.parametrize("explicit_root", [False, True])
def test_correction_damaged_ancestor_blocks_nested_user_observations(
    tmp_path,
    suffix,
    explicit_root,
):
    source = tmp_path / "source"
    damaged = source / f"M 42/observation_01{suffix}"
    user = damaged / "user"
    observation(user)
    before = snapshot(tmp_path)
    result = plan_archive_reorganisation(
        user,
        tmp_path / "dest",
        source_hierarchy="{target}",
        hierarchy_template="{target}",
        source_archive_root=source if explicit_root else None,
    )
    assert result.failures and not result.observations
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("suffix", ["", "_copied"])
def test_correction_explicit_root_validates_observation_like_hierarchy(
    tmp_path, suffix, monkeypatch
):
    monkeypatch.setitem(VALUES, "target", f"observation_07{suffix}")
    source = tmp_path / "source"
    original = observation(source, OBJECT=VALUES["target"])
    result = plan_archive_reorganisation(
        original,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    assert not result.failures and result.observations[0].source == original
    assert result.observations[0].destination is not None


def test_correction_blocked_directory_counts_preserve_inventory_and_independent_transfers(
    tmp_path,
    monkeypatch,
):
    source = tmp_path / "source"
    blocked = observation(source)
    os.mkfifo(blocked / "unsupported")
    monkeypatch.setitem(VALUES, "target", "M 31")
    successful = observation(source, OBJECT="M 31")
    result = plan_archive_reorganisation(
        source,
        tmp_path / "dest",
        source_archive_root=source,
        source_hierarchy="{target}",
        hierarchy_template="{target}",
    )
    by_source = {obs.source: obs for obs in result.observations}
    failed, planned = by_source[blocked], by_source[successful]
    assert failed.destination is None and failed.failures
    assert failed.counts.proposed_transfers == 0
    assert failed.counts.source_only == 3
    assert all(d.counts.proposed_transfers == 0 for d in failed.directories)
    root_counts = next(d.counts for d in failed.directories if d.relative_path == Path("."))
    assert root_counts.source_only == failed.counts.source_only
    assert root_counts.failures == 1
    assert planned.destination is not None
    assert planned.counts.proposed_transfers == 3
    assert planned.directories[0].counts.proposed_transfers == 3
    assert result.summary.proposed_transfers == 3
    assert result.summary.source_only == 6
