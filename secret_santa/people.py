"""Secret Santa participants."""

from dataclasses import KW_ONLY, dataclass

from .houses import Household
from .identity import RosterId


def valid_roster_id(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value.strip() == value


def valid_excluded_recipient_ids(value: object) -> bool:
    return value is None or (
        isinstance(value, list) and all(valid_roster_id(item) for item in value)
    )


@dataclass(eq=False)
class Person:
    first: str
    last: str
    email: str
    household: Household
    cc: list[str] | None = None
    _: KW_ONLY
    participant_id: str | None = RosterId()
    excluded_recipient_ids: list[str] | None = None

    def _identity_key(self):
        if self.participant_id is not None:
            return (self.participant_id,)
        return (self.first, self.last, self.email, self.household)

    def __hash__(self):
        return hash(self._identity_key())

    def __eq__(self, other):
        if not isinstance(other, Person):
            return NotImplemented
        return self._identity_key() == other._identity_key()

    def __repr__(self):
        return f"{self.first} {self.last}"
