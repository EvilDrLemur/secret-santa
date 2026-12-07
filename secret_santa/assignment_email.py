"""Render Secret Santa assignments and build their email messages."""

from email.message import EmailMessage
from html import escape
from typing import TypedDict

from .mail import MAIL_POLICY, mailbox, participant_mailboxes
from .people import Person
from .settings import DrawSettings


class EmailContent(TypedDict):
    plain: str
    html: str


def make_email_content(
    giver: Person, receiver: Person, settings: DrawSettings | None = None
) -> EmailContent:
    settings = settings or DrawSettings()
    gift_limit = settings.formatted_limit
    home = receiver.household
    has_address = bool(home.address_1.strip() or home.address_2.strip())
    exchange = "We're going to bring the gifts in-person"
    if has_address:
        delivery_text = f"""{exchange}, but should you need to mail them...
    Their full address is: \n
    {receiver.first} {receiver.last}
    {home.address_1}
    {home.address_2}"""
        delivery_html = f"""{exchange}. Should you need to mail them, their full address is: <br>
        \n        <blockquote>
        <b>{escape(receiver.first)} {escape(receiver.last)}</b><br>
        <b>{escape(home.address_1)}</b><br>
        <b>{escape(home.address_2)}</b><br>
        </blockquote>"""
    else:
        delivery_text = f"{exchange}."
        delivery_html = delivery_text

    shipping_reminder = (
        "If shipping, double check shipping information before you send your gift."
    )
    text = f"""
    Hi, {giver.first}!

    You've been assigned {receiver.first} as your secret-Santa recipient.
    {delivery_text}
    
    Remember the price limit is {gift_limit}!
    We can start a big email thread with peoples' wish lists separately.
    This is secret, don't spill who was assigned to you! 🙊"""
    if has_address:
        text += f"\n    {shipping_reminder}"
    text += """

    Merry Christmas!
    """
    if receiver.household.notes is not None:
        text += "\n\n" + receiver.household.notes

    # ----------------- HTML -----------------
    recipient_first_html = escape(receiver.first)
    html = f"""\
    <!doctype html>
    <html lang="en">
      <head><meta charset="utf-8"></head>
      <body>
        <p>Hi, <b>{escape(giver.first)}</b>!<br><br>
        <h2>🎁 Who? 🎁</h2>
        You've been assigned <b>{recipient_first_html}</b> ({escape(receiver.email)}) as your Secret Santa recipient. <br>
        {delivery_html}
        <h2>🎁 Details 🎁</h2>
        <ul>
        <li>The price limit is <b>{gift_limit}</b></li>
        <li>We can start a big email thread with peoples' wish lists separately</li>
        <li>This is secret, don't spill who was assigned to you! 🙊</li>"""
    if has_address:
        html += f"\n        <li>{shipping_reminder}</li>"
    html += "\n    "
    if receiver.household.notes is not None:
        label = "Special notes for this address" if has_address else "Exchange notes"
        html += (
            f"<li><b><u>{label}:</u></b> " + escape(receiver.household.notes) + "</li>"
        )
    html += "</ul><br>🎄 Merry Christmas! 🎄</p></body></html>"

    return {"plain": text, "html": html}


def make_mime_message(
    sender_email: str,
    giver: Person,
    receiver: Person,
    settings: DrawSettings | None = None,
) -> EmailMessage:
    settings = settings or DrawSettings()
    recipient, copies = participant_mailboxes(giver)
    mailbox(receiver.email, f"{receiver.participant_id or receiver}.email")
    message = EmailMessage(policy=MAIL_POLICY)
    message["Subject"] = settings.assignment_subject or (
        f"🎅 Pst {giver.first}, your {settings.season} Secret Santa pick is here! 🎅"
    )
    message["From"] = mailbox(sender_email, "--sender-email")
    message["To"] = recipient
    if copies:
        message["Cc"] = copies

    email_content = make_email_content(giver, receiver, settings)
    message.set_content(email_content["plain"])
    message.add_alternative(email_content["html"], subtype="html")
    return message
