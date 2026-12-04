from email import policy
from email.parser import BytesParser

import pytest

from secret_santa.gift_ideas import make_gift_ideas_message
from secret_santa.people import Person


def test_one_reply_all_message_for_shared_inboxes_and_copies(household_w_notes):
    parent = "parent@example.invalid"
    shared = "shared@example.invalid"
    helper = "helper@example.invalid"
    people = [
        Person("Avery", "One", shared, household_w_notes, [parent, helper]),
        Person("Blair", "Two", shared, household_w_notes, [helper.upper()]),
        Person("Cam", "Three", parent, household_w_notes),
    ]

    message = make_gift_ideas_message("santa@example.invalid", iter(people))
    delivered = BytesParser(policy=policy.default).parsebytes(message.as_bytes())

    assert [a.addr_spec for a in delivered["To"].addresses] == [shared, parent]
    assert [a.addr_spec for a in delivered["Cc"].addresses] == [helper]
    assert delivered["Bcc"] is None
    assert delivered.get_content_type() == "multipart/alternative"
    plain, html = delivered.iter_parts()
    assert [plain.get_content_type(), html.get_content_type()] == [
        "text/plain",
        "text/html",
    ]
    assert "<strong>Reply All</strong>" in html.get_content()
    for part in (plain, html):
        body = part.get_content()
        for phrase in ("Reply All", "for yourself", "$30"):
            assert phrase in body
        for private_detail in ("Avery", "Blair", "Cam", household_w_notes.notes):
            assert private_detail not in body


def test_omits_cc_when_all_copy_addresses_are_participants(household):
    person = Person(
        "Avery",
        "One",
        "shared@example.invalid",
        household,
        ["Family <shared@example.invalid>"],
    )
    message = make_gift_ideas_message("santa@example.invalid", [person])

    assert message["Cc"] is None
    assert len(message["To"].addresses) == 1


@pytest.mark.parametrize(
    "address", ["one@example.invalid, two@example.invalid", "avery@"]
)
def test_requires_a_single_mailbox_for_each_roster_address(household, address):
    person = Person("Avery", "One", address, household)
    with pytest.raises(ValueError, match="Expected one email address"):
        make_gift_ideas_message("santa@example.invalid", [person])
