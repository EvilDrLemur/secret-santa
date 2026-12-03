"""Deliver pending assignments through Gmail and record each SMTP outcome."""

import getpass
import logging
import smtplib
import ssl

from .assignment_email import make_mime_message


def delivery_addresses(giver):
    return [giver.email, *(giver.cc or [])]


def send_pending(saved, pending, sender_email):
    password = getpass.getpass(
        f"Type email password for '{sender_email}' and press enter:"
    )
    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, context=ssl.create_default_context()
    ) as server:
        server.login(sender_email, password)
        for assignment in sorted(pending, key=lambda a: a.giver.household.address_1):
            giver = assignment.giver
            recipients = delivery_addresses(giver)
            message = make_mime_message(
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
