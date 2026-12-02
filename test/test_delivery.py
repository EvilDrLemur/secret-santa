from contextlib import nullcontext, suppress
from email import message_from_string, policy
from smtplib import SMTPServerDisconnected
from unittest.mock import Mock

import secret_santa
from santa_common.houses import Household
from santa_common.people import Person


def attempted_messages(connection):
    return [
        message_from_string(call.args[2], policy=policy.default)
        for call in connection.sendmail.call_args_list
    ]


def test_interrupted_send_resumes_the_original_draw(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    roster = tuple(
        Person(
            name, "Example", f"{name}@example.invalid", Household(f"{name} St", "Town")
        )
        for name in ("Ada", "Ben", "Cy")
    )
    ada, ben, cy = roster
    original = [(ada, ben), (ben, cy), (cy, ada)]
    redraw = [(ada, cy), (ben, ada), (cy, ben)]
    make_pairs = Mock(side_effect=[original, redraw])
    monkeypatch.setattr(secret_santa, "EVERYONE", roster)
    monkeypatch.setattr(secret_santa.matchmaker, "make_pairs", make_pairs)
    monkeypatch.setattr(secret_santa.getpass, "getpass", lambda prompt: "test-password")

    interrupted = Mock(spec=secret_santa.smtplib.SMTP_SSL)
    interrupted.sendmail.side_effect = [{}, SMTPServerDisconnected("lost reply")]
    resumed = Mock(spec=secret_santa.smtplib.SMTP_SSL)
    resumed.sendmail.return_value = {}
    smtp = Mock(side_effect=[nullcontext(interrupted), nullcontext(resumed)])
    monkeypatch.setattr(secret_santa.smtplib, "SMTP_SSL", smtp)

    sender = "organizer@example.invalid"
    with suppress(SMTPServerDisconnected):
        secret_santa.main(send_emails=True, sender_email=sender)
    assert [msg["To"] for msg in attempted_messages(interrupted)] == [
        ada.email,
        ben.email,
    ]

    secret_santa.main(send_emails=True, sender_email=sender)
    messages = attempted_messages(resumed)
    # Ada was accepted, Ben's outcome is unknown, and Cy was never attempted.
    assert [msg["To"] for msg in messages] == [cy.email]
    assert ada.email in messages[0].get_body(preferencelist=("html",)).get_content()
    make_pairs.assert_called_once_with(roster)
