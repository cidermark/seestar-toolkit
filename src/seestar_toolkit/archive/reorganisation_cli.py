"""ENH-008c invocation, configuration and D16 record management.

Preparation and execution remain independent of prompts and presentation.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from .config import ArchiveConfig, default_archive_config_path, load_archive_config
from .reorganisation import plan_archive_reorganisation
from .reorganisation_inventory import require_plain_path
from .reorganisation_models import ReorganisationPlan
from .reorganisation_recovery import (
    RecoveryResult,
    resume_reorganisation,
    start_reorganisation,
)


def register(subparsers):
    parser = subparsers.add_parser("reorganise", help="Reorganise an existing Toolkit archive.")
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("destination", type=Path, nargs="?")
    parser.add_argument("--source-action", choices=("copy", "move"))
    parser.add_argument("--hierarchy")
    parser.add_argument("--config", type=Path, help="Explicit archive TOML configuration.")
    for flag in ("dry-run", "yes", "rebuild-index", "allow-reduced-publication"):
        parser.add_argument(f"--{flag}", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list-recovery", action="store_true")
    modes.add_argument("--resume", metavar="OPERATION_ID")


def validate_arguments(parser: argparse.ArgumentParser, args: argparse.Namespace):
    recovery_mode = args.list_recovery or args.resume is not None
    if recovery_mode:
        forbidden = (
            args.source is not None
            or args.destination is not None
            or args.source_action is not None
            or args.hierarchy is not None
            or args.config is not None
            or args.dry_run
        )
        if args.list_recovery:
            forbidden = (
                forbidden or args.yes or args.allow_reduced_publication or args.rebuild_index
            )
        if forbidden:
            parser.error("Recovery modes cannot be combined with archive settings or dry-run")
    elif args.source is None or args.destination is None:
        parser.error("reorganise requires both source and destination")
    if args.resume is not None and not re.fullmatch(r"[0-9a-f]{32}", args.resume):
        parser.error("Invalid recovery operation identifier (expected 32 hexadecimal characters)")


def recovery_directory() -> Path:
    """Use the existing per-user configuration area, independent of --config."""
    return default_archive_config_path().parent / "recovery"


def _private(path: Path, *, directory=False):
    require_plain_path(path)
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode):
        raise ValueError(f"Recovery path has an unsupported type: {path}")
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError(f"Recovery path must be owner-only and owned by current user: {path}")


def _absolute(value):
    if not isinstance(value, str) or not Path(value).is_absolute() or ".." in Path(value).parts:
        raise ValueError("Invalid absolute path in recovery record")
    return Path(value)


def _manifest_shape(entries):
    if not isinstance(entries, list):
        raise ValueError("Invalid recovery manifest")
    for entry in entries:
        relative = entry["path"]
        if (
            not isinstance(relative, str)
            or Path(relative).is_absolute()
            or ".." in Path(relative).parts
            or not Path(relative).parts
        ):
            raise ValueError("Invalid relative recovery path")
        if entry["kind"] not in {"directory", "file", "symlink"}:
            raise ValueError("Invalid recovery content kind")
        if entry["kind"] == "file" and not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
            raise ValueError("Invalid recovery content hash")
        if entry["kind"] == "symlink" and not isinstance(entry["link_target"], str):
            raise ValueError("Invalid recovery link target")


def _report_shape(report):
    """Validate optional presentation evidence before rendering or resuming it."""
    if not isinstance(report, list):
        raise ValueError("Invalid recovery report")
    outcomes = {
        "transferred",
        "identical",
        "identical_link",
        "destination_only",
        "conflicting",
        "overwritten",
        "versioned",
        "ignored",
        "failed",
        "incomplete",
        "cancelled",
    }
    for item in report:
        if item["source"] is not None:
            _absolute(item["source"])
        _absolute(item["destination"])
        if item["outcome"] not in outcomes:
            raise ValueError("Invalid recovery report outcome")
        if item.get("diagnostic") is not None and not isinstance(item["diagnostic"], str):
            raise ValueError("Invalid recovery report diagnostic")
        for key in ("warnings", "metadata_differences"):
            values = item.get(key, [])
            if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
                raise ValueError("Invalid recovery report metadata evidence")
        if item.get("kind") not in {None, "directory", "file", "symlink"}:
            raise ValueError("Invalid recovery report kind")
        if not isinstance(item.get("relative_link_warning", False), bool):
            raise ValueError("Invalid recovery report link warning")
        if item.get("publication") is not None and not isinstance(item["publication"], str):
            raise ValueError("Invalid recovery report publication evidence")


@dataclass(frozen=True)
class RecoveryOperation:
    path: Path
    data: dict

    @property
    def action(self):
        return self.data["action"]

    @property
    def key(self):
        context = self.data["cli"]
        return (
            context["source_scope"],
            self.data["destination_root"],
            context["destination_hierarchy"],
            self.action,
        )

    @property
    def completed(self):
        return sum(o["status"] == "complete" for o in self.data["observations"])

    @property
    def status(self):
        if self.data["cancelled"]:
            return "cancelled"
        statuses = {o["status"] for o in self.data["observations"]}
        return "complete (cleanup pending)" if statuses == {"complete"} else "incomplete"


def read_operation(path: Path) -> RecoveryOperation:
    """Validate record structure/access before passing evidence to the existing engine.

    This checks shape only. Content identity and safe recovery remain the engine's
    responsibility. Missing CLI context is diagnosed rather than guessed.
    """
    _private(path.parent, directory=True)
    _private(path)
    try:
        if not re.fullmatch(r"[0-9a-f]{32}\.json", path.name):
            raise ValueError("Invalid operation identifier")
        data = json.loads(path.read_text())
        if data["version"] != 1 or data["action"] not in {"copy", "move"}:
            raise ValueError("Unsupported recovery record")
        if not isinstance(data["cancelled"], bool):
            raise ValueError("Invalid cancellation state")
        source = _absolute(data["source_root"])
        destination = _absolute(data["destination_root"])
        if source.is_relative_to(destination) or destination.is_relative_to(source):
            raise ValueError("Recovery archive roots overlap")
        if path.is_relative_to(source) or path.is_relative_to(destination):
            raise ValueError("Recovery record must be outside both archives")
        context = data["cli"]
        if context.get("config_path") is not None:
            _absolute(context["config_path"])
        if context.get("source_hierarchy") is not None and not isinstance(
            context["source_hierarchy"], str
        ):
            raise ValueError("Invalid recorded source hierarchy")
        if not _absolute(context["source_scope"]).is_relative_to(source):
            raise ValueError("Recovery source scope escapes source archive")
        if not isinstance(context["destination_hierarchy"], str):
            raise ValueError("Invalid recorded hierarchy")
        if datetime.fromisoformat(context["started_at"]).tzinfo is None:
            raise ValueError("Invalid recorded start time")
        if not isinstance(data["observations"], list) or not data["observations"]:
            raise ValueError("Missing recovery observations")
        for row in data["observations"]:
            _absolute(row["source"])
            _absolute(row["destination"])
            if row["status"] not in {"pending", "complete", "failed", "incomplete", "cancelled"}:
                raise ValueError("Invalid observation status")
            _manifest_shape(row["manifest"])
            _manifest_shape(row["destination_manifest"])
            if "report" in row:
                _report_shape(row["report"])
            for resolution in row["resolutions"]:
                _absolute(resolution["source"])
                _absolute(resolution["destination"])
                if not isinstance(resolution["ignored"], bool):
                    raise ValueError("Invalid resolution state")
        for row in data["renumber"]:
            _absolute(row["source"])
            _absolute(row["destination"])
            if row["temporary"] is not None:
                _absolute(row["temporary"])
            _manifest_shape(row["manifest"])
            int(row["device"]), int(row["inode"])
        for row in data["replacements"]:
            for key in ("work", "destination"):
                _absolute(row[key])
            for key in ("device", "inode", "old_device", "old_inode"):
                int(row[key])
            for key in ("old_kind", "old_hash", "old_link", "old_contents"):
                row[key]
        return RecoveryOperation(path, data)
    except (KeyError, TypeError, AttributeError, UnicodeError, ValueError) as error:
        raise ValueError(f"Invalid recovery record {path}: {error}") from error


def discover_operations() -> tuple[RecoveryOperation, ...]:
    directory = recovery_directory()
    require_plain_path(directory)
    if not directory.exists():
        return ()
    _private(directory, directory=True)
    # Unknown records block new work: their original scope cannot safely be ruled out.
    return tuple(read_operation(path) for path in sorted(directory.glob("*.json")))


@dataclass(frozen=True)
class PreparedReorganisation:
    args: argparse.Namespace
    plan: ReorganisationPlan | None = None
    action: str | None = None
    matches: tuple[RecoveryOperation, ...] = ()
    recovery: RecoveryOperation | None = None
    operations: tuple[RecoveryOperation, ...] = ()
    config: ArchiveConfig | None = None


def prepare(args: argparse.Namespace) -> PreparedReorganisation:
    if args.resume is not None:
        return PreparedReorganisation(
            args, recovery=read_operation(recovery_directory() / f"{args.resume}.json")
        )
    operations = discover_operations()
    if args.list_recovery:
        return PreparedReorganisation(args, operations=operations)
    config = load_archive_config(args.config)
    hierarchy = args.hierarchy if args.hierarchy is not None else config.hierarchy
    action = (
        args.source_action if args.source_action is not None else config.source_action.name.lower()
    )
    # Lexical absolute paths match the planner without requiring surviving observations.
    key = (str(args.source.absolute()), str(args.destination.absolute()), hierarchy, action)
    matches = tuple(item for item in operations if item.key == key)
    if len(matches) > 1:
        raise ValueError("Ambiguous matching recovery records; user intervention required")
    plan = None
    if not matches or args.dry_run:
        plan = plan_archive_reorganisation(
            args.source, args.destination, hierarchy_template=hierarchy, config=config
        )
    return PreparedReorganisation(args, plan=plan, action=action, matches=matches, config=config)


def execute(
    prepared: PreparedReorganisation,
    *,
    initial_confirmed=False,
    authorise_cancelled=False,
    decide=None,
    allow_reduced_publication=None,
) -> RecoveryResult:
    """Execute after the CLI has established confirmation and separate authorisations."""
    args = prepared.args
    if args.dry_run or args.list_recovery:
        raise ValueError("Planning/listing modes cannot execute")
    if prepared.matches:
        raise ValueError(
            f"Incomplete operation found; explicitly resume {prepared.matches[0].path.stem}"
        )
    if not initial_confirmed:
        raise ValueError("Preview and initial confirmation are required")
    publication_authorised = (
        args.allow_reduced_publication
        if allow_reduced_publication is None
        else allow_reduced_publication is True
    )
    if prepared.recovery is not None:
        operation = read_operation(prepared.recovery.path)
        if operation.data["cancelled"] and authorise_cancelled is not True:
            raise ValueError("Cancelled operation requires explicit authorisation (Step 2)")
        result = _invoke_with_cancellation(
            operation.path,
            resume_reorganisation,
            operation.path,
            decide=decide,
            authorise_cancelled=authorise_cancelled,
            allow_reduced_publication=publication_authorised,
        )
    else:
        plan = prepared.plan
        if plan is None or plan.failures or not plan.observations:
            raise ValueError("No valid executable reorganisation plan")
        # Recheck discovery immediately before creation, including after confirmation.
        if any(
            o.key
            == (
                str(plan.selection),
                str(plan.destination_root),
                plan.destination_hierarchy,
                prepared.action,
            )
            for o in discover_operations()
        ):
            raise ValueError("Incomplete operation found; explicitly resume before starting again")
        directory = recovery_directory()
        require_plain_path(directory)
        if directory.is_relative_to(plan.source_root) or directory.is_relative_to(
            plan.destination_root
        ):
            raise ValueError("Recovery directory must be outside both archives")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        _private(directory, directory=True)
        record = directory / f"{uuid4().hex}.json"
        result = _invoke_with_cancellation(
            record,
            start_reorganisation,
            plan,
            record,
            action=prepared.action,
            decide=decide,
            allow_reduced_publication=publication_authorised,
            cli_context={
                "source_scope": str(plan.selection),
                "destination_hierarchy": plan.destination_hierarchy,
                "started_at": datetime.now(UTC).isoformat(),
                "source_hierarchy": plan.source_hierarchy,
                "config_path": str(args.config.resolve()) if args.config is not None else None,
            },
        )
    if (
        not result.cancelled
        and result.items
        and all(
            i.outcome in {"complete", "recovered", "previously_completed"} for i in result.items
        )
    ):
        _private(result.record)
        result.record.unlink()
    return result


def _invoke_with_cancellation(record, operation, *args, **kwargs):
    try:
        return operation(*args, **kwargs)
    except KeyboardInterrupt:
        from .reorganisation_recovery import _write

        if record.exists():
            saved = read_operation(record)
            _write(record, dict(saved.data, cancelled=True))
            raise ValueError(
                f"Cancelled; recovery record retained: {record}. "
                f"Resume with seestar-toolkit reorganise --resume {record.stem}"
            ) from None
        raise ValueError("Cancelled before recovery record creation") from None
