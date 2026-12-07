"""Write private, offline copies of the messages built for delivery."""

import shutil
from collections.abc import Mapping
from email.message import EmailMessage
from pathlib import Path
from tempfile import mkdtemp
from typing import Literal


def body_text(message: EmailMessage, subtype: Literal["plain", "html"]) -> str:
    body = message.get_body(preferencelist=(subtype,))
    if body is not None:
        content = body.get_content()
        if isinstance(content, str):
            return content
    raise ValueError(f"Email is missing its {subtype} body.")


def export_email_previews(
    draw_path: Path, messages: Mapping[str, EmailMessage]
) -> Path:
    directory = Path(mkdtemp(prefix=f"{draw_path.stem}-preview-", dir=draw_path.parent))
    try:
        for name, message in messages.items():
            headers = "\n".join(
                f"{header}: {message[header]}"
                for header in ("From", "To", "Cc", "Subject")
                if header in message
            )
            (directory / f"{name}.eml").write_bytes(message.as_string().encode("ascii"))
            (directory / f"{name}.txt").write_text(
                f"{headers}\n\n{body_text(message, 'plain')}", encoding="utf-8"
            )
            (directory / f"{name}.html").write_text(
                body_text(message, "html"), encoding="utf-8"
            )
    except BaseException:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    return directory
