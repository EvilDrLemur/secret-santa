"""Build the shared wish-list email for a saved Secret Santa draw."""

from collections.abc import Iterable
from email.message import EmailMessage
from email.policy import default
from email.utils import formatdate, make_msgid

from .assignment_email import YEAR
from .people import Person


def _mailbox(value):
    invalid = f"Expected one email address, got {value!r}."
    try:
        header = default.header_factory("To", value)
    except IndexError as exc:  # An incomplete addr-spec such as "alex@" on Python 3.11.
        raise ValueError(invalid) from exc
    if header.defects or len(header.addresses) != 1:
        raise ValueError(invalid)
    return header.addresses[0]


def _unique_mailboxes(addresses):
    unique = {}
    for value in addresses:
        mailbox = _mailbox(value)
        unique.setdefault(mailbox.addr_spec.casefold(), mailbox)
    return unique


def make_gift_ideas_message(
    sender_email: str, people: Iterable[Person]
) -> EmailMessage:
    people = tuple(people)
    to = _unique_mailboxes(person.email for person in people)
    copies = _unique_mailboxes(
        address for person in people for address in (person.cc or [])
    )

    sender = _mailbox(sender_email)
    message = EmailMessage()
    message["Subject"] = f"Our {YEAR} Secret Santa wish lists"
    message["From"] = sender
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain=sender.domain)
    message["To"] = list(to.values())
    cc = [address for key, address in copies.items() if key not in to]
    if cc:
        message["Cc"] = cc

    message.set_content("""Hi everyone!

Here's that wish list thread I mentioned! Hit Reply All with a couple of gift ideas for yourself. Links are fine too.

Remember the price limit is $30, and don't spill who you drew! 🙊

Merry Christmas!
""")
    message.add_alternative(
        """\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Secret Santa wish lists</title>
  </head>
  <body style="margin: 0; background-color: #f3efe6">
    <div style="padding: 20px 12px; font: 16px/1.5 Arial, sans-serif; color: #302f29">
      <div style="max-width: 560px; margin: 0 auto; border: 1px solid #dfd6c5; background-color: #fffdf7">
        <div style="padding: 20px 24px 24px; background-color: #204b3d; color: #fffdf7; text-align: center; border-bottom: 3px solid #c19a57">
          <div aria-hidden="true" style="font-size: 26px">🎁</div>
          <h1 style="margin: 6px 0 0; font: bold 30px/1.15 Georgia, serif">
            Secret Santa wish lists
          </h1>
        </div>
        <div style="padding: 24px">
          <p style="margin: 0 0 12px">Hi everyone!</p>
          <p style="margin: 0 0 16px">Here's that wish list thread I mentioned! Hit <strong>Reply All</strong>
            with a couple of gift ideas for yourself. Links are fine too.</p>
          <p style="margin: 0">Remember the price limit is <strong>$30</strong>, and don't spill who you drew! 🙊</p>
          <p style="margin: 20px 0 0; padding-top: 14px; border-top: 1px solid #dfd6c5; font: italic 22px Georgia, serif; color: #913b3d">
            <span aria-hidden="true">🎄</span> Merry Christmas! <span aria-hidden="true">🎄</span>
          </p>
        </div>
      </div>
    </div>
  </body>
</html>
""",
        subtype="html",
    )
    return message
