"""Parse mailboxes with Python's email library and build transport-ready messages."""

from email.errors import HeaderParseError
from email.headerregistry import Address, AddressHeader, BaseHeader
from email.message import EmailMessage
from email.policy import SMTP

from .people import Person

MAIL_POLICY = SMTP.clone(cte_type="7bit")


def mailbox(value: str, field: str) -> Address:
    error = f"Expected one email address for {field}, got {value!r}."
    message = EmailMessage(policy=MAIL_POLICY)
    try:
        message["To"] = value
        header = message["To"]
    except (HeaderParseError, IndexError, ValueError) as exc:
        raise ValueError(error) from exc
    # The header registry combines AddressHeader with BaseHeader at runtime.
    if (
        not isinstance(header, BaseHeader)
        or header.defects
        or not isinstance(header, AddressHeader)
        or len(header.addresses) != 1
        or any(group.display_name is not None for group in header.groups)
    ):
        raise ValueError(error)
    (address,) = header.addresses
    if not address.addr_spec.isascii():
        raise ValueError(f"SMTP requires an ASCII mailbox for {field}, got {value!r}.")
    return address


def participant_mailboxes(person: Person) -> tuple[Address, tuple[Address, ...]]:
    label = person.participant_id or str(person)
    return mailbox(person.email, f"{label}.email"), tuple(
        mailbox(value, f"{label}.cc[{index}]")
        for index, value in enumerate(person.cc or ())
    )
