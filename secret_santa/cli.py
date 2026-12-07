"""Draw Secret Santa assignments and deliver them by email."""

import argparse
import logging
import sqlite3
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, TypeAlias

from prettytable import PrettyTable

from . import delivery, matchmaker
from .assignment_email import make_mime_message
from .draw import Assignment, Draw, open_draw
from .email_preview import body_text, export_email_previews
from .gift_ideas import make_gift_ideas_message
from .mail import mailbox, participant_mailboxes
from .roster import load_roster
from .settings import DrawSettings, SettingsOverrides

DEFAULT_ROSTER = Path("roster.json")
ReviewTarget: TypeAlias = int | Literal["gift-ideas"]


class _Arguments(argparse.Namespace):
    sender_email: str | None
    draw: str
    roster: Path
    season: int | None
    gift_limit: Decimal | None
    assignment_subject: str | None
    gift_ideas_subject: str | None
    send_emails: bool
    send_gift_ideas: bool
    preview_emails: bool
    preview_gift_ideas: bool
    confirm: ReviewTarget | None
    retry: ReviewTarget | None


def _print_assignments(assignments: list[Assignment]) -> None:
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


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def _review_pending(
    saved: Draw,
    assignments: list[Assignment],
    draw: str,
    sender_email: str,
    settings: DrawSettings,
) -> None:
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
            delivery.send_pending(saved, pending, sender_email, settings)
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


def _review_gift_ideas(
    saved: Draw,
    assignments: list[Assignment],
    draw: str,
    sender_email: str,
    settings: DrawSettings,
) -> int:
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

    message = make_gift_ideas_message(
        sender_email, (a.giver for a in assignments), settings
    )
    for header in ("From", "To", "Cc", "Subject"):
        if header in message:
            print(f"{header}: {message[header]}")
    print()
    print(body_text(message, "plain"))
    if _ask(f"Send this group email for draw '{draw}'? [y/N] ") in {"y", "yes"}:
        delivery.send_gift_ideas(saved, message)
        print("Gift-ideas thread sent.")
    else:
        print("Group email canceled.")
    return 0


def _review_target(value: str) -> ReviewTarget:
    if value == "gift-ideas":
        return "gift-ideas"
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "use an assignment ID or 'gift-ideas'"
        ) from None


def _resolve_uncertain(
    saved: Draw, assignments: list[Assignment], target: ReviewTarget, status: str
) -> None:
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
    send_emails: bool,
    sender_email: str | None = None,
    draw: str = "default",
    *,
    roster_path: Path | str = DEFAULT_ROSTER,
    confirm: ReviewTarget | None = None,
    retry: ReviewTarget | None = None,
    send_gift_ideas: bool = False,
    preview_emails: bool = False,
    preview_gift_ideas: bool = False,
    settings: SettingsOverrides | None = None,
) -> int:
    reviewing = confirm is not None or retry is not None
    try:
        selected = (
            send_emails,
            send_gift_ideas,
            preview_emails,
            preview_gift_ideas,
            confirm is not None,
            retry is not None,
        )
        if sum(selected) > 1:
            raise ValueError("Choose one preview, send, confirm, or retry action.")
        if reviewing and settings:
            raise ValueError("Use email settings with a preview or a send.")
        if not reviewing:
            if not sender_email:
                raise ValueError("Supply --sender-email for a preview or a send.")
            mailbox(sender_email, "--sender-email")

        with open_draw(draw, create=not reviewing) as saved:
            assignments = saved.assignments()
            if confirm is not None:
                _resolve_uncertain(saved, assignments, confirm, "confirmed")
                return 0
            if retry is not None:
                _resolve_uncertain(saved, assignments, retry, "pending")
                return 0
            assert sender_email is not None

            overrides: SettingsOverrides = settings if settings is not None else {}
            stored = saved.email_settings() if assignments else None
            email_settings = DrawSettings(**overrides) if stored is None else stored
            if (
                stored is not None
                and overrides
                and replace(stored, **overrides) != stored
            ):
                raise ValueError(f"Email settings are already saved for draw '{draw}'.")

            if not assignments:
                people = load_roster(roster_path)
                try:
                    for person in people:
                        participant_mailboxes(person)
                    pairs = matchmaker.make_pairs(people)
                except ValueError as exc:
                    raise ValueError(f"{roster_path}: {exc}") from exc
                saved.save_pairs(pairs, email_settings)
                assignments = saved.assignments()
            elif stored is None and (any(selected) or overrides):
                saved.save_email_settings(email_settings)

            if preview_emails or preview_gift_ideas:
                if preview_emails:
                    messages = {
                        f"assignment-{a.id}": make_mime_message(
                            sender_email, a.giver, a.receiver, email_settings
                        )
                        for a in assignments
                    }
                else:
                    messages = {
                        "gift-ideas": make_gift_ideas_message(
                            sender_email, (a.giver for a in assignments), email_settings
                        )
                    }
                directory = export_email_previews(saved.path, messages)
                print(f"Email previews written to {directory}")
                return 0

            if send_gift_ideas:
                return _review_gift_ideas(
                    saved, assignments, draw, sender_email, email_settings
                )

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

            _review_pending(saved, assignments, draw, sender_email, email_settings)
            return 1 if held else 0
    except (ValueError, OSError, sqlite3.Error) as error:
        logging.error("%s", error)
        return 1


def _parse_gift_limit(value: str) -> Decimal:
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("enter an amount in dollars") from exc


def run_cli(argv: list[str] | None = None, *, prog: str | None = None) -> int:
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
    settings_group = parser.add_argument_group("email settings for a new draw")
    settings_group.add_argument(
        "--season",
        type=int,
        metavar="YEAR",
        help="Year used in the default email subjects.",
    )
    settings_group.add_argument(
        "--gift-limit",
        type=_parse_gift_limit,
        metavar="DOLLARS",
        help="Gift limit in both emails (default: 30).",
    )
    settings_group.add_argument(
        "--assignment-subject",
        metavar="TEXT",
        help="Custom subject for all assignment emails.",
    )
    settings_group.add_argument(
        "--gift-ideas-subject",
        metavar="TEXT",
        help="Custom subject for the group wish-list email.",
    )
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--preview-emails",
        action="store_true",
        help="Export the assignment emails as private .eml, .txt, and .html files.",
    )
    actions.add_argument(
        "--preview-gift-ideas",
        action="store_true",
        help="Export the group wish-list email as private .eml, .txt, and .html files.",
    )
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
    args = _Arguments()
    parser.parse_args(argv, namespace=args)
    if args.confirm is None and args.retry is None and not args.sender_email:
        parser.error("--sender-email is required for a preview or a send")
    settings: SettingsOverrides = {}
    if args.season is not None:
        settings["season"] = args.season
    if args.gift_limit is not None:
        settings["gift_limit"] = args.gift_limit
    if args.assignment_subject is not None:
        settings["assignment_subject"] = args.assignment_subject
    if args.gift_ideas_subject is not None:
        settings["gift_ideas_subject"] = args.gift_ideas_subject
    return main(
        args.send_emails,
        args.sender_email,
        args.draw,
        roster_path=args.roster,
        confirm=args.confirm,
        retry=args.retry,
        send_gift_ideas=args.send_gift_ideas,
        preview_emails=args.preview_emails,
        preview_gift_ideas=args.preview_gift_ideas,
        settings=settings,
    )
