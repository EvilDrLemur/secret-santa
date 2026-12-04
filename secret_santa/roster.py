"""Read the participant and household records for a new draw."""

import json
from pathlib import Path

from .houses import Household
from .people import Person, valid_excluded_recipient_ids


def _required_strings(record, location, keys):
    fields = {}
    for key in keys:
        value = record.get(key)
        if not isinstance(value, str):
            raise ValueError(f"{location}.{key} requires a string.")
        fields[key] = value
    return fields


def _participant(record, location):
    if not isinstance(record, dict):
        raise ValueError(f"{location} must be an object.")
    fields = _required_strings(
        record, location, ("participant_id", "first", "last", "email")
    )
    cc = record.get("cc")
    if cc is not None and (
        not isinstance(cc, list) or not all(isinstance(address, str) for address in cc)
    ):
        raise ValueError(f"{location}.cc must be an array of email strings or null.")

    excluded = record.get("excluded_recipient_ids")
    if not valid_excluded_recipient_ids(excluded):
        raise ValueError(
            f"{location}.excluded_recipient_ids must be an array of valid participant IDs or null."
        )

    home = record.get("household")
    if not isinstance(home, dict):
        raise ValueError(f"{location}.household must be an object.")
    home_fields = _required_strings(
        home, f"{location}.household", ("household_id", "address_1", "address_2")
    )
    notes = home.get("notes")
    if notes is not None and not isinstance(notes, str):
        raise ValueError(f"{location}.household.notes must be a string or null.")
    return Person(
        **fields,
        cc=cc,
        excluded_recipient_ids=excluded,
        household=Household(**home_fields, notes=notes),
    )


def load_roster(path: str | Path) -> tuple[Person, ...]:
    """Load participants in file order, with field locations in input errors."""
    path = Path(path)
    try:
        with path.open(encoding="utf-8") as source:
            roster = json.load(source)
        if not isinstance(roster, dict):
            raise ValueError("The roster must be an object with a participants array.")
        participants = roster.get("participants")
        if not isinstance(participants, list):
            raise ValueError("participants must be an array.")
        return tuple(
            _participant(record, f"participants[{index}]")
            for index, record in enumerate(participants)
        )
    except OSError as error:
        raise ValueError(f"{path}: {error.strerror}") from error
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
