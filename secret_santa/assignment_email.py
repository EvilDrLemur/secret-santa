"""Render Secret Santa assignments and build their email messages."""
import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from typing import Dict

from .people import Person

YEAR = datetime.datetime.now().year


def make_email_content(giver: Person, receiver: Person) -> Dict[str, str]:
    home = receiver.household
    has_address = bool(home.address_1.strip() or home.address_2.strip())
    if has_address:
        delivery_text = f"""We're going to bring the gifts in-person, but should you need to mail them...
    Their full address is: \n
    {receiver.first} {receiver.last}
    {home.address_1}
    {home.address_2}"""
        delivery_html = f"""We're going to bring the gifts in-person. Should you need to mail them, their full address is: <br>
        \n        <blockquote>
        <b>{escape(receiver.first)} {escape(receiver.last)}</b><br>
        <b>{escape(home.address_1)}</b><br>
        <b>{escape(home.address_2)}</b><br>
        </blockquote>"""
    else:
        delivery_text = f"Please bring your gift for {receiver.first} {receiver.last} to the exchange."
        delivery_html = escape(delivery_text)

    shipping_reminder = "If shipping, double check shipping information before you send your gift."
    text = f"""
    Hi, {giver.first}!

    You've been assigned {receiver.first} as your secret-Santa recipient.
    {delivery_text}
    
    Remember the price limit is $30!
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
    <html>
      <body>
        <p>Hi, <b>{escape(giver.first)}</b>!<br><br>
        <h2>🎁 Who? 🎁</h2>
        You've been assigned <b>{recipient_first_html}</b> ({escape(receiver.email)}) as your Secret Santa recipient. <br>
        {delivery_html}
        <h2>🎁 Details 🎁</h2>
        <ul>
        <li>The price limit is <b>$30</b></li>
        <li>We can start a big email thread with peoples' wish lists separately</li>
        <li>This is secret, don't spill who was assigned to you! 🙊</li>"""
    if has_address:
        html += f"\n        <li>{shipping_reminder}</li>"
    html += "\n    "
    if receiver.household.notes is not None:
        label = "Special notes for this address" if has_address else "Exchange notes"
        html += (
            f"<li><b><u>{label}:</u></b> "
            + escape(receiver.household.notes)
            + "</li>"
        )
    html += "</ul><br>🎄 Merry Christmas! 🎄</p></body></html>"

    return {"plain": text, "html": html}


def make_mime_message(
    sender_email: str, giver: Person, receiver: Person
) -> MIMEMultipart:
    message = MIMEMultipart("alternative")
    message[
        "Subject"
    ] = f"🎅 Pst {giver.first}, your {YEAR} Secret Santa pick is here! 🎅"
    message["From"] = sender_email
    message["To"] = giver.email

    # Optional CC of giver (if a kid needs to also give a gift but doesn't shop)
    if giver.cc is not None:
        message["CC"] = ",".join(
            giver.cc
        )  # Seems to work for multiple emails or single ones.

    email_content = make_email_content(giver, receiver)

    # Turn these into plain/html MIMEText objects
    part1 = MIMEText(email_content["plain"], "plain")
    part2 = MIMEText(email_content["html"], "html")

    # Add HTML/plain-text parts to MIMEMultipart message
    # The email client will try to render the last part first
    message.attach(part1)
    message.attach(part2)

    return message
