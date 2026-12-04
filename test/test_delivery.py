from contextlib import nullcontext
from email import message_from_string, policy
from smtplib import SMTPServerDisconnected
from unittest.mock import Mock

from secret_santa import delivery, main, matchmaker
from secret_santa.houses import Household
from secret_santa.people import Person


def attempted_messages(connection):
    return [
        message_from_string(call.args[2], policy=policy.default)
        for call in connection.sendmail.call_args_list
    ]


def test_interrupted_send_resumes_the_original_draw(monkeypatch, write_roster):
    roster = tuple(
        Person(
            name,
            "Example",
            f"{name}@example.invalid",
            Household(f"{name} St", "Town", household_id=f"home-{name}"),
            participant_id=f"person-{name}",
        )
        for name in ("Ada", "Ben", "Cy")
    )
    path = write_roster(roster, "winter.json")
    ada, ben, cy = roster
    original = [(ada, ben), (ben, cy), (cy, ada)]
    redraw = [(ada, cy), (ben, ada), (cy, ben)]
    make_pairs = Mock(side_effect=[original, redraw])
    monkeypatch.setattr(matchmaker, "make_pairs", make_pairs)
    approval = Mock(return_value="yes")
    monkeypatch.setattr("builtins.input", approval)
    monkeypatch.setattr(delivery.getpass, "getpass", lambda prompt: "test-password")

    interrupted = Mock(spec=delivery.smtplib.SMTP_SSL)
    interrupted.sendmail.side_effect = [{}, SMTPServerDisconnected("lost reply")]
    resumed = Mock(spec=delivery.smtplib.SMTP_SSL)
    resumed.sendmail.return_value = {}
    smtp = Mock(side_effect=[nullcontext(interrupted), nullcontext(resumed)])
    monkeypatch.setattr(delivery.smtplib, "SMTP_SSL", smtp)

    sender = "organizer@example.invalid"
    assert main(True, sender, roster_path=path) == 1
    assert [msg["To"] for msg in attempted_messages(interrupted)] == [
        ada.email,
        ben.email,
    ]

    path.unlink()
    assert main(True, sender, roster_path=path) == 1
    messages = attempted_messages(resumed)
    # Ada was accepted, Ben's outcome is unknown, and Cy was never attempted.
    assert [msg["To"] for msg in messages] == [cy.email]
    assert ada.email in messages[0].get_body(preferencelist=("html",)).get_content()
    make_pairs.assert_called_once_with(roster)
    assert approval.call_count == 2
