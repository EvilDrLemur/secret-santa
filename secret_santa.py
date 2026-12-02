"""Draw Secret Santa assignments and deliver them by email."""
import argparse
import getpass
import logging
import smtplib
import sqlite3
import ssl

from prettytable import PrettyTable

from santa_common import email, matchmaker
from santa_common.draw import open_draw
from santa_common.people import EVERYONE

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)-8s [%(module)-12s] - %(message)s",
)


def _delivery_addresses(giver):
    return [giver.email, *(giver.cc or [])]


def _print_assignments(assignments):
    table = PrettyTable(["ID", "Giver", "Receiver", "Status"])
    for assignment in assignments:
        giver = assignment.giver
        addresses = ",".join(_delivery_addresses(giver))
        table.add_row(
            [
                assignment.id,
                f"{giver} <{addresses}>",
                assignment.receiver,
                assignment.status,
            ]
        )
    print(table)


def _send_pending(saved, pending, sender_email):
    password = getpass.getpass(
        f"Type email password for '{sender_email}' and press enter:"
    )
    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, context=ssl.create_default_context()
    ) as server:
        server.login(sender_email, password)
        for assignment in sorted(pending, key=lambda a: a.giver.household.address_1):
            giver = assignment.giver
            recipients = _delivery_addresses(giver)
            message = email.make_mime_message(
                sender_email, giver, assignment.receiver
            ).as_string()

            # Once SMTP starts, a lost reply or process crash can hide acceptance.
            saved.set_status(assignment.id, "uncertain")
            try:
                refused = server.sendmail(sender_email, recipients, message)
            except (
                smtplib.SMTPRecipientsRefused,
                smtplib.SMTPSenderRefused,
                smtplib.SMTPDataError,
                smtplib.SMTPHeloError,
                smtplib.SMTPNotSupportedError,
            ):
                # An explicit rejection is safe to retry.
                saved.set_status(assignment.id, "pending")
                raise
            except OSError:
                logging.warning(
                    "Delivery %s is uncertain. Review it before requeuing.",
                    assignment.id,
                )
                raise

            if refused:
                raise smtplib.SMTPException(
                    f"Delivery {assignment.id} needs review. SMTP refused: {', '.join(refused)}."
                )
            saved.set_status(assignment.id, "confirmed")
            logging.info("SMTP accepted assignment %s for %s.", assignment.id, giver)


def _resolve_uncertain(saved, assignments, assignment_id, status):
    assignment = next((a for a in assignments if a.id == assignment_id), None)
    if assignment is None or assignment.status != "uncertain":
        raise ValueError(f"Assignment {assignment_id} must be uncertain to resolve it.")
    saved.set_status(assignment_id, status)
    logging.info(
        "Assignment %s for %s is now %s.", assignment_id, assignment.giver, status
    )


def main(send_emails, sender_email=None, draw="default", *, confirm=None, retry=None):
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
                if not EVERYONE:
                    raise ValueError(
                        "Populate santa_common.people.EVERYONE to start a new draw."
                    )
                saved.save_pairs(matchmaker.make_pairs(EVERYONE))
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

            pending = [a for a in assignments if a.status == "pending"]
            if pending:
                _send_pending(saved, pending, sender_email)
            return 1 if held else 0
    except (ValueError, OSError, sqlite3.Error) as error:
        logging.error("%s", error)
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-e", "--sender-email", help="Gmail address used to send the assignments."
    )
    parser.add_argument(
        "--draw", default="default", help="Local draw name (default: default)."
    )
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--send-emails", action="store_true", help="Send pending assignments."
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
    args = parser.parse_args()
    if args.confirm is None and args.retry is None and not args.sender_email:
        parser.error("--sender-email is required for a preview or a send")
    raise SystemExit(
        main(
            args.send_emails,
            args.sender_email,
            args.draw,
            confirm=args.confirm,
            retry=args.retry,
        )
    )
