import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing, nullcontext
from dataclasses import replace
from decimal import Decimal
from email import message_from_bytes, message_from_string, policy
from pathlib import Path
from smtplib import SMTPRecipientsRefused, SMTPServerDisconnected
from unittest.mock import Mock

import pytest

from secret_santa import delivery, main
from secret_santa.cli import run_cli as run_in_process
from secret_santa.draw import Draw
from secret_santa.houses import Household
from secret_santa.people import Person
from secret_santa.settings import DrawSettings


SENDER = "organizer@example.invalid"
ROOT_LAUNCHER = Path(__file__).resolve().parents[1] / "secret_santa.py"


@pytest.fixture
def roster(write_roster):
    people = tuple(
        Person(
            name,
            "Example",
            f"{name}@example.invalid",
            Household(name, "Town", household_id=f"home-{name}"),
            participant_id=f"person-{name}",
        )
        for name in ("Ada", "Ben")
    )
    write_roster(people)
    return people


@pytest.fixture
def approval(monkeypatch):
    answer = Mock(return_value="yes")
    monkeypatch.setattr("builtins.input", answer)
    return answer


@pytest.fixture
def smtp(monkeypatch, approval):
    server = Mock(spec=delivery.smtplib.SMTP_SSL)
    server.sendmail.return_value = {}
    connect = Mock(return_value=nullcontext(server))
    monkeypatch.setattr(delivery.smtplib, "SMTP_SSL", connect)
    monkeypatch.setattr(delivery.getpass, "getpass", Mock(return_value="test-password"))
    return connect, server


@pytest.mark.parametrize(
    ("invalid_field", "expected_error", "send_emails"),
    [
        ("participant_id", "person-Ada", False),
        ("participant_id", "person-Ada", True),
        ("household", "eligible recipients", True),
        ("cc", "participants[1].cc", True),
        ("excluded_recipient_ids", "participants[1].excluded_recipient_ids", True),
    ],
)
def test_invalid_roster_stops_new_draw_before_delivery(
    roster,
    write_roster,
    smtp,
    tmp_path,
    caplog,
    invalid_field,
    expected_error,
    send_emails,
):
    ada, ben = roster
    invalid_values = {
        "participant_id": ada.participant_id,
        "household": ada.household,
        "cc": "copy@example.invalid",
        "excluded_recipient_ids": "person-Ada",
    }
    invalid_ben = replace(ben, **{invalid_field: invalid_values[invalid_field]})
    path = write_roster([ada, invalid_ben], "winter.json")

    assert main(send_emails, SENDER, draw="winter", roster_path=path) != 0
    assert str(path) in caplog.text and expected_error in caplog.text
    connect, _ = smtp
    connect.assert_not_called()
    delivery.getpass.getpass.assert_not_called()
    assert not (tmp_path / ".secret-santa" / "draw-winter.sqlite3").exists()

    write_roster(roster, "winter.json")
    assert main(False, SENDER, draw="winter", roster_path=path) == 0


def preview_rows(output):
    table = [
        [cell.strip() for cell in line.split("|")[1:-1]]
        for line in output.splitlines()
        if line.startswith("|")
    ]
    assert table[0] == ["ID", "Giver", "Receiver", "Status"]
    return table[1:]


@pytest.mark.parametrize(
    "decision",
    ["no", "", "maybe", EOFError(), KeyboardInterrupt()],
    ids=["no", "blank", "unrecognized", "eof", "interrupted"],
)
def test_cancel_send_after_table_preserves_pending_draw(
    roster,
    smtp,
    approval,
    capsys,
    tmp_path,
    decision,
):
    ada, ben = roster
    connect, server = smtp

    def decide(prompt):
        assert "default" in prompt and SENDER in prompt and "2" in prompt
        assert preview_rows(capsys.readouterr().out) == [
            ["1", f"{ada} <{ada.email}>", str(ben), "pending"],
            ["2", f"{ben} <{ben.email}>", str(ada), "pending"],
        ]
        connect.assert_not_called()
        delivery.getpass.getpass.assert_not_called()
        if isinstance(decision, BaseException):
            raise decision
        return decision

    approval.side_effect = decide
    assert main(True, SENDER) == 0

    approval.assert_called_once()
    connect.assert_not_called()
    server.sendmail.assert_not_called()
    delivery.getpass.getpass.assert_not_called()
    assignments = Draw(
        tmp_path / ".secret-santa" / "draw-default.sqlite3"
    ).assignments()
    assert [a.status for a in assignments] == ["pending", "pending"]


def test_new_draw_reads_and_saves_directed_exclusion(roster, write_roster, tmp_path):
    ada, ben = roster
    cam = Person(
        "Cam",
        "Example",
        "cam@example.invalid",
        Household("", "", household_id="home-Cam"),
        participant_id="person-Cam",
        excluded_recipient_ids=[ben.participant_id],
    )
    write_roster([ada, ben, cam])
    assert main(False, SENDER) == 0

    saved = Draw(tmp_path / ".secret-santa" / "draw-default.sqlite3").assignments()
    assert saved[2].giver.excluded_recipient_ids == [ben.participant_id]
    assert saved[2].receiver == ada
    assert saved[1].receiver == cam


def test_preview_lists_each_giver_and_receiver_with_a_shared_inbox(
    write_roster, smtp, capsys
):
    elm = Household("1 Elm St", "Town", household_id="elm")
    oak = Household("2 Oak St", "Town", household_id="oak")
    shared = "family@example.invalid"
    people = (
        Person("Avery", "Example", shared, elm, participant_id="p1"),
        Person("Blair", "Example", shared, elm, participant_id="p2"),
        Person("Cory", "Example", "cory@example.invalid", oak, participant_id="p3"),
        Person("Drew", "Example", "drew@example.invalid", oak, participant_id="p4"),
    )
    write_roster(people)
    assert main(False, SENDER) == 0

    rows = preview_rows(capsys.readouterr().out)
    assert [giver for _, giver, _, _ in rows] == [
        f"{person} <{person.email}>" for person in people
    ]
    assert sorted(receiver for _, _, receiver, _ in rows) == sorted(map(str, people))
    connect, _ = smtp
    connect.assert_not_called()
    delivery.getpass.getpass.assert_not_called()


def run_cli(*args):
    # Make the source package available when a subprocess runs from a draw directory.
    return subprocess.run(
        [sys.executable, *args],
        env={**os.environ, "PYTHONPATH": str(ROOT_LAUNCHER.parent)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=15,
    )


def cli_preview(draw, *options, launcher=(ROOT_LAUNCHER,)):
    result = run_cli(*launcher, "--sender-email", SENDER, "--draw", draw, *options)
    result.check_returncode()
    return preview_rows(result.stdout)


def test_module_help_from_package_source_directory(monkeypatch):
    monkeypatch.chdir(ROOT_LAUNCHER.parent / "secret_santa")
    result = run_cli("-m", "secret_santa", "--help")
    result.check_returncode()
    assert "--roster PATH" in result.stdout


def test_both_launchers_select_a_roster_and_reopen_each_others_draw(
    roster, write_roster
):
    module = ("-m", "secret_santa")
    original = cli_preview("family")
    ada, ben = roster
    assert original == [
        ["1", f"{ada} <{ada.email}>", str(ben), "pending"],
        ["2", f"{ben} <{ben.email}>", str(ada), "pending"],
    ]

    winter = [
        replace(person, last="Winter", email=f"{person.first}.winter@example.invalid")
        for person in roster
    ]
    write_roster(winter, "exchanges/winter.json")
    alternative = cli_preview(
        "winter", "--roster", "exchanges/winter.json", launcher=module
    )
    assert [giver for _, giver, _, _ in alternative] == [
        f"{person} <{person.email}>" for person in winter
    ]

    write_roster(winter)
    assert cli_preview("family", launcher=module) == original
    assert (
        cli_preview("family", "--roster", "missing.json", launcher=module) == original
    )
    assert cli_preview("winter", "--roster", "missing.json") == alternative


@pytest.mark.parametrize(
    "launcher", [(ROOT_LAUNCHER,), ("-m", "secret_santa")], ids=["root", "module"]
)
def test_preview_without_sender_reports_usage_error(launcher, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = run_cli(*launcher, "--draw", "family")
    assert result.returncode == 2
    assert "--sender-email is required for a preview or a send" in result.stderr
    assert not (tmp_path / ".secret-santa").exists()


def test_saved_preview_survives_restart_and_missing_roster(
    roster, smtp, approval, tmp_path
):
    cli_preview("family")
    (tmp_path / "roster.json").unlink()
    connect, server = smtp
    approval.return_value = "Y"
    assert main(True, SENDER, draw="family") == 0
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

    assert main(True, SENDER, draw="family") == 0
    connect.assert_called_once()
    approval.assert_called_once()
    assert server.sendmail.call_count == 2


def test_start_one_group_thread_after_invitations(
    roster, smtp, approval, capsys, tmp_path
):
    connect, server = smtp
    assert main(True, SENDER) == 0
    (tmp_path / "roster.json").unlink()
    capsys.readouterr()
    server.sendmail.reset_mock()
    command = ["--send-gift-ideas", "--sender-email", SENDER]

    approval.return_value = ""
    assert run_in_process(command) == 0
    preview = capsys.readouterr().out
    assert all(person.email in preview for person in roster)
    assert "reply all" in preview.lower()
    assert "Receiver" not in preview
    connect.assert_called_once()  # Only the earlier invitation batch connected.

    approval.return_value = "yes"
    assert run_in_process(command) == 0
    assert run_in_process(command) == 0
    server.sendmail.assert_called_once()
    assert server.sendmail.call_args.args[1] == [person.email for person in roster]
    assert connect.call_count == 2


@pytest.mark.parametrize("decision", ["confirm", "retry"])
def test_resolve_uncertain_group_email_offline(roster, smtp, decision, tmp_path):
    connect, server = smtp
    command = ["--send-gift-ideas", "--sender-email", SENDER]
    server.sendmail.side_effect = SMTPServerDisconnected("lost reply")
    assert run_in_process(command) == 1
    assert run_in_process(command) == 1
    assert run_in_process([f"--{decision}", "gift-ideas"]) == 0
    connect.assert_called_once()
    server.sendmail.side_effect = None
    assert run_in_process(command) == 0
    assert server.sendmail.call_count == (2 if decision == "retry" else 1)
    saved = Draw(tmp_path / ".secret-santa" / "draw-default.sqlite3")
    assert all(a.status == "pending" for a in saved.assignments())
    assert saved.can_reroll()


@pytest.mark.parametrize(
    "cc",
    [
        None,
        ["parent@example.invalid"],
        ["parent@example.invalid", "helper@example.invalid"],
    ],
    ids=["no-cc", "one-cc", "two-cc"],
)
def test_smtp_envelope_matches_preview_and_cc_header(
    roster, write_roster, smtp, capsys, cc
):
    giver, _ = roster
    giver.cc = cc
    write_roster(roster)
    expected_by_giver = {p.email: [p.email, *(p.cc or [])] for p in roster}
    connect, server = smtp

    assert main(False, SENDER) == 0
    preview = capsys.readouterr().out
    for addresses in expected_by_giver.values():
        assert f"<{','.join(addresses)}>" in preview
    connect.assert_not_called()

    assert main(True, SENDER) == 0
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


def test_offline_exports_match_the_messages_sent(
    roster, write_roster, smtp, approval, tmp_path
):
    ada, _ = roster
    ada.email = "Ada Example <ada@example.invalid>"
    ada.cc = ["Helper <helper@example.invalid>"]
    path = write_roster(roster)
    sender = f"Organizer <{SENDER}>"
    common = ("--draw", "winter", "--sender-email", sender)
    settings = DrawSettings(
        season=2025,
        gift_limit=Decimal("42.50"),
        assignment_subject="Your winter match 🎁",
        gift_ideas_subject="Share your winter wish list 🎁",
    )
    result = run_cli(
        "-m",
        "secret_santa",
        *common,
        "--preview-emails",
        "--season",
        "2025",
        "--gift-limit",
        "42.50",
        "--assignment-subject",
        settings.assignment_subject,
        "--gift-ideas-subject",
        settings.gift_ideas_subject,
    )
    assert result.returncode == 0, result.stderr
    path.unlink()
    assert run_in_process([*common, "--preview-gift-ideas"]) == 0
    connect, server = smtp
    approval.assert_not_called()
    delivery.getpass.getpass.assert_not_called()
    connect.assert_not_called()
    saved = Draw(tmp_path / ".secret-santa" / "draw-winter.sqlite3")
    assert saved.email_settings() == settings
    assert all(a.status == "pending" for a in saved.assignments())
    assert saved.gift_ideas_status() == "pending"

    exported = []
    for path in sorted(saved.path.parent.glob("draw-winter-preview-*/*.eml")):
        if os.name == "posix":
            assert path.parent.stat().st_mode & 0o777 == 0o700
        message = message_from_bytes(path.read_bytes(), policy=policy.default)
        plain, html = (
            message.get_body((kind,)).get_content().replace("\r\n", "\n")
            for kind in ("plain", "html")
        )
        text = path.with_suffix(".txt").read_text(encoding="utf-8")
        assert text.startswith(f"From: {sender}\nTo: {message['To']}\n")
        if message["Cc"]:
            assert f"Cc: {message['Cc']}\n" in text
        assert f"Subject: {message['Subject']}\n\n" in text
        assert text.endswith(plain)
        assert path.with_suffix(".html").read_text(encoding="utf-8") == html
        assert "$42.50" in plain and "$42.50" in html
        exported.append(message)
    assert len(exported) == 3

    assert run_in_process([*common, "--send-emails"]) == 0
    assert run_in_process([*common, "--send-gift-ideas"]) == 0
    assert connect.call_count == 2
    sent = {}
    for call in server.sendmail.call_args_list:
        envelope_sender, envelope_recipients, raw = call.args
        message = message_from_string(raw, policy=policy.default)
        assert envelope_sender == SENDER
        assert envelope_recipients == [
            addr.addr_spec
            for field in ("To", "Cc")
            for header in message.get_all(field, [])
            for addr in header.addresses
        ]
        sent[str(message["To"])] = message
    for preview in exported:
        actual = sent.pop(str(preview["To"]))
        for field in ("From", "To", "Cc", "Subject"):
            assert preview[field] == actual[field]
        for kind in ("plain", "html"):
            assert (
                preview.get_body((kind,)).get_content()
                == actual.get_body((kind,)).get_content()
            )
    assert not sent


def test_saved_season_controls_default_subjects(roster, smtp, tmp_path, caplog):
    common = ["--sender-email", SENDER]
    assert run_in_process([*common, "--season", "2025"]) == 0
    assert run_in_process([*common, "--preview-emails"]) == 0
    assert run_in_process([*common, "--preview-gift-ideas"]) == 0
    previews = (tmp_path / ".secret-santa").glob("draw-default-preview-*/*.eml")
    subjects = {
        str(message_from_bytes(path.read_bytes(), policy=policy.default)["Subject"])
        for path in previews
    }
    assert subjects == {
        "🎅 Pst Ada, your 2025 Secret Santa pick is here! 🎅",
        "🎅 Pst Ben, your 2025 Secret Santa pick is here! 🎅",
        "Our 2025 Secret Santa wish lists",
    }
    assert run_in_process([*common, "--preview-emails", "--season", "2027"]) == 1
    assert "Email settings are already saved" in caplog.text
    smtp[0].assert_not_called()


@pytest.mark.parametrize("field", ["email", "cc"])
def test_bad_address_in_saved_batch_blocks_preview_and_smtp(
    roster, field, smtp, tmp_path, caplog
):
    ada, ben = roster
    bad_address = (
        "not-a-mailbox" if field == "email" else "One: helper@example.invalid;"
    )
    setattr(ben, field, bad_address if field == "email" else [bad_address])
    directory = tmp_path / ".secret-santa"
    directory.mkdir()
    saved = Draw(directory / "draw-default.sqlite3")
    saved.save_pairs([(ada, ben), (ben, ada)])

    for action in (
        "--preview-emails",
        "--preview-gift-ideas",
        "--send-emails",
        "--send-gift-ideas",
    ):
        assert run_in_process(["--sender-email", SENDER, action]) == 1
    assert f"person-Ben.{field}" in caplog.text
    connect, server = smtp
    delivery.getpass.getpass.assert_not_called()
    connect.assert_not_called()
    server.sendmail.assert_not_called()
    assert all(a.status == "pending" for a in saved.assignments())
    assert saved.gift_ideas_status() == "pending"
    assert not list(directory.glob("*-preview-*"))


def test_invalid_sender_or_new_roster_mailbox_does_not_save_a_draw(
    roster, write_roster, smtp, tmp_path
):
    assert main(True, f"{SENDER}, second@example.invalid") == 1
    _, ben = roster
    ben.cc = ["helper@example.invalid\nBcc: other@example.invalid"]
    write_roster(roster)
    assert main(False, SENDER, preview_emails=True) == 1
    smtp[0].assert_not_called()
    assert not (tmp_path / ".secret-santa" / "draw-default.sqlite3").exists()


@pytest.mark.parametrize(
    "option, value",
    [
        ("--gift-limit", "30.001"),
        ("--gift-limit", "NaN"),
        ("--season", "0"),
        ("--assignment-subject", "Subject\nBcc: helper@example.invalid"),
        ("--gift-ideas-subject", " "),
    ],
)
def test_invalid_email_settings_do_not_save_a_draw(roster, option, value, tmp_path):
    assert (
        run_in_process(["--sender-email", SENDER, "--preview-emails", option, value])
        == 1
    )
    assert not (tmp_path / ".secret-santa" / "draw-default.sqlite3").exists()


@pytest.mark.parametrize("decision", ["confirm", "retry"])
def test_review_uncertain_delivery_offline(roster, smtp, approval, tmp_path, decision):
    ada, ben = roster
    connect, server = smtp
    server.sendmail.side_effect = [{}, SMTPServerDisconnected("lost reply")]
    assert main(True, SENDER) != 0
    assert [call.args[1] for call in server.sendmail.call_args_list] == [
        [ada.email],
        [ben.email],
    ]
    server.sendmail.side_effect = None
    path = tmp_path / "roster.json"
    path.unlink()

    assert main(True, SENDER, roster_path=path) != 0  # Ben needs review.
    assert main(False, retry=1, roster_path=path) != 0  # Ada was confirmed.
    assert main(False, roster_path=path, **{decision: 2}) == 0
    connect.assert_called_once()
    delivery.getpass.getpass.assert_called_once()
    approval.assert_called_once()

    server.sendmail.reset_mock()
    assert main(True, SENDER) == 0
    if decision == "confirm":
        connect.assert_called_once()
        approval.assert_called_once()
        server.sendmail.assert_not_called()
    else:
        assert approval.call_count == 2
        server.sendmail.assert_called_once()
        assert server.sendmail.call_args.args[1] == [ben.email]


def test_definitively_rejected_message_stays_pending(roster, smtp, tmp_path):
    ada, ben = roster
    _, server = smtp
    refusal = SMTPRecipientsRefused({ben.email: (450, b"Mailbox unavailable")})
    server.sendmail.side_effect = [{}, refusal, {}]

    assert main(True, SENDER) != 0
    (tmp_path / "roster.json").unlink()
    assert main(True, SENDER) == 0

    assert [call.args[1] for call in server.sendmail.call_args_list] == [
        [ada.email],
        [ben.email],
        [ben.email],
    ]
    retried = message_from_string(
        server.sendmail.call_args.args[2], policy=policy.default
    )
    assert ada.email in retried.get_body(preferencelist=("html",)).get_content()


def test_partially_refused_cc_delivery_is_held_on_retry(roster, write_roster, smtp):
    ada, ben = roster
    helper = "helper@example.invalid"
    ada.cc = [helper]
    write_roster(roster)
    _, server = smtp
    server.sendmail.side_effect = [{helper: (450, b"Mailbox unavailable")}, {}]

    assert main(True, SENDER) != 0
    server.sendmail.assert_called_once()

    assert main(True, SENDER) != 0
    envelopes = []
    for call in server.sendmail.call_args_list:
        recipients = call.args[1]
        envelopes.append(
            {recipients} if isinstance(recipients, str) else set(recipients)
        )
    assert envelopes == [{ada.email, helper}, {ben.email}]
    assert main(False, SENDER, confirm=1) == 0


@pytest.fixture
def legacy_draw(monkeypatch, tmp_path):
    """Create an original-format draw independently of the current serializer."""
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / ".secret-santa"
    directory.mkdir()
    path = directory / "draw-legacy.sqlite3"
    ada, ben, cy = (
        json.dumps(
            {
                "first": name,
                "last": "Example",
                "email": f"{name}@example.invalid",
                "cc": ["helper@example.invalid"] if name == "Cy" else None,
                "household": {
                    "address_1": f"1 {name} Lane",
                    "address_2": "Town",
                    "notes": None,
                },
            }
        )
        for name in ("Ada", "Ben", "Cy")
    )
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE draw (count INTEGER NOT NULL)")
        db.execute("INSERT INTO draw VALUES (3)")
        db.execute(
            """CREATE TABLE assignments (
                id INTEGER PRIMARY KEY, giver TEXT NOT NULL, receiver TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'uncertain', 'confirmed'))
            )"""
        )
        db.executemany(
            "INSERT INTO assignments VALUES (?, ?, ?, ?)",
            [
                (1, ada, ben, "confirmed"),
                (2, ben, cy, "uncertain"),
                (3, cy, ada, "pending"),
            ],
        )
    return path


def test_legacy_draw_can_be_previewed_resumed_and_reviewed(
    legacy_draw, smtp, approval, capsys
):
    connect, server = smtp
    assert main(False, SENDER, draw="legacy") == 0
    assert preview_rows(capsys.readouterr().out) == [
        ["1", "Ada Example <Ada@example.invalid>", "Ben Example", "confirmed"],
        ["2", "Ben Example <Ben@example.invalid>", "Cy Example", "uncertain"],
        [
            "3",
            "Cy Example <Cy@example.invalid,helper@example.invalid>",
            "Ada Example",
            "pending",
        ],
    ]
    connect.assert_not_called()

    approval.assert_not_called()
    approval.return_value = "no"
    assert main(True, SENDER, draw="legacy") == 1
    assert [a.status for a in Draw(legacy_draw).assignments()] == [
        "confirmed",
        "uncertain",
        "pending",
    ]
    delivery.getpass.getpass.assert_not_called()
    connect.assert_not_called()

    approval.return_value = "YES"
    assert main(True, SENDER, draw="legacy") == 1
    server.sendmail.assert_called_once()
    _, recipients, raw = server.sendmail.call_args.args
    assert recipients == ["Cy@example.invalid", "helper@example.invalid"]
    message = message_from_string(raw, policy=policy.default)
    body = message.get_body(preferencelist=("html",)).get_content()
    assert "Ada@example.invalid" in body
    query = "SELECT id, status FROM assignments ORDER BY id"
    with closing(sqlite3.connect(legacy_draw)) as db:
        assert db.execute(query).fetchall() == [
            (1, "confirmed"),
            (2, "uncertain"),
            (3, "confirmed"),
        ]
        assert main(False, draw="legacy", confirm=2) == 0
        assert db.execute(query).fetchall() == [
            (1, "confirmed"),
            (2, "confirmed"),
            (3, "confirmed"),
        ]
    connect.assert_called_once()
    server.sendmail.assert_called_once()


def test_saved_draw_round_trips_giver_and_receiver_ids(roster, tmp_path):
    ada, ben = roster
    assert main(False, SENDER) == 0
    assignments = Draw(
        tmp_path / ".secret-santa" / "draw-default.sqlite3"
    ).assignments()
    for assignment, (giver, receiver) in zip(
        assignments, [(ada, ben), (ben, ada)], strict=True
    ):
        assert assignment.giver.participant_id == giver.participant_id
        assert assignment.giver.household.household_id == giver.household.household_id
        assert assignment.receiver.participant_id == receiver.participant_id
        assert (
            assignment.receiver.household.household_id
            == receiver.household.household_id
        )


@pytest.mark.parametrize(
    ("person_fields", "house_fields"),
    [
        ({"participant_id": "ada"}, {}),
        ({}, {"household_id": "elm"}),
        ({"participant_id": None}, {"household_id": None}),
        ({"participant_id": ""}, {"household_id": "elm"}),
        ({"participant_id": "ada"}, {"household_id": " elm"}),
        ({"participant_id": 1}, {"household_id": "elm"}),
    ],
)
def test_invalid_saved_ids_stop_delivery(
    legacy_draw, smtp, caplog, person_fields, house_fields
):
    with closing(sqlite3.connect(legacy_draw)) as db, db:
        (raw,) = db.execute("SELECT receiver FROM assignments WHERE id = 3").fetchone()
        snapshot = json.loads(raw)
        snapshot.update(person_fields)
        snapshot["household"].update(house_fields)
        db.execute(
            "UPDATE assignments SET receiver = ? WHERE id = 3", (json.dumps(snapshot),)
        )

    connect, _ = smtp
    assert main(True, SENDER, draw="legacy") != 0
    assert "saved draw" in caplog.text
    connect.assert_not_called()


def test_save_pairs_rejects_invalid_ids_before_publishing(roster, tmp_path):
    ada, ben = roster
    missing_id = Person("Cy", "Example", "cy@example.invalid", ada.household)
    path = tmp_path / "invalid.sqlite3"
    with pytest.raises(ValueError, match="roster IDs"):
        Draw(path).save_pairs([(ada, ben), (ben, missing_id)])
    assert not path.exists()
