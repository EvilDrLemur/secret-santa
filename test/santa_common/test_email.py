import pytest

from secret_santa.assignment_email import make_email_content
from secret_santa.houses import Household
from secret_santa.people import Person


@pytest.fixture
def assignment():
    giver = Person(
        "Jo & Sam", "Example", "jo@example.invalid", Household("2 Oak St", "Town")
    )
    receiver = Person(
        "Blair <Bee>",
        "O'Neil",
        "blair&bee@example.invalid",
        Household("14 Elm & Oak Lane", 'Unit "West" <4>', "Use <porch> & ring"),
    )
    return giver, receiver


def test_make_email_content(assignment, snapshot):
    assert make_email_content(*assignment) == snapshot


def test_plain_mailing_label_and_note(assignment):
    plain = make_email_content(*assignment)["plain"]
    lines = [line.strip() for line in plain.splitlines()]
    name_line = "Blair <Bee> O'Neil"
    expected_label = [name_line, "14 Elm & Oak Lane", 'Unit "West" <4>']

    assert name_line in lines
    start = lines.index(name_line)
    assert lines[start : start + 3] == expected_label
    assert plain.endswith("Use <porch> & ring")
    assert "$30" in plain


def test_html_roster_text_is_escaped_once(assignment):
    html = make_email_content(*assignment)["html"]

    for fragment in (
        "<li><b><u>Special notes for this address:</u></b> Use &lt;porch&gt; &amp; ring</li>",
        "Hi, <b>Jo &amp; Sam</b>!",
        "assigned <b>Blair &lt;Bee&gt;</b> (blair&amp;bee@example.invalid)",
        "<b>Blair &lt;Bee&gt; O&#x27;Neil</b><br>",
        "<b>14 Elm &amp; Oak Lane</b><br>",
        "<b>Unit &quot;West&quot; &lt;4&gt;</b><br>",
        "<b>$30</b>",
    ):
        assert fragment in html


def test_no_note_ends_with_the_usual_gift_instructions(assignment):
    giver, receiver = assignment
    receiver.household.notes = None
    bodies = make_email_content(giver, receiver)

    assert bodies["plain"].rstrip().endswith("Merry Christmas!")
    html = bodies["html"]
    assert "Special notes for this address:" not in html
    final_instruction = (
        "double check shipping information before you send your gift.</li>"
    )
    assert final_instruction in html
    assert html.split(final_instruction, 1)[1].lstrip().startswith("</ul>")


def test_recipient_without_address_gets_in_person_instructions(assignment):
    giver, receiver = assignment
    receiver.household = Household("", " ", "Meet by <door>")

    bodies = make_email_content(giver, receiver)

    assert "Meet by <door>" in bodies["plain"]
    assert "Meet by &lt;door&gt;" in bodies["html"]
    assert "<blockquote>" not in bodies["html"]
    for body in bodies.values():
        assert "We're going to bring the gifts in-person." in body
        assert body.count("Blair") == 1
        assert "should you need to mail" not in body.lower()
        assert "$30" in body
        assert "address" not in body
        assert "If shipping" not in body
