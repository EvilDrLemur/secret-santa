"""Secret Santa households and delivery details."""

from dataclasses import KW_ONLY, dataclass

from .identity import RosterId


@dataclass(eq=False)
class Household:
    address_1: str
    address_2: str
    notes: str | None = None
    _: KW_ONLY
    household_id: str | None = RosterId()

    def _identity_key(self):
        if self.household_id is not None:
            return (self.household_id,)
        return (self.address_1, self.address_2, self.notes)

    def __hash__(self):
        return hash(self._identity_key())

    def __eq__(self, other):
        if not isinstance(other, Household):
            return NotImplemented
        return self._identity_key() == other._identity_key()

    def __repr__(self):
        return self.address_1 + " " + self.address_2
