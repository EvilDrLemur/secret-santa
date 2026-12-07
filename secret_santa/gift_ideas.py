"""Build the shared wish-list email for a saved Secret Santa draw."""

from collections.abc import Iterable
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from .mail import MAIL_POLICY, mailbox, participant_mailboxes
from .people import Person
from .settings import DrawSettings


def _unique_mailboxes(addresses: Iterable[Address]) -> dict[str, Address]:
    unique: dict[str, Address] = {}
    for address in addresses:
        unique.setdefault(address.addr_spec.casefold(), address)
    return unique


def make_gift_ideas_message(
    sender_email: str, people: Iterable[Person], settings: DrawSettings | None = None
) -> EmailMessage:
    settings = settings or DrawSettings()
    gift_limit = settings.formatted_limit
    mailboxes = [participant_mailboxes(person) for person in people]
    to = _unique_mailboxes(address for address, _ in mailboxes)
    copies = _unique_mailboxes(copy for _, addresses in mailboxes for copy in addresses)

    sender = mailbox(sender_email, "--sender-email")
    message = EmailMessage(policy=MAIL_POLICY)
    message["Subject"] = settings.gift_ideas_subject or (
        f"Our {settings.season} Secret Santa wish lists"
    )
    message["From"] = sender
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain=sender.domain)
    message["To"] = list(to.values())
    cc = [address for key, address in copies.items() if key not in to]
    if cc:
        message["Cc"] = cc

    message.set_content(f"""Hi everyone!

Here's that wish list thread I mentioned! Hit Reply All with a couple of gift ideas for yourself. Links are fine too.

Remember the price limit is {gift_limit}, and don't spill who you drew! 🙊

Merry Christmas!
""")
    message.add_alternative(
        f"""\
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
          <p style="margin: 0">Remember the price limit is <strong>{gift_limit}</strong>, and don't spill who you drew! 🙊</p>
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
