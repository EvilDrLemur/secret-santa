"""Draw Secret Santa assignments and deliver them by email."""

import argparse
import logging
import sqlite3
from pathlib import Path

from prettytable import PrettyTable

from . import matchmaker
from .delivery import delivery_addresses, send_pending
from .draw import open_draw
from .roster import load_roster

DEFAULT_ROSTER = Path("roster.json")


def _print_assignments(assignments):
    table = PrettyTable(["ID", "Giver", "Receiver", "Status"])
    for assignment in assignments:
        giver = assignment.giver
        addresses = ",".join(delivery_addresses(giver))
        table.add_row(
            [
                assignment.id,
                f"{giver} <{addresses}>",
                assignment.receiver,
                assignment.status,
            ]
        )
    print(table)


def _review_pending(saved, assignments, draw, sender_email):
    pending = [a for a in assignments if a.status == "pending"]
    if not pending:
        return
    can_reroll = saved.can_reroll()
    while True:
        choices = "[y] send / "
        if can_reroll:
            choices += "[r] reroll / "
        try:
            answer = input(
                f"Send pending emails for draw '{draw}' from {sender_email} "
                f"({len(pending)} total)? {choices}[N] save and exit: "
            ).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            answer = ""

        if answer in {"y", "yes"}:
            send_pending(saved, pending, sender_email)
            return
        if not can_reroll or answer not in {"r", "reroll"}:
            print("Send canceled. The pending assignments are saved for later.")
            return

        pairs = matchmaker.reroll_pairs([(a.giver, a.receiver) for a in pending])
        if pairs is None:
            print("This roster has only one valid draw. The assignments above are still saved.")
            can_reroll = False
        else:
            saved.replace_pairs(pairs)
            pending = saved.assignments()
            _print_assignments(pending)


def _resolve_uncertain(saved, assignments, assignment_id, status):
    assignment = next((a for a in assignments if a.id == assignment_id), None)
    if assignment is None or assignment.status != "uncertain":
        raise ValueError(f"Assignment {assignment_id} must be uncertain to resolve it.")
    saved.set_status(assignment_id, status)
    logging.info(
        "Assignment %s for %s is now %s.", assignment_id, assignment.giver, status
    )


def main(
    send_emails,
    sender_email=None,
    draw="default",
    *,
    roster_path=DEFAULT_ROSTER,
    confirm=None,
    retry=None,
):
    reviewing = confirm is not None or retry is not None
    try:
        if reviewing and (send_emails or (confirm is not None and retry is not None)):
            raise ValueError("Choose one of --send-emails, --confirm, or --retry.")
        if not reviewing and not sender_email:
            raise ValueError("Supply --sender-email for a preview or a send.")

        with open_draw(draw, create=not reviewing) as saved:
            assignments = saved.assignments()
            if reviewing:
                if confirm is not None:
                    _resolve_uncertain(saved, assignments, confirm, "confirmed")
                else:
                    _resolve_uncertain(saved, assignments, retry, "pending")
                return 0

            if not assignments:
                people = load_roster(roster_path)
                try:
                    pairs = matchmaker.make_pairs(people)
                except ValueError as exc:
                    raise ValueError(f"{roster_path}: {exc}") from exc
                saved.save_pairs(pairs)
                assignments = saved.assignments()

            _print_assignments(assignments)
            held = [str(a.id) for a in assignments if a.status == "uncertain"]
            if held:
                logging.warning(
                    "Review uncertain assignment(s) %s. Use --confirm ID after verifying receipt "
                    "or --retry ID after verifying non-delivery.",
                    ", ".join(held),
                )
            if not send_emails:
                logging.info("Preview of saved draw '%s'.", draw)
                return 0

            _review_pending(saved, assignments, draw, sender_email)
            return 1 if held else 0
    except (ValueError, OSError, sqlite3.Error) as error:
        logging.error("%s", error)
        return 1


def run_cli(argv=None, *, prog=None):
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)-8s [%(module)-12s] - %(message)s",
    )
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument(
        "-e", "--sender-email", help="Gmail address used to send the assignments."
    )
    parser.add_argument(
        "--draw", default="default", help="Local draw name (default: default)."
    )
    parser.add_argument(
        "--roster",
        metavar="PATH",
        type=Path,
        default=DEFAULT_ROSTER,
        help="JSON roster for a new draw (default: %(default)s in the working directory).",
    )
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--send-emails", action="store_true",
        help="Review the draw, reroll before delivery, or approve sending pending emails.",
    )
    actions.add_argument(
        "--confirm",
        type=int,
        metavar="ID",
        help="Mark a reviewed uncertain delivery confirmed.",
    )
    actions.add_argument(
        "--retry",
        type=int,
        metavar="ID",
        help="Queue a reviewed uncertain delivery for the next send.",
    )
    args = parser.parse_args(argv)
    if args.confirm is None and args.retry is None and not args.sender_email:
        parser.error("--sender-email is required for a preview or a send")
    return main(
        args.send_emails,
        args.sender_email,
        args.draw,
        roster_path=args.roster,
        confirm=args.confirm,
        retry=args.retry,
    )
