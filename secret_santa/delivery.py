"""Deliver draw emails through Gmail and record each SMTP outcome."""

import getpass
import logging
import smtplib
import ssl
from contextlib import contextmanager
from email.message import EmailMessage
from functools import partial

from .assignment_email import make_mime_message


def delivery_addresses(giver):
    return [giver.email, *(giver.cc or [])]


@contextmanager
def _gmail_connection(sender_email):
    password = getpass.getpass(
        f"Type email password for '{sender_email}' and press enter:"
    )
    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, context=ssl.create_default_context()
    ) as server:
        server.login(sender_email, password)
        yield server


def _send_and_record(
    server, sender_email, recipients, message, set_status, delivery_id
):
    # Once SMTP starts, a lost reply or process crash can hide acceptance.
    set_status("uncertain")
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
        set_status("pending")
        raise
    except OSError:
        logging.warning(
            "Delivery %s is uncertain. Review it before requeuing.", delivery_id
        )
        raise

    if refused:
        raise smtplib.SMTPException(
            f"Delivery {delivery_id} needs review. SMTP refused: {', '.join(refused)}."
        )
    set_status("confirmed")


def send_pending(saved, pending, sender_email):
    with _gmail_connection(sender_email) as server:
        for assignment in sorted(pending, key=lambda a: a.giver.household.address_1):
            giver = assignment.giver
            recipients = delivery_addresses(giver)
            message = make_mime_message(
                sender_email, giver, assignment.receiver
            ).as_string()

            _send_and_record(
                server,
                sender_email,
                recipients,
                message,
                partial(saved.set_status, assignment.id),
                assignment.id,
            )
            logging.info("SMTP accepted assignment %s for %s.", assignment.id, giver)


def send_gift_ideas(saved, message: EmailMessage):
    sender_email = message["From"].addresses[0].addr_spec
    recipients = [
        address.addr_spec
        for field in ("To", "Cc")
        for header in message.get_all(field, [])
        for address in header.addresses
    ]
    with _gmail_connection(sender_email) as server:
        _send_and_record(
            server,
            sender_email,
            recipients,
            message.as_string(),
            saved.set_gift_ideas_status,
            "gift-ideas",
        )
        logging.info("SMTP accepted the group gift-ideas email.")
