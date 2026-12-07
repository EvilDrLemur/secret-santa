"""Deliver draw emails through Gmail and record each SMTP outcome."""

import getpass
import logging
import smtplib
import ssl
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from email.headerregistry import AddressHeader, BaseHeader
from email.message import EmailMessage
from functools import partial

from .assignment_email import make_mime_message
from .draw import Assignment, Draw
from .people import Person
from .settings import DrawSettings


def delivery_addresses(giver: Person) -> list[str]:
    return [giver.email, *(giver.cc or [])]


@contextmanager
def _gmail_connection(sender_email: str) -> Iterator[smtplib.SMTP_SSL]:
    password = getpass.getpass(
        f"Type email password for '{sender_email}' and press enter:"
    )
    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, context=ssl.create_default_context()
    ) as server:
        server.login(sender_email, password)
        yield server


@dataclass(frozen=True)
class PreparedEmail:
    sender: str
    recipients: tuple[str, ...]
    raw: str


def _envelope_addresses(message: EmailMessage, field: str) -> tuple[str, ...]:
    header = message[field]
    if field == "Cc" and header is None:
        return ()
    if (
        not isinstance(header, BaseHeader)
        or header.defects
        or not isinstance(header, AddressHeader)
        or not header.addresses
    ):
        raise ValueError(f"A valid {field} email header is required before sending.")
    addresses = tuple(address.addr_spec for address in header.addresses)
    if any(not address.isascii() for address in addresses):
        raise ValueError(f"SMTP requires ASCII mailboxes in the {field} header.")
    return addresses


def _prepare(message: EmailMessage) -> PreparedEmail:
    (sender,) = _envelope_addresses(message, "From")
    recipients = _envelope_addresses(message, "To") + _envelope_addresses(message, "Cc")
    raw = message.as_string()
    if not raw.isascii():
        raise ValueError("The message could not be encoded for SMTP.")
    return PreparedEmail(sender, recipients, raw)


def _send_and_record(
    server: smtplib.SMTP_SSL,
    message: PreparedEmail,
    set_status: Callable[[str], None],
    delivery_id: int | str,
) -> None:
    # Once SMTP starts, a lost reply or process crash can hide acceptance.
    set_status("uncertain")
    try:
        refused = server.sendmail(message.sender, list(message.recipients), message.raw)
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


def send_pending(
    saved: Draw,
    pending: Iterable[Assignment],
    sender_email: str,
    settings: DrawSettings,
) -> None:
    batch = [
        (
            assignment,
            _prepare(
                make_mime_message(
                    sender_email, assignment.giver, assignment.receiver, settings
                )
            ),
        )
        for assignment in sorted(pending, key=lambda a: a.giver.household.address_1)
    ]
    if not batch:
        return
    with _gmail_connection(batch[0][1].sender) as server:
        for assignment, message in batch:
            _send_and_record(
                server,
                message,
                partial(saved.set_status, assignment.id),
                assignment.id,
            )
            logging.info(
                "SMTP accepted assignment %s for %s.", assignment.id, assignment.giver
            )


def send_gift_ideas(saved: Draw, message: EmailMessage) -> None:
    prepared = _prepare(message)
    with _gmail_connection(prepared.sender) as server:
        _send_and_record(
            server,
            prepared,
            saved.set_gift_ideas_status,
            "gift-ideas",
        )
        logging.info("SMTP accepted the group gift-ideas email.")
