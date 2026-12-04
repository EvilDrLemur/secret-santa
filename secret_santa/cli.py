"""Draw Secret Santa assignments and deliver them by email."""

import argparse
import logging
import sqlite3
from pathlib import Path

from prettytable import PrettyTable

from . import delivery, matchmaker
from .draw import open_draw
from .gift_ideas import make_gift_ideas_message
from .roster import load_roster

DEFAULT_ROSTER = Path("roster.json")


def _print_assignments(assignments):
    table = PrettyTable(["ID", "Giver", "Receiver", "Status"])
    for assignment in assignments:
        giver = assignment.giver
        addresses = ",".join(delivery.delivery_addresses(giver))
        table.add_row(
            [
                assignment.id,
                f"{giver} <{addresses}>",
                assignment.receiver,
                assignment.status,
            ]
        )
    print(table)


def _ask(prompt):
    try:
        return input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def _review_pending(saved, assignments, draw, sender_email):
    pending = [a for a in assignments if a.status == "pending"]
    if not pending:
        return
    can_reroll = saved.can_reroll()
    while True:
        choices = "[y] send / "
        if can_reroll:
            choices += "[r] reroll / "
        answer = _ask(
            f"Send pending emails for draw '{draw}' from {sender_email} "
            f"({len(pending)} total)? {choices}[N] save and exit: "
        )

        if answer in {"y", "yes"}:
            delivery.send_pending(saved, pending, sender_email)
            return
        if not can_reroll or answer not in {"r", "reroll"}:
            print("Send canceled. The pending assignments are saved for later.")
            return

        pairs = matchmaker.reroll_pairs([(a.giver, a.receiver) for a in pending])
        if pairs is None:
            print(
                "This roster has only one valid draw. The assignments above are still saved."
            )
            can_reroll = False
        else:
            saved.replace_pairs(pairs)
            pending = saved.assignments()
            _print_assignments(pending)


def _review_gift_ideas(saved, assignments, draw, sender_email):
    status = saved.gift_ideas_status()
    if status == "confirmed":
        print(f"The gift-ideas thread for draw '{draw}' has already been sent.")
        return 0
    if status == "uncertain":
        logging.warning(
            "Check whether the gift-ideas email arrived. Use --confirm gift-ideas "
            "after verifying receipt or --retry gift-ideas after verifying non-delivery."
        )
        return 1

    message = make_gift_ideas_message(sender_email, [a.giver for a in assignments])
    for header in ("From", "To", "Cc", "Subject"):
        if header in message:
            print(f"{header}: {message[header]}")
    print()
    print(message.get_body(preferencelist=("plain",)).get_content())
    if _ask(f"Send this group email for draw '{draw}'? [y/N] ") in {"y", "yes"}:
        delivery.send_gift_ideas(saved, message)
        print("Gift-ideas thread sent.")
    else:
        print("Group email canceled.")
    return 0


def _review_target(value):
    if value == "gift-ideas":
        return value
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "use an assignment ID or 'gift-ideas'"
        ) from None


def _resolve_uncertain(saved, assignments, target, status):
    if target == "gift-ideas":
        if saved.gift_ideas_status() != "uncertain":
            raise ValueError("The gift-ideas delivery must be uncertain to resolve it.")
        saved.set_gift_ideas_status(status)
        logging.info("Gift-ideas delivery is now %s.", status)
        return
    assignment = next((a for a in assignments if a.id == target), None)
    if assignment is None or assignment.status != "uncertain":
        raise ValueError(f"Assignment {target} must be uncertain to resolve it.")
    saved.set_status(target, status)
    logging.info("Assignment %s for %s is now %s.", target, assignment.giver, status)


def main(
    send_emails,
    sender_email=None,
    draw="default",
    *,
    roster_path=DEFAULT_ROSTER,
    confirm=None,
    retry=None,
    send_gift_ideas=False,
):
    reviewing = confirm is not None or retry is not None
    try:
        selected = (
            send_emails,
            send_gift_ideas,
            confirm is not None,
            retry is not None,
        )
        if sum(bool(action) for action in selected) > 1:
            raise ValueError(
                "Choose one of --send-emails, --send-gift-ideas, --confirm, or --retry."
            )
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

            if send_gift_ideas:
                return _review_gift_ideas(saved, assignments, draw, sender_email)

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
        "-e", "--sender-email", help="Gmail address used to send email."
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
        "--send-emails",
        action="store_true",
        help="Review the draw, reroll before delivery, or approve sending pending emails.",
    )
    actions.add_argument(
        "--send-gift-ideas",
        action="store_true",
        help="Review and send one Reply All gift-ideas email to everyone in the draw.",
    )
    actions.add_argument(
        "--confirm",
        type=_review_target,
        metavar="ID|gift-ideas",
        help="Mark an uncertain assignment or gift-ideas delivery confirmed.",
    )
    actions.add_argument(
        "--retry",
        type=_review_target,
        metavar="ID|gift-ideas",
        help="Requeue an uncertain assignment or gift-ideas delivery.",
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
        send_gift_ideas=args.send_gift_ideas,
    )
