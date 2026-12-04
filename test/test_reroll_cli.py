from contextlib import nullcontext
from email import message_from_string, policy
from pathlib import Path
from smtplib import SMTPServerDisconnected
from unittest.mock import Mock

import pytest

from secret_santa import delivery
from secret_santa.cli import run_cli
from secret_santa.draw import Draw
from secret_santa.houses import Household
from secret_santa.people import Person


SEND = ["--sender-email", "organizer@example.invalid", "--send-emails"]


@pytest.fixture
def people():
    return [
        Person(
            name,
            "Example",
            f"{name}@example.invalid",
            Household(name, "Town", household_id=f"home-{name}"),
            participant_id=name,
        )
        for name in ("Ada", "Ben", "Cy")
    ]


@pytest.fixture
def smtp(monkeypatch):
    server = Mock(spec=delivery.smtplib.SMTP_SSL)
    server.sendmail.return_value = {}
    connect = Mock(return_value=nullcontext(server))
    monkeypatch.setattr(delivery.smtplib, "SMTP_SSL", connect)
    monkeypatch.setattr(delivery.getpass, "getpass", Mock(return_value="test-password"))
    return server


def saved_rows():
    draw = Draw(Path(".secret-santa/draw-default.sqlite3"))
    return [
        [str(a.id), f"{a.giver} <{a.giver.email}>", str(a.receiver), a.status]
        for a in draw.assignments()
    ]


def displayed_rows(capsys):
    table = [
        [cell.strip() for cell in line.split("|")[1:-1]]
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("|")
    ]
    assert table[0] == ["ID", "Giver", "Receiver", "Status"]
    return table[1:]


def test_successive_rerolls_are_saved_before_prompt_and_survive_exit(
    write_roster,
    people,
    monkeypatch,
    capsys,
    smtp,
):
    path = write_roster(people)
    answers = iter(["R", "reroll", ""])
    displays = []

    def choose(prompt):
        assert "reroll" in prompt.lower()
        rows = displayed_rows(capsys)
        assert rows == saved_rows()
        if displays:
            assert rows != displays[-1]
        else:
            path.unlink()  # Every reroll must use the saved roster.
        displays.append(rows)
        delivery.getpass.getpass.assert_not_called()
        delivery.smtplib.SMTP_SSL.assert_not_called()
        return next(answers)

    monkeypatch.setattr("builtins.input", choose)
    assert run_cli(SEND) == 0
    assert len(displays) == 3

    assert run_cli(["--sender-email", "organizer@example.invalid"]) == 0
    assert displayed_rows(capsys) == displays[-1]
    delivery.smtplib.SMTP_SSL.assert_not_called()
    delivery.getpass.getpass.assert_not_called()


def test_approval_sends_only_the_latest_displayed_pairings(
    write_roster,
    people,
    monkeypatch,
    capsys,
    smtp,
):
    write_roster(people)
    displays = []
    answers = iter(["reroll", "YES"])

    def choose(prompt):
        displays.append(displayed_rows(capsys))
        delivery.getpass.getpass.assert_not_called()
        delivery.smtplib.SMTP_SSL.assert_not_called()
        return next(answers)

    monkeypatch.setattr("builtins.input", choose)
    assert run_cli(SEND) == 0
    original, approved = displays
    assert original != approved
    emails = {str(person): person.email for person in people}
    expected = {
        giver.email: emails[row[2]] for row, giver in zip(approved, people, strict=True)
    }
    assert len(expected) == len(people)
    for call in smtp.sendmail.call_args_list:
        _, envelope, raw = call.args
        message = message_from_string(raw, policy=policy.default)
        assert envelope == [str(message["To"])]
        html = message.get_body(preferencelist=("html",)).get_content()
        assert expected.pop(envelope[0]) in html
    assert not expected


@pytest.mark.parametrize("decision", ["r", "y"])
def test_only_valid_draw_offers_send_or_exit(
    write_roster,
    people,
    monkeypatch,
    capsys,
    smtp,
    decision,
):
    # Three separate households normally give two possible draws. Ada's
    # exclusion of Ben leaves just one.
    people[0].excluded_recipient_ids = ["Ben"]
    write_roster(people)
    choice = Mock(side_effect=["r", decision])
    monkeypatch.setattr("builtins.input", choice)
    assert run_cli(SEND) == 0
    assert choice.call_count == 2
    assert "one valid draw" in capsys.readouterr().out.lower()
    assert "reroll" not in choice.call_args.args[0].lower()
    if decision == "y":
        assert smtp.sendmail.call_count == len(people)
    else:
        assert all(row[3] == "pending" for row in saved_rows())
        delivery.getpass.getpass.assert_not_called()
        delivery.smtplib.SMTP_SSL.assert_not_called()


def test_requeued_delivery_does_not_unlock_reroll(
    write_roster, people, monkeypatch, smtp
):
    write_roster(people)
    choice = Mock(return_value="yes")
    monkeypatch.setattr("builtins.input", choice)
    smtp.sendmail.side_effect = SMTPServerDisconnected("lost first reply")
    assert run_cli(SEND) != 0
    assert "reroll" in choice.call_args.args[0].lower()
    smtp.sendmail.assert_called_once()
    assert run_cli(["--retry", "1"]) == 0
    before = saved_rows()
    assert all(row[3] == "pending" for row in before)

    choice.reset_mock()
    choice.return_value = "reroll"
    assert run_cli(SEND) == 0
    choice.assert_called_once()
    assert "reroll" not in choice.call_args.args[0].lower()
    assert saved_rows() == before
    delivery.getpass.getpass.assert_called_once()
    delivery.smtplib.SMTP_SSL.assert_called_once()
    smtp.sendmail.assert_called_once()
