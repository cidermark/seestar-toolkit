"""Command-line interface for Seestar Toolkit."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from seestar_toolkit import __version__
from seestar_toolkit.archive import (
    ArchiveCanonicalLightsMissingError,
    ArchiveConfigError,
    ArchiveDiscoveryError,
    ArchiveExecutionError,
    ArchiveFileOutcome,
    ArchiveIndexOutcome,
    ArchiveInferenceError,
    ArchivePathSafetyError,
    ArchivePlanningError,
    ArchiveTiffOutcome,
    CollisionPolicy,
    LightTiffCollisionDecision,
    LightTiffOutcome,
    PreparedSeestarArchive,
    SavedLocation,
    SeestarArchiveStatus,
    SourceAction,
    execute_prepared_seestar_archive,
    infer_archived_light_destination,
    light_tiff_dry_run_counts,
    load_archive_config,
    plan_seestar_archive,
    planned_index_paths,
    prepare_seestar_archive,
    rebuild_archive_indexes,
    resolve_archive_batch_input,
)
from seestar_toolkit.archive.orchestration import _reconcile_incremental_observations
from seestar_toolkit.batch import convert_fits_directory
from seestar_toolkit.conversion import convert_fits_to_tiff
from seestar_toolkit.fits import (
    FitsError,
    PiiScrubCancelled,
    UnknownMetadataAction,
    UnknownMetadataOccurrence,
    generate_header_report,
    offer_report_menu,
    safe_terminal_value,
    scrub_fits,
    verify_fits_privacy,
)
from seestar_toolkit.tiff import TiffError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="seestar-toolkit",
        description="Convert supported FIT/FITS images into linear RGB TIFF files.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed logging.",
    )

    subparsers = parser.add_subparsers(dest="command")

    from seestar_toolkit.archive.reorganisation_cli import register

    register(subparsers)

    index_parser = subparsers.add_parser("index", help="Manage derived archive indexes.")
    index_commands = index_parser.add_subparsers(dest="index_command", required=True)
    rebuild_parser = index_commands.add_parser(
        "rebuild",
        help="Rebuild indexes in an existing archive without changing observations.",
        description="Identify or validate the existing hierarchy and rebuild first-level indexes. "
        "Exit: 0 success, 1 operational failure, 2 invalid arguments.",
    )
    rebuild_parser.add_argument("archive_root", metavar="ARCHIVE_ROOT", type=Path)
    rebuild_parser.add_argument(
        "--dry-run", action="store_true", help="Render and compare proposed indexes without writes."
    )
    rebuild_parser.add_argument(
        "--hierarchy",
        help="Explicit existing hierarchy to validate; otherwise identify automatically. "
        "Use unique components from {target}, {location}, {session_end_date}, {telescope}.",
    )
    rebuild_parser.add_argument(
        "--config", type=Path, metavar="PATH", help="Explicit archive TOML configuration."
    )

    report_parser = subparsers.add_parser(
        "header-report",
        help="Create a privacy-processed text report of every FITS header.",
        description="Read every HDU header without loading image pixels and create a new "
        "privacy-processed text report.",
    )
    report_parser.add_argument("input_fits", metavar="INPUT", type=Path)
    report_parser.add_argument(
        "--output", type=Path, metavar="FILE", help="Exact report filename; never overwritten."
    )
    report_parser.add_argument(
        "--noprompt", action="store_true", help="Do not offer View / Finder / Quit after success."
    )
    scrub_parser = subparsers.add_parser(
        "pii-scrub",
        help="Create a separate privacy-processed FITS file.",
        description=(
            "Review unknown metadata when interactive and safely publish one scrubbed FITS."
        ),
    )
    scrub_parser.add_argument("input_fits", metavar="INPUT", type=Path)
    scrub_parser.add_argument(
        "--output",
        type=Path,
        metavar="FILE",
        help="Exact FITS output, or verification text report with --verify; never overwritten.",
    )
    scrub_parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify FITS metadata and optionally write a text report with --output.",
    )

    config_parser = subparsers.add_parser(
        "config",
        help="Inspect and manage archive preferences and locations (unreleased ENH-001).",
        description="Inspect or explicitly save archive preferences. Exit: 0 success/no-op, "
        "1 invalid configuration or failed operation, 2 invalid arguments.",
    )
    verbs = config_parser.add_subparsers(dest="config_command", required=True)
    show = verbs.add_parser("show", help="Show effective settings and saved locations.")
    modes = show.add_mutually_exclusive_group()
    modes.add_argument(
        "--saved", action="store_true", help="Show only saved entries, including unknown keys."
    )
    modes.add_argument(
        "--defaults",
        action="store_true",
        help="Show defaults without reading configuration; cannot combine with --config.",
    )
    modes.add_argument(
        "--extract",
        type=Path,
        metavar="FILE",
        help="Read FITS site headers and report all matching saved locations without writing.",
    )
    preferences = (
        "archive.hierarchy",
        "archive.source_action",
        "archive.collision_policy",
        "archive.observation_date_policy",
    )
    set_parser = verbs.add_parser(
        "set",
        help="Validate and save an archive preference or location.",
        description="Set hierarchy (each of {target}/{location}/{session_end_date} once), "
        "source_action (copy/move), collision_policy (skip-identical/error/overwrite), or "
        "observation_date_policy (start/end). "
        "Locations require coordinates on creation (radius defaults to 100 m); existing "
        "entries retain unspecified fields. Existing changes ask Update config / Skip "
        "unless --update is supplied; unattended replacement requires --update.",
    )
    set_parser.add_argument("setting", choices=preferences, nargs="?")
    set_parser.add_argument("value", nargs="?")
    set_parser.add_argument("--location", metavar="NAME", help="Create or edit a saved location.")
    set_parser.add_argument("--latitude", type=float, help="Site latitude in degrees [-90, 90].")
    set_parser.add_argument(
        "--longitude", type=float, help="Site longitude in degrees [-180, 180]."
    )
    set_parser.add_argument("--radius-m", type=float, help="Strictly positive matching radius.")
    set_parser.add_argument(
        "--extract",
        type=Path,
        metavar="FILE",
        help="Replace both coordinates from SITELAT/SITELONG FITS headers.",
    )
    set_parser.add_argument(
        "--rename",
        metavar="NEW_NAME",
        help="Rename an existing saved entry; archive directories are unchanged.",
    )
    set_parser.add_argument(
        "--update",
        action="store_true",
        help="Authorise an existing location update without a prompt.",
    )
    unset = verbs.add_parser("unset", help="Remove a saved preference so its default applies.")
    unset.add_argument("setting", choices=preferences, nargs="?")
    unset.add_argument(
        "--location",
        metavar="NAME",
        help="Remove a unique saved location without another confirmation.",
    )
    for command in (show, set_parser, unset):
        command.add_argument(
            "--config", type=Path, metavar="PATH", help="Use only this existing configuration file."
        )

    convert_parser = subparsers.add_parser(
        "convert",
        help="Convert one FIT/FITS image, with archive-aware output inference.",
        description=(
            "Convert one FIT/FITS image to one TIFF. Supported inputs include raw Seestar "
            "Bayer, native Seestar RGB, and Siril RGB images. When OUTPUT_TIFF is omitted, "
            "infer tiff_images/lights for a recognised archived light."
        ),
    )
    convert_parser.add_argument(
        "input_fits",
        metavar="INPUT_FITS",
        type=Path,
        help="Input FIT/FITS image path.",
    )
    convert_parser.add_argument(
        "output_tiff",
        metavar="OUTPUT_TIFF",
        type=Path,
        nargs="?",
        help="Explicit output TIFF path; omit only for a recognised archived light.",
    )

    batch_parser = subparsers.add_parser(
        "convert-batch",
        help="Convert FIT/FITS images with archive-aware input and output inference.",
        description=(
            "Convert supported FIT/FITS files from one flat, non-recursive directory. "
            "Archive inputs may be observation_NN, fits_images, or fits_images/lights; "
            "they resolve to canonical lights. Omit OUTPUT_DIR only for a recognised archive."
        ),
    )
    batch_parser.add_argument(
        "input_directory",
        metavar="INPUT_DIR",
        type=Path,
        help="Input directory scanned non-recursively for FIT/FITS files.",
    )

    archive_parser = subparsers.add_parser(
        "archive",
        help="Plan or execute a Seestar session archive.",
        description=(
            "Discover and reconstruct a Seestar work directory, plan its archive, "
            "archive FITS originals, and create a TIFF companion for each Seestar stack."
        ),
    )
    archive_parser.add_argument("source_root", metavar="SOURCE_ROOT", type=Path)
    archive_parser.add_argument("archive_root", metavar="ARCHIVE_ROOT", type=Path)
    archive_parser.add_argument(
        "--dry-run", action="store_true", help="Show the archive plan without writing files."
    )
    archive_parser.add_argument("--location", help="Use this location for every observation.")
    archive_parser.add_argument(
        "--hierarchy", help="Archive hierarchy template; overrides configuration."
    )
    archive_parser.add_argument(
        "--source-action",
        choices=("copy", "move"),
        help="Archive originals by copy (default) or explicit move.",
    )
    archive_parser.add_argument(
        "--collision-policy",
        choices=("skip-identical", "error", "overwrite"),
        help="Policy for existing FITS destinations (default: skip-identical).",
    )
    archive_parser.add_argument(
        "--non-interactive",
        action="store_true",
        help=(
            "Run without prompts; automatically process applicable existing light FITS "
            "and safely skip differing-TIFF collisions."
        ),
    )
    archive_parser.add_argument(
        "--convert-lights",
        action="store_true",
        help=(
            "Create or verify TIFF derivatives for eligible archived individual lights "
            "for this archive invocation only."
        ),
    )
    archive_parser.add_argument(
        "--config", type=Path, metavar="PATH", help="Explicit archive TOML configuration."
    )
    batch_parser.add_argument(
        "output_directory",
        metavar="OUTPUT_DIR",
        type=Path,
        nargs="?",
        help="Explicit output directory; omit to infer archive tiff_images/lights.",
    )

    return parser


def configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "config":
        _validate_config_arguments(parser, args)
        return _run_config(args)
    configure_logging(args.verbose)

    if args.command == "reorganise":
        from seestar_toolkit.archive.reorganisation_cli import validate_arguments

        validate_arguments(parser, args)
        return _run_reorganise(args)

    if args.command == "index":
        return _run_index_rebuild(args)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "header-report":
        try:
            result = generate_header_report(args.input_fits, args.output)
        except (FitsError, OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        print(f"Created header report: {result.output_path}")
        if not args.noprompt and sys.stdin.isatty() and sys.stdout.isatty():
            offer_report_menu(result.output_path)
        return 0

    if args.command == "pii-scrub":
        if args.verify:
            try:
                result = verify_fits_privacy(args.input_fits, args.output)
            except (FitsError, OSError, ValueError) as error:
                print(f"Error: {error}", file=sys.stderr)
                return 1
            print(f"Verification: {result.status.value}")
            print(f"HDUs inspected: {result.hdu_count}")
            print("Safe keyword occurrences:")
            if result.safe_keyword_counts:
                for keyword, count in result.safe_keyword_counts.items():
                    print(f"{keyword}: {count}")
            else:
                print("(none)")
            print(f"Confirmed violations: {result.violation_count}")
            print(f"Unknown metadata occurrences: {result.unknown_count}")
            if result.output_path is not None:
                rendered_path = safe_terminal_value(str(result.output_path))
                print(f"Created verification report: {rendered_path}")
            return 0 if result.status.value == "PASS" else 1
        interactive = sys.stdin.isatty() and sys.stdout.isatty()
        try:
            result = scrub_fits(
                args.input_fits,
                args.output,
                reviewer=_review_unknown_metadata if interactive else None,
            )
        except PiiScrubCancelled:
            print("Cancelled; no privacy-processed FITS was created", file=sys.stderr)
            return 1
        except (FitsError, OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        if result.preserved_unknown_count:
            print(
                "WARNING: REVIEW REQUIRED: unknown metadata was intentionally preserved",
                file=sys.stderr,
            )
        elif not interactive and result.anonymized_unknown_count:
            print(
                "Warning: unknown metadata was anonymised in non-interactive mode",
                file=sys.stderr,
            )
        print(f"Created privacy-processed FITS: {result.output_path}")
        return 0

    if args.command == "convert":
        output_tiff = args.output_tiff
        inferred = output_tiff is None
        try:
            if inferred:
                output_tiff = infer_archived_light_destination(args.input_fits).output_path
            destination = _convert_single(
                args.input_fits,
                output_tiff,
                create_output_lazily=inferred,
            )
        except ArchiveInferenceError as error:
            print(
                f"Error: {error}. Supply OUTPUT_TIFF explicitly to convert this file.",
                file=sys.stderr,
            )
            return 1
        except (FitsError, TiffError, ValueError, OSError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1

        print(f"Created TIFF: {destination}")
        return 0

    if args.command == "convert-batch":
        input_directory = args.input_directory
        output_directory = args.output_directory
        inferred = output_directory is None
        try:
            try:
                archive_paths = resolve_archive_batch_input(input_directory)
            except (ArchiveCanonicalLightsMissingError, ArchivePathSafetyError):
                raise
            except ArchiveInferenceError:
                if inferred:
                    raise
            else:
                input_directory = archive_paths.source_directory
                if inferred:
                    output_directory = archive_paths.inferred_output_directory
            if inferred:
                print(f"Inferred output directory: {output_directory}")
            if inferred:
                result = convert_fits_directory(
                    input_directory,
                    output_directory,
                    create_output_lazily=True,
                )
            else:
                result = convert_fits_directory(input_directory, output_directory)
        except ArchiveInferenceError as error:
            print(
                f"Error: {error}. Supply OUTPUT_DIR explicitly for a non-archive directory.",
                file=sys.stderr,
            )
            return 1
        except (ValueError, OSError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1

        for success in result.successes:
            print(f"Created TIFF: {success.output_path}")
        for failure in result.failures:
            print(f"Failed: {failure.input_path} — {failure.reason}", file=sys.stderr)

        if result.discovered_count == 0:
            print(
                f"No FIT/FITS files found (no eligible FIT/FITS files) in: {input_directory}",
                file=sys.stderr,
            )
        print(
            f"Batch complete: {result.discovered_count} discovered, "
            f"{result.succeeded_count} converted, {result.failed_count} failed"
        )
        if result.succeeded_count and not result.failed_count:
            status = "SUCCESS"
        elif result.succeeded_count:
            status = "PARTIAL SUCCESS"
        else:
            status = "FAILED"
        print(f"Batch status: {status}")
        return 0 if result.discovered_count > 0 and result.failed_count == 0 else 1

    if args.command == "archive":
        return _run_archive(args)

    parser.error(f"Unknown command: {args.command}")
    return 2


def _review_unknown_metadata(
    occurrence: UnknownMetadataOccurrence, replacement: object
) -> UnknownMetadataAction:
    print(f"Unknown metadata in HDU {occurrence.hdu_index}, card {occurrence.card_index}:")
    print(f"  Keyword: {safe_terminal_value(occurrence.keyword)}")
    print(f"  Current value: {safe_terminal_value(occurrence.value)}")
    print(f"  Proposed replacement: {safe_terminal_value(replacement)}")
    while True:
        try:
            answer = input("(A)nonymise, (P)reserve, or (Q)uit? ").strip().casefold()
        except EOFError:
            answer = "q"
        if answer in {"a", "anonymise", "anonymize"}:
            return UnknownMetadataAction.ANONYMIZE
        if answer in {"p", "preserve"}:
            return UnknownMetadataAction.PRESERVE
        if answer in {"q", "quit"}:
            raise PiiScrubCancelled("Privacy-processing review cancelled")
        print("Choose A, P, or Q; empty input does not preserve metadata")


def _convert_single(
    input_path: Path,
    output_path: Path,
    *,
    create_output_lazily: bool,
) -> Path:
    """Convert once, creating an inferred parent only after TIFF writing is reached."""
    try:
        return convert_fits_to_tiff(input_path, output_path)
    except TiffError:
        if not create_output_lazily or output_path.parent.exists():
            raise
        try:
            output_path.parent.mkdir(parents=True)
        except OSError as error:
            raise ValueError(f"Unable to create output directory: {output_path.parent}") from error
        return convert_fits_to_tiff(input_path, output_path)


def _validate_config_arguments(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.config_command == "show":
        if args.defaults and args.config is not None:
            parser.error("--defaults cannot be combined with --config")
        return
    if args.location is not None:
        if args.setting is not None or getattr(args, "value", None) is not None:
            parser.error("Scalar and location forms cannot be mixed")
        if args.config_command == "set":
            if all(
                getattr(args, field) is None
                for field in ("latitude", "longitude", "radius_m", "rename", "extract")
            ):
                parser.error("Location set requires at least one change field")
            if args.extract is not None and (
                args.latitude is not None or args.longitude is not None
            ):
                parser.error("--extract cannot be combined with manual coordinates")
    else:
        if args.setting is None:
            parser.error("Specify an archive preference or --location NAME")
        if args.config_command == "set":
            if args.value is None:
                parser.error("Setting an archive preference requires a value")
            if args.update or any(
                getattr(args, field) is not None
                for field in ("latitude", "longitude", "radius_m", "rename", "extract")
            ):
                parser.error("Location flags require --location NAME")


def _run_config(args: argparse.Namespace) -> int:
    # Import document editing only for configuration commands; other commands stay independent.
    from seestar_toolkit.archive.config_document import (
        BUILTIN_SETTINGS,
        inspect_config_document,
        persist_config_edit,
        prepare_archive_edit,
        read_config_document,
    )

    if args.config_command == "show" and args.defaults:
        for name, value in BUILTIN_SETTINGS.items():
            print(f"{name} = {value} [default]")
        print("Locations: no built-in observing sites; saved configuration not read")
        return 0
    try:
        document = read_config_document(args.config)
        print(f"Configuration: {document.path} ({'exists' if document.exists else 'missing'})")
        if document.target != document.path:
            print(f"Resolved destination: {document.target}")
        if args.config_command == "show":
            inspection = inspect_config_document(document)
            if args.extract is not None:
                return _show_config_matches(document, args.extract, inspection)
            if args.saved:
                print(document.raw.as_string() or "No saved entries")
            else:
                for setting in inspection.settings:
                    label = f"{setting.source}; INVALID" if setting.error else setting.source
                    print(f"{setting.name} = {setting.value} [{label}]")
                print("Saved locations:")
                for location in inspection.locations:
                    print(f"  {location}")
                if not inspection.locations:
                    print("  none")
            for warning in inspection.warnings:
                print(f"Warning: {warning}", file=sys.stderr)
            for error in inspection.errors:
                print(f"Error: {error}", file=sys.stderr)
            return 1 if inspection.errors else 0
        if args.location is not None:
            return _run_location_config(args, document)
        edit = prepare_archive_edit(
            document, args.setting, args.value if args.config_command == "set" else None
        )
        persist_config_edit(edit)
        if edit.changed:
            print(
                f"Saved {edit.setting}: {edit.previous.value} [{edit.previous.source}] -> "
                f"{edit.proposed.value} [{edit.proposed.source}]"
            )
        else:
            print(
                f"No change needed: {edit.setting} "
                f"({'no saved entry' if edit.previous.source == 'default' else 'already saved'})"
            )
        for warning in edit.warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        return 0
    except (ArchiveConfigError, FitsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


def _show_config_matches(document, path: Path, inspection) -> int:
    from seestar_toolkit.archive.config_locations import matching_locations
    from seestar_toolkit.fits.site_coordinates import extract_site_coordinates

    for warning in inspection.warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    if inspection.errors:
        for error in inspection.errors:
            print(f"Error: {error}", file=sys.stderr)
        return 1
    point = extract_site_coordinates(path)
    matches = matching_locations(document, point.latitude, point.longitude)
    print(f"FITS: {path}; latitude={point.latitude}, longitude={point.longitude}")
    if not inspection.locations:
        print("No saved locations")
    elif not matches:
        print("No matching saved locations")
    else:
        print(f"Multiple matches ({len(matches)})" if len(matches) > 1 else "One matching location")
        for match in matches:
            location = match.location
            print(
                f"  {location.name}: latitude={location.latitude}, "
                f"longitude={location.longitude}, radius_m={location.radius_m:g}, "
                f"distance_m={match.distance_m:g}"
            )
    return 0


def _run_location_config(args: argparse.Namespace, document) -> int:
    from seestar_toolkit.archive.config_document import persist_config_edit
    from seestar_toolkit.archive.config_locations import (
        prepare_location_edit,
        prepare_location_removal,
    )
    from seestar_toolkit.fits.site_coordinates import extract_site_coordinates

    if args.config_command == "unset":
        edit = prepare_location_removal(document, args.location)
    else:
        latitude, longitude = args.latitude, args.longitude
        if args.extract is not None:
            point = extract_site_coordinates(args.extract)
            latitude, longitude = point.latitude, point.longitude
        edit = prepare_location_edit(
            document,
            args.location,
            latitude=latitude,
            longitude=longitude,
            radius_m=args.radius_m,
            rename=args.rename,
            update=args.update,
        )
    for warning in edit.warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    if not edit.changed:
        print(f"No change needed: {edit.setting}")
        return 0
    print(f"Old: {edit.previous.value}")
    print(f"Proposed: {edit.proposed.value}")
    if args.config_command == "set" and edit.previous.value is not None and not args.update:
        if not sys.stdin.isatty():
            raise ArchiveConfigError(
                "Existing location replacement requires --update without a terminal"
            )
        while True:
            try:
                answer = input("Update config / Skip [Skip]: ").strip().casefold()
            except EOFError:
                answer = "skip"
            if answer in {"", "s", "skip"}:
                print("Skipped; configuration unchanged")
                return 0
            if answer in {"u", "update", "update config"}:
                break
            print("Choose Update config or Skip")
    persist_config_edit(edit)
    print(f"Saved {edit.setting}" if edit.proposed.value is not None else f"Removed {edit.setting}")
    return 0


def _run_index_rebuild(args: argparse.Namespace) -> int:
    try:
        config = load_archive_config(args.config)
        result = rebuild_archive_indexes(
            args.archive_root,
            hierarchy_template=args.hierarchy,
            config=config,
            dry_run=args.dry_run,
        )
    except ArchiveConfigError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    if result.dry_run:
        print("Dry-run: proposed outcomes; no files written or removed.")
        print("Write-time filesystem failures can only be detected during an actual rebuild.")
    print(f"Archive root: {result.archive_root}")
    mode = "explicitly validated" if args.hierarchy is not None else "identified"
    print(f"Hierarchy ({mode}): {result.hierarchy_template or 'unresolved'}")
    qualifier = " (proposed)" if result.dry_run else ""
    print(f"Observations discovered: {result.observations_discovered}")
    print(f"Observations indexed{qualifier}: {result.observations_indexed}")
    print(f"Observations not indexed{qualifier}: {result.observations_not_indexed}")
    for outcome in (
        ArchiveIndexOutcome.CREATED,
        ArchiveIndexOutcome.UPDATED,
        ArchiveIndexOutcome.UNCHANGED,
    ):
        count = sum(item.content_outcome is outcome for item in result.indexes)
        print(f"Indexes {outcome.name.lower()}{qualifier}: {count}")
    print(f"Obsolete indexes removed{qualifier}: {len(result.removed_indexes)}")
    print(f"Filesystem failures: {result.filesystem_failures}")
    if args.verbose:
        for item in result.indexes:
            outcome = item.content_outcome or item.outcome
            action = outcome.name.lower()
            if result.dry_run:
                action = {
                    ArchiveIndexOutcome.CREATED: "would create",
                    ArchiveIndexOutcome.UPDATED: "would update",
                    ArchiveIndexOutcome.UNCHANGED: "would leave unchanged",
                    ArchiveIndexOutcome.FAILED: "failed assessment",
                }[outcome]
            print(f"  {action}: {item.index_path}")
        for path in result.removed_indexes:
            print(f"  {'would remove' if result.dry_run else 'removed'}: {path}")
    for failure in result.failures:
        print(f"Error: {failure.path}: {failure.reason}", file=sys.stderr)
    return 1 if result.failures or result.observations_not_indexed else 0


def _run_archive(args: argparse.Namespace) -> int:
    try:
        config = load_archive_config(args.config)
        hierarchy = args.hierarchy if args.hierarchy is not None else config.hierarchy
        action = (
            {"copy": SourceAction.COPY, "move": SourceAction.MOVE}[args.source_action]
            if args.source_action is not None
            else config.source_action
        )
        collision_policy = (
            {
                "skip-identical": CollisionPolicy.SKIP_IDENTICAL,
                "error": CollisionPolicy.ERROR,
                "overwrite": CollisionPolicy.OVERWRITE,
            }[args.collision_policy]
            if args.collision_policy is not None
            else config.collision_policy
        )
        explicit_location = _explicit_location(args.location)
        prepared = prepare_seestar_archive(
            args.source_root,
            archive_root=args.archive_root,
            hierarchy_template=hierarchy,
            explicit_location=explicit_location,
            saved_locations=config.saved_locations,
            observation_date_policy=config.observation_date_policy,
        )
        interactive = not args.non_interactive and sys.stdin.isatty()
        if interactive and explicit_location is None:
            prepared = _resolve_interactive_location(prepared, config.saved_locations)
        if args.dry_run:
            _print_archive_plan(
                prepared, action, collision_policy, args.convert_lights, verbose=args.verbose
            )
            return 1 if prepared.has_operational_problems else 0
        result = execute_prepared_seestar_archive(
            prepared,
            source_action=action,
            collision_policy=collision_policy,
            convert_lights=args.convert_lights,
            process_existing_lights=(
                _prompt_process_existing_lights if interactive and args.convert_lights else None
            ),
            light_tiff_collision_decider=(
                _prompt_light_tiff_collision if interactive and args.convert_lights else None
            ),
        )
    except (
        ArchiveConfigError,
        ArchiveDiscoveryError,
        ArchivePlanningError,
        ArchiveExecutionError,
        OSError,
    ) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    _print_archive_result(result)
    return 0 if result.status is SeestarArchiveStatus.COMPLETE else 1


def _explicit_location(value: str | None) -> str | None:
    if value is None:
        return None
    location = value.strip()
    if not location:
        raise ArchiveConfigError("--location must not be empty")
    return location


def _resolve_interactive_location(
    prepared: PreparedSeestarArchive, saved_locations: tuple[SavedLocation, ...]
) -> PreparedSeestarArchive:
    locations = {item.metadata.logical_location for item in prepared.plan.observations}
    if len(locations) > 1:
        return prepared
    current = next(iter(locations), "unknown")
    saved_names = {location.name for location in saved_locations}
    if current in saved_names:
        answer = input(f"Location matched: {current}. Use this location? [Y/n] ").strip()
        if answer.casefold() not in {"", "y", "yes"}:
            return _replan_with_manual_location(prepared)
        return prepared
    if current == "unknown":
        coordinates = {
            (item.metadata.source_latitude, item.metadata.source_longitude)
            for item in prepared.plan.observations
            if item.metadata.source_latitude is not None
            and item.metadata.source_longitude is not None
        }
        if len(coordinates) > 1:
            raise ArchiveConfigError(
                "Multiple unmatched observation locations require --location or --non-interactive"
            )
        return _replan_with_manual_location(prepared)
    return prepared


def _replan_with_manual_location(prepared: PreparedSeestarArchive) -> PreparedSeestarArchive:
    entered = input("Location name (blank for unknown): ").strip() or "unknown"
    config = prepared.plan.config
    plan = plan_seestar_archive(
        prepared.reconstruction,
        archive_root=config.archive_root,
        hierarchy_template=config.hierarchy_template,
        explicit_location=entered,
        saved_locations=config.saved_locations,
        observation_date_policy=config.observation_date_policy,
    )
    return PreparedSeestarArchive(
        discovery=prepared.discovery,
        reconstruction=prepared.reconstruction,
        plan=_reconcile_incremental_observations(plan),
    )


def _print_archive_plan(
    prepared: PreparedSeestarArchive,
    action: SourceAction,
    collision_policy: CollisionPolicy,
    convert_lights: bool = False,
    *,
    verbose: bool = False,
) -> None:
    observations = prepared.plan.observations
    light_count = sum(len(observation.lights) for observation in observations)
    stack_count = sum(observation.stack is not None for observation in observations)
    print(
        "Archive dry run\n"
        f"Summary: {len(observations)} observations; {light_count} light FITS; "
        f"{stack_count} stacked FITS; action={action.name.lower()}; "
        f"collision={collision_policy.name.lower()}"
    )
    print(f"Hierarchy: {prepared.plan.config.hierarchy_template}")
    for observation in observations:
        metadata = observation.metadata
        print(f"\nObservation {observation.observation_name}")
        print(f"  Target: {metadata.logical_target}")
        print(f"  Location: {metadata.logical_location}")
        print(f"  Session end: {metadata.session_end_date}")
        print(f"  Telescope: {metadata.telescope or 'unknown'}")
        print(f"  Destination: {observation.observation_directory}")
        print(
            f"  Files: {len(observation.lights)} light FITS; "
            f"{int(observation.stack is not None)} stacked FITS"
        )
        if metadata.diagnostics:
            print(
                f"  Warnings: {len(metadata.diagnostics)} "
                f"(details reported below for {observation.observation_name})"
            )
        if verbose:
            print("  Planned mappings:")
            for planned in observation.lights:
                print(f"    FITS {planned.source_path} -> {planned.fits_destination}")
            if observation.stack is not None:
                message = (
                    f"    FITS {observation.stack.source_path} -> "
                    f"{observation.stack.fits_destination}"
                )
                if observation.stack.tiff_destination is not None:
                    message += f"; TIFF -> {observation.stack.tiff_destination}"
                print(message)
    for problem in prepared.plan.problems:
        print(f"Planning problem: {'; '.join(problem.messages)}", file=sys.stderr)
    for item in prepared.discovery.items:
        if item.problem:
            print(f"Discovery problem: {item.source_path}: {item.problem}", file=sys.stderr)
    for index_path in planned_index_paths(prepared.plan):
        print(f"Index: {index_path}")
    if convert_lights:
        create, compare, existing = light_tiff_dry_run_counts(prepared, collision_policy)
        print("Light TIFF candidates")
        print(f"  Candidates with no existing destination TIFF: {create}")
        print(
            f"  Existing TIFF destinations requiring comparison during real conversion: {compare}"
        )
        print(f"  Previously archived light FITS reliably identified: {existing}")
    metadata_diagnostics = sum(len(item.metadata.diagnostics) for item in observations)
    planning_problems = len(prepared.plan.problems)
    discovery_problems = sum(item.problem is not None for item in prepared.discovery.items)
    warning_total = metadata_diagnostics + planning_problems + discovery_problems
    warning_label = f"{warning_total} total" if warning_total else "none"
    print(
        f"Warnings: {warning_label} ({metadata_diagnostics} observation metadata, "
        f"{planning_problems} planning, {discovery_problems} discovery)"
    )
    for observation in observations:
        for diagnostic in observation.metadata.diagnostics:
            print(
                f"Observation warning — {observation.observation_name}: {diagnostic}",
                file=sys.stderr,
            )


def _prompt_process_existing_lights(total: int, create: int, compare: int) -> bool:
    print(f"{total} previously archived light FITS were found:")
    print(f"  {create} require TIFF creation")
    print(f"  {compare} have existing TIFFs that can be verified")
    while True:
        try:
            answer = input("\nProcess these existing FITS? [Y/n]: ").strip().casefold()
        except EOFError:
            return True
        if answer in {"", "y", "yes"}:
            return True
        if answer in {"n", "no"}:
            return False
        print("Choose Yes or No")


def _prompt_light_tiff_collision(primary: Path, has_duplicate: bool) -> LightTiffCollisionDecision:
    print(f"Light TIFF collision: {primary}")
    prompt = (
        "(R)eplace duplicate / (S)kip conversion [S]: "
        if has_duplicate
        else "(K)eep both / (R)eplace existing / (S)kip conversion [S]: "
    )
    choices = {
        "r": (
            LightTiffCollisionDecision.REPLACE_DUPLICATE
            if has_duplicate
            else LightTiffCollisionDecision.REPLACE_EXISTING
        ),
        "replace": (
            LightTiffCollisionDecision.REPLACE_DUPLICATE
            if has_duplicate
            else LightTiffCollisionDecision.REPLACE_EXISTING
        ),
        "s": LightTiffCollisionDecision.SKIP,
        "skip": LightTiffCollisionDecision.SKIP,
    }
    if not has_duplicate:
        choices.update(
            {
                "k": LightTiffCollisionDecision.KEEP_BOTH,
                "keep": LightTiffCollisionDecision.KEEP_BOTH,
            }
        )
    while True:
        try:
            answer = input(prompt).strip().casefold()
        except EOFError:
            answer = ""
        if answer == "":
            return LightTiffCollisionDecision.SKIP
        if answer in choices:
            return choices[answer]
        print("Choose one of the displayed options")


def _print_archive_result(result) -> None:
    execution = result.execution
    print(
        f"Archive {result.status.name.lower()}: {execution.copied_count} copied, "
        f"{execution.moved_count} moved, {execution.skipped_count} skipped identical, "
        f"{execution.failed_count} original failures"
    )
    created = sum(item.outcome is ArchiveTiffOutcome.CREATED for item in result.tiffs)
    failed = len(result.tiffs) - created
    print(f"TIFFs: {created} created, {failed} skipped/collided/failed")
    if result.light_tiffs:
        labels = (
            (LightTiffOutcome.CREATED, "created"),
            (LightTiffOutcome.PRIMARY_REPLACED, "primary replaced"),
            (LightTiffOutcome.DUPLICATE_CREATED, "duplicate created"),
            (LightTiffOutcome.DUPLICATE_REPLACED, "duplicate replaced"),
            (LightTiffOutcome.ALREADY_PRESENT, "already present"),
            (LightTiffOutcome.SKIPPED, "skipped"),
            (LightTiffOutcome.FAILED, "failed"),
        )
        print("Light TIFFs:")
        for outcome, label in labels:
            count = sum(item.outcome is outcome for item in result.light_tiffs)
            if count:
                print(f"  {count} {label}")
    if result.existing_lights_declined:
        print(
            f"{result.existing_lights_declined} previously archived light FITS were left unchanged."
        )
    index_counts = {
        outcome: sum(item.outcome is outcome for item in result.indexes)
        for outcome in ArchiveIndexOutcome
    }
    print(
        f"Indexes: {index_counts[ArchiveIndexOutcome.CREATED]} created, "
        f"{index_counts[ArchiveIndexOutcome.UPDATED]} updated, "
        f"{index_counts[ArchiveIndexOutcome.UNCHANGED]} unchanged, "
        f"{index_counts[ArchiveIndexOutcome.FAILED]} failed"
    )
    plan = getattr(result, "plan", None)
    for problem in getattr(plan, "problems", ()):
        print(f"Planning problem: {'; '.join(problem.messages)}", file=sys.stderr)
    for item in execution.files:
        if item.outcome in {
            ArchiveFileOutcome.COLLISION,
            ArchiveFileOutcome.FAILED,
            ArchiveFileOutcome.PARTIAL,
        }:
            print(
                f"Original {item.outcome.name.lower()}: {item.source_path}: {item.diagnostic}",
                file=sys.stderr,
            )
    for item in result.tiffs:
        if item.outcome is not ArchiveTiffOutcome.CREATED:
            print(
                f"TIFF {item.outcome.name.lower()}: {item.tiff_destination}: {item.diagnostic}",
                file=sys.stderr,
            )
    for item in result.light_tiffs:
        if item.outcome is LightTiffOutcome.FAILED:
            print("Light TIFF conversion failed:", file=sys.stderr)
            print(f"  {item.archived_fits_path.name}", file=sys.stderr)
            print(f"  {item.diagnostic}", file=sys.stderr)
    if any(item.outcome is LightTiffOutcome.FAILED for item in result.light_tiffs):
        if result.execution.failed_count == 0:
            print("Archive FITS preservation completed successfully.")
        print("One or more requested light TIFF conversions failed.", file=sys.stderr)
    for item in result.indexes:
        if item.outcome is ArchiveIndexOutcome.FAILED:
            print(f"Index failed: {item.index_path}: {item.diagnostic}", file=sys.stderr)


def _run_reorganise(args: argparse.Namespace) -> int:
    from seestar_toolkit.archive.reorganisation_interaction import run

    try:
        return run(args)
    except (ArchiveConfigError, OSError, ValueError) as error:
        print(f"Error: {safe_terminal_value(str(error), limit=16384)}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(
            "Cancelled; inspect outstanding operations with reorganise --list-recovery.",
            file=sys.stderr,
        )
        return 1
