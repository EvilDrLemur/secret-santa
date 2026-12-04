from contextlib import nullcontext
from email.message import EmailMessage
from smtplib import SMTPException, SMTPRecipientsRefused, SMTPServerDisconnected
from unittest.mock import Mock

import pytest

from secret_santa import delivery


@pytest.mark.parametrize(
    "smtp_result, expected_error, final_status",
    [
        ({}, None, "confirmed"),
        (SMTPRecipientsRefused({}), SMTPRecipientsRefused, "pending"),
        ({"parent@example.invalid": (450, b"busy")}, SMTPException, "uncertain"),
        (SMTPServerDisconnected("lost reply"), SMTPServerDisconnected, "uncertain"),
    ],
    ids=["accepted", "all-refused", "one-refused", "lost-reply"],
)
def test_group_delivery_records_one_smtp_outcome(
    monkeypatch, smtp_result, expected_error, final_status
):
    message = EmailMessage()
    message["From"] = "Organizer <organizer@example.invalid>"
    message["To"] = "Alex <alex@example.invalid>, Blake <blake@example.invalid>"
    message["Cc"] = "Parent <parent@example.invalid>"
    message.set_content("Tap Reply All to share a few gift ideas.")

    statuses = ["pending"]
    saved = Mock()
    saved.set_gift_ideas_status.side_effect = statuses.append

    def sendmail(sender, recipients, raw):
        assert statuses == ["pending", "uncertain"]
        assert sender == "organizer@example.invalid"
        assert recipients == [
            "alex@example.invalid",
            "blake@example.invalid",
            "parent@example.invalid",
        ]
        assert raw == message.as_string()
        if isinstance(smtp_result, Exception):
            raise smtp_result
        return smtp_result

    server = Mock(spec=delivery.smtplib.SMTP_SSL)
    server.sendmail.side_effect = sendmail
    monkeypatch.setattr(delivery.getpass, "getpass", lambda prompt: "test-password")
    monkeypatch.setattr(
        delivery.smtplib, "SMTP_SSL", Mock(return_value=nullcontext(server))
    )

    with pytest.raises(expected_error) if expected_error else nullcontext():
        delivery.send_gift_ideas(saved, message)

    assert statuses[-1] == final_status
    saved.set_status.assert_not_called()
    server.login.assert_called_once_with("organizer@example.invalid", "test-password")
    server.sendmail.assert_called_once()
