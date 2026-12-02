from contextlib import nullcontext, suppress
from email import message_from_string, policy
from multiprocessing import get_context
from smtplib import SMTPRecipientsRefused, SMTPServerDisconnected
from unittest.mock import Mock, patch

import pytest

import secret_santa
from santa_common.houses import Household
from santa_common.people import Person


SENDER = "organizer@example.invalid"


@pytest.fixture
def roster(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    people = tuple(
        Person(name, "Example", f"{name}@example.invalid", Household(name, "Town"))
        for name in ("Ada", "Ben")
    )
    monkeypatch.setattr(secret_santa, "EVERYONE", people)
    return people


@pytest.fixture
def smtp(monkeypatch):
    server = Mock(spec=secret_santa.smtplib.SMTP_SSL)
    server.sendmail.return_value = {}
    connect = Mock(return_value=nullcontext(server))
    monkeypatch.setattr(secret_santa.smtplib, "SMTP_SSL", connect)
    monkeypatch.setattr(secret_santa.getpass, "getpass", lambda prompt: "test-password")
    return connect, server


def preview(roster):
    # The child exits before the parent attempts delivery, as in separate CLI runs.
    with patch.object(secret_santa, "EVERYONE", roster), patch.object(
        secret_santa.smtplib, "SMTP_SSL", side_effect=AssertionError("SMTP in preview")
    ):
        assert secret_santa.main(False, SENDER, draw="family") == 0


def test_saved_preview_survives_restart_and_empty_roster(roster, smtp, monkeypatch):
    child = get_context("spawn").Process(target=preview, args=(roster,))
    child.start()
    child.join(15)
    if child.is_alive():
        child.kill()
        child.join()
        pytest.fail("Preview did not finish")
    assert child.exitcode == 0

    monkeypatch.setattr(secret_santa, "EVERYONE", ())
    connect, server = smtp
    assert secret_santa.main(True, SENDER, draw="family") == 0
    ada, ben = roster
    assert server.sendmail.call_count == 2
    for call, (giver, receiver) in zip(
        server.sendmail.call_args_list, [(ada, ben), (ben, ada)]
    ):
        message = message_from_string(call.args[2], policy=policy.default)
        assert message["To"] == giver.email
        assert (
            receiver.email in message.get_body(preferencelist=("html",)).get_content()
        )

    assert secret_santa.main(True, SENDER, draw="family") == 0
    connect.assert_called_once()
    assert server.sendmail.call_count == 2


@pytest.mark.parametrize(
    "cc",
    [
        None,
        ["parent@example.invalid"],
        ["parent@example.invalid", "helper@example.invalid"],
    ],
    ids=["no-cc", "one-cc", "two-cc"],
)
def test_smtp_envelope_matches_preview_and_cc_header(roster, smtp, capsys, cc):
    giver, _ = roster
    giver.cc = cc
    expected_by_giver = {p.email: [p.email, *(p.cc or [])] for p in roster}
    connect, server = smtp

    assert secret_santa.main(False, SENDER) == 0
    preview = capsys.readouterr().out
    for addresses in expected_by_giver.values():
        assert f"<{','.join(addresses)}>" in preview
    connect.assert_not_called()

    assert secret_santa.main(True, SENDER) == 0
    for call in server.sendmail.call_args_list:
        _, envelope, raw_message = call.args
        message = message_from_string(raw_message, policy=policy.default)
        expected = expected_by_giver.pop(str(message["To"]))
        cc_header = message["Cc"]
        header_addresses = (
            [a.addr_spec for a in cc_header.addresses] if cc_header else []
        )
        assert header_addresses == expected[1:]
        recipients = [envelope] if isinstance(envelope, str) else envelope
        assert sorted(recipients) == sorted(expected)
    assert not expected_by_giver


@pytest.mark.parametrize("decision", ["confirm", "retry"])
def test_review_uncertain_delivery_offline(roster, smtp, decision):
    ada, ben = roster
    connect, server = smtp
    server.sendmail.side_effect = [{}, SMTPServerDisconnected("lost reply")]
    with suppress(SMTPServerDisconnected):
        secret_santa.main(True, SENDER)
    assert [call.args[1] for call in server.sendmail.call_args_list] == [
        [ada.email],
        [ben.email],
    ]
    server.sendmail.side_effect = None

    assert secret_santa.main(True, SENDER) != 0  # Ben still needs review.
    assert secret_santa.main(False, SENDER, retry=1) != 0  # Ada was confirmed.
    assert secret_santa.main(False, SENDER, **{decision: 2}) == 0
    connect.assert_called_once()

    server.sendmail.reset_mock()
    assert secret_santa.main(True, SENDER) == 0
    if decision == "confirm":
        connect.assert_called_once()
        server.sendmail.assert_not_called()
    else:
        server.sendmail.assert_called_once()
        assert server.sendmail.call_args.args[1] == [ben.email]


def test_definitively_rejected_message_stays_pending(roster, smtp, monkeypatch):
    ada, ben = roster
    _, server = smtp
    refusal = SMTPRecipientsRefused({ben.email: (450, b"Mailbox unavailable")})
    server.sendmail.side_effect = [{}, refusal, {}]

    assert secret_santa.main(True, SENDER) != 0
    monkeypatch.setattr(secret_santa, "EVERYONE", ())
    assert secret_santa.main(True, SENDER) == 0

    assert [call.args[1] for call in server.sendmail.call_args_list] == [
        [ada.email],
        [ben.email],
        [ben.email],
    ]
    retried = message_from_string(
        server.sendmail.call_args.args[2], policy=policy.default
    )
    assert ada.email in retried.get_body(preferencelist=("html",)).get_content()


def test_partially_refused_cc_delivery_is_held_on_retry(roster, smtp):
    ada, ben = roster
    helper = "helper@example.invalid"
    ada.cc = [helper]
    _, server = smtp
    server.sendmail.side_effect = [{helper: (450, b"Mailbox unavailable")}, {}]

    assert secret_santa.main(True, SENDER) != 0
    server.sendmail.assert_called_once()

    assert secret_santa.main(True, SENDER) != 0
    envelopes = []
    for call in server.sendmail.call_args_list:
        recipients = call.args[1]
        envelopes.append(
            {recipients} if isinstance(recipients, str) else set(recipients)
        )
    assert envelopes == [{ada.email, helper}, {ben.email}]
    assert secret_santa.main(False, SENDER, confirm=1) == 0
