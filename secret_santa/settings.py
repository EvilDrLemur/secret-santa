"""Email settings saved for the lifetime of an exchange."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from email.message import EmailMessage
from typing import TypedDict


class SettingsOverrides(TypedDict, total=False):
    season: int
    gift_limit: Decimal
    assignment_subject: str
    gift_ideas_subject: str


@dataclass(frozen=True, kw_only=True)
class DrawSettings:
    season: int = field(default_factory=lambda: date.today().year)
    gift_limit: Decimal = Decimal("30")
    assignment_subject: str | None = None
    gift_ideas_subject: str | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.season <= 9999:
            raise ValueError("Use a season year from 1 to 9999.")
        if not (
            self.gift_limit.is_finite()
            and self.gift_limit > 0
            and self.gift_limit.as_tuple().exponent in {0, -1, -2}
        ):
            raise ValueError(
                "Use a positive gift limit in dollars with up to two decimal places."
            )
        for subject in (self.assignment_subject, self.gift_ideas_subject):
            if subject is not None:
                if not subject.strip():
                    raise ValueError("Email subjects must contain text.")
                EmailMessage()["Subject"] = subject

    @property
    def formatted_limit(self) -> str:
        return f"${self.gift_limit:.2f}".removesuffix(".00")
