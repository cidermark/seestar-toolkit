"""ENH-008c confirmation, unattended operation and recovery interactions."""

from __future__ import annotations

import sys
from dataclasses import replace

from . import reorganisation_cli as adapter
from .reorganisation_indexes import finish_indexes
from .reorganisation_reconciliation import Choice
from .reorganisation_reporting import (
    display,
    print_operation,
    print_preview,
    print_result,
    print_retained,
)


def confirm(prompt):
    while True:
        try:
            answer = input(prompt + " [y/N] ").strip().casefold()
        except (EOFError, KeyboardInterrupt):
            return False
        if answer in {"y", "yes"}:
            return True
        if answer in {"", "n", "no"}:
            return False
        print("Choose Yes or No.")


def conflict_decider(action):
    def decide(conflict):
        print(f"Conflict: {display(conflict.source)} ({conflict.source_kind})")
        print(f"Destination: {display(conflict.destination)} ({conflict.destination_kind})")
        print(
            "1 Keep both; 2 Overwrite; 3 Ignore; 4 Keep both all; "
            "5 Overwrite all; 6 Ignore all; 7 Cancel"
        )
        print("All choices apply only to this observation.")
        if action == "move":
            print(
                "Warning: Ignore and Ignore all delete the ignored source items during this move; "
                "destination items are retained."
            )
        choices = {choice.value.replace("_", " "): choice for choice in Choice}
        order = (
            Choice.KEEP_BOTH,
            Choice.OVERWRITE,
            Choice.IGNORE,
            Choice.KEEP_BOTH_ALL,
            Choice.OVERWRITE_ALL,
            Choice.IGNORE_ALL,
            Choice.CANCEL,
        )
        choices.update((str(i), choice) for i, choice in enumerate(order, 1))
        while True:
            try:
                answer = input("Conflict choice [Cancel]: ").strip().casefold()
            except (EOFError, KeyboardInterrupt):
                return Choice.CANCEL
            if not answer:
                return Choice.CANCEL
            if answer in choices:
                return choices[answer]
            print("Choose one of the seven listed conflict decisions.")

    return decide


def can_prompt(args):
    return not args.yes and sys.stdin.isatty() and sys.stdout.isatty()


def run(args):
    prepared = adapter.prepare(args)
    if args.list_recovery:
        for operation in prepared.operations:
            print_operation(operation)
        if not prepared.operations:
            print("No recovery operations found.")
        return 0
    if prepared.plan is not None:
        print_preview(prepared.plan, prepared.action, dry_run=args.dry_run, verbose=args.verbose)
    if args.dry_run:
        for operation in prepared.matches:
            print("Matching incomplete operation (dry-run does not resume it):")
            print_operation(operation)
        return 1 if prepared.plan.failures else 0
    # --yes selects unattended execution: it bypasses initial confirmation only.
    interactive = can_prompt(args)
    confirmed = False
    if prepared.matches:
        operation = prepared.matches[0]
        print("Matching incomplete operation found:")
        print_operation(operation, placements=True)
        if not interactive:
            raise ValueError(
                "Existing operation requires explicit --resume; no new operation started"
            )
        if not confirm("Resume the existing operation?"):
            print_retained(operation.path)
            return 1
        prepared = replace(prepared, matches=(), recovery=operation, plan=None)
        confirmed = True
    elif prepared.recovery is not None:
        print_operation(prepared.recovery, placements=True)
    elif prepared.plan.failures or not prepared.plan.observations:
        raise ValueError("No valid executable reorganisation plan; resolve the reported failures")
    if not confirmed and not args.yes:
        if not interactive:
            raise ValueError("Initial confirmation unavailable; use --yes for unattended execution")
        if not confirm(
            "Resume the recorded operation?"
            if prepared.recovery
            else "Proceed with reorganisation?"
        ):
            if prepared.recovery:
                print_retained(prepared.recovery.path)
            else:
                print("Cancelled before execution; no recovery record created.")
            return 1
    authorise_cancelled = False
    if prepared.recovery is not None and prepared.recovery.data["cancelled"]:
        if not interactive:
            raise ValueError(
                "Cancelled operation requires explicit authorisation; "
                "rerun --resume without --yes in an interactive terminal"
            )
        authorise_cancelled = confirm("Explicitly authorise resuming this cancelled operation?")
        if not authorise_cancelled:
            print_retained(prepared.recovery.path)
            return 1
    action = prepared.recovery.action if prepared.recovery else prepared.action
    decide = conflict_decider(action) if interactive else None
    result = adapter.execute(
        prepared, initial_confirmed=True, authorise_cancelled=authorise_cancelled, decide=decide
    )
    if result.publication_requirements:
        print("Reduced publication requires separate explicit authorisation:")
        for capability in result.publication_requirements:
            print(f"Publication location: {display(capability.directory)}")
            print(display(capability.warning))
        if action == "move":
            print(
                "For moves, source removal is permitted only after mandatory verification succeeds."
            )
        if not interactive or not confirm("Authorise these reduced publication guarantees?"):
            print("Reduced publication not authorised; observations unchanged by this invocation.")
            print_retained(result.record)
            return 1
        # Continue the same operation and original settings through persistent recovery.
        prepared = replace(
            prepared, plan=None, matches=(), recovery=adapter.read_operation(result.record)
        )
        result = adapter.execute(
            prepared,
            initial_confirmed=True,
            authorise_cancelled=authorise_cancelled,
            decide=decide,
            allow_reduced_publication=True,
        )
    print_result(result, verbose=args.verbose)
    success = {"complete", "recovered", "previously_completed"}
    successful = (
        bool(result.items)
        and not result.cancelled
        and all(i.outcome in success for i in result.items)
    )
    finish_indexes(prepared, successful=successful, interactive=interactive, confirm=confirm)
    return 0 if successful else 1
