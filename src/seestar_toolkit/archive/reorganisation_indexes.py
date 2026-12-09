"""Optional ENH-009 integration after reorganisation; index failures are independent."""

from __future__ import annotations

import shlex
from collections import Counter
from pathlib import Path

from .config import load_archive_config
from .index_models import ArchiveIndexOutcome
from .index_rebuilding import rebuild_archive_indexes
from .reorganisation_reporting import display


def _context(prepared):
    if prepared.recovery is not None:
        data = prepared.recovery.data
        saved = data["cli"]
        return (
            Path(data["source_root"]),
            saved.get("source_hierarchy"),
            Path(data["destination_root"]),
            saved["destination_hierarchy"],
            Path(saved["config_path"]) if saved.get("config_path") else None,
        )
    plan = prepared.plan
    return (
        plan.source_root,
        plan.source_hierarchy,
        plan.destination_root,
        plan.destination_hierarchy,
        prepared.args.config.absolute() if prepared.args.config is not None else None,
    )


def _command(root, hierarchy, config_path):
    args = ["seestar-toolkit", "index", "rebuild", str(root)]
    if hierarchy is not None:
        args.extend(["--hierarchy", hierarchy])
    if config_path is not None:
        args.extend(["--config", str(config_path)])
    return shlex.join(args)


def finish_indexes(prepared, *, successful, interactive, confirm):
    """Never change the reorganisation outcome or recreate its recovery record."""
    source, source_hierarchy, destination, hierarchy, config_path = _context(prepared)
    destination_command = _command(destination, hierarchy, config_path)
    print(
        "Source archive indexes may require rebuilding; no automatic source rebuild is performed."
    )
    print(f"Source index command: {_command(source, source_hierarchy, config_path)}")
    authorised = False
    if not successful:
        print("Destination index rebuilding skipped: reorganisation was not fully successful.")
    elif prepared.args.rebuild_index:
        authorised = True
    elif interactive:
        authorised = confirm("Would you like to rebuild the destination archive indexes?")
        if not authorised:
            print("Destination index rebuilding declined.")
    else:
        print(
            "Destination index rebuilding skipped (unattended; use --rebuild-index to request it)."
        )
    if not authorised:
        if not successful:
            print(
                "Resolve incomplete reorganisation before manually rebuilding destination indexes."
            )
        print(f"Destination index command: {destination_command}")
        return
    try:
        # ENH-009 uses current metadata preferences. New records retain the original
        # configuration selection; older records without it use the default file.
        config = (
            prepared.config
            if prepared.recovery is None and prepared.config is not None
            else load_archive_config(config_path)
        )
        result = rebuild_archive_indexes(destination, hierarchy_template=hierarchy, config=config)
        counts = Counter(item.outcome for item in result.indexes)
        print(
            f"Destination indexes: observations indexed={result.observations_indexed}/"
            f"{result.observations_discovered}; not indexed={result.observations_not_indexed}"
        )
        print(
            "Destination index outcomes: "
            + ", ".join(
                f"{outcome.name.lower()}={counts[outcome]}" for outcome in ArchiveIndexOutcome
            )
        )
        print(f"Obsolete destination indexes removed: {len(result.removed_indexes)}")
        reported = set()
        for failure in result.failures:
            reported.add((failure.path, failure.reason))
            print(f"Index diagnostic: {display(failure.path)}: {display(failure.reason)}")
        for item in result.indexes:
            if item.diagnostic and (item.index_path, item.diagnostic) not in reported:
                print(f"Index diagnostic: {display(item.index_path)}: {display(item.diagnostic)}")
            if prepared.args.verbose:
                print(f"  Index {item.outcome.name.lower()}: {display(item.index_path)}")
        complete = (
            not result.failures
            and not result.observations_not_indexed
            and result.observations_discovered == result.observations_indexed
            and not counts[ArchiveIndexOutcome.FAILED]
        )
        if complete:
            print("Destination index rebuilding completed.")
            return
        print("Destination index rebuilding incomplete; reorganisation remains successful.")
    except (Exception, KeyboardInterrupt) as error:
        # Indexes are derived content. Even an interrupted/exceptional rebuild
        # must not turn a completed transfer into an incomplete recovery operation.
        diagnostic = "interrupted" if isinstance(error, KeyboardInterrupt) else str(error)
        print(
            f"Destination index rebuilding failed: {display(diagnostic)}; "
            "reorganisation remains successful."
        )
    print(f"Destination index command: {destination_command}")
