"""Persist one draw and serialize preview, delivery, and review for its lifetime."""

import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from .houses import Household
from .people import Person, valid_excluded_recipient_ids, valid_roster_id


@dataclass(frozen=True)
class Assignment:
    id: int
    giver: Person
    receiver: Person
    status: str


def _validate_snapshot_ids(person):
    if not (
        valid_roster_id(person.participant_id)
        and valid_roster_id(person.household.household_id)
    ):
        raise ValueError("Invalid roster IDs in the saved draw.")


def _pack(person):
    _validate_snapshot_ids(person)
    return json.dumps(asdict(person))


def _unpack(encoded):
    try:
        fields = json.loads(encoded)
        home_fields = fields.pop("household")
        home = Household(**home_fields)
        person = Person(household=home, **fields)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ValueError("Invalid participant in the saved draw.") from exc
    # Only original-format snapshots can omit both IDs.
    if "participant_id" in fields or "household_id" in home_fields:
        _validate_snapshot_ids(person)
    if not valid_excluded_recipient_ids(person.excluded_recipient_ids):
        raise ValueError("Invalid recipient exclusions in the saved draw.")
    text = (person.first, person.last, person.email, home.address_1, home.address_2)
    if home.notes is not None:
        text += (home.notes,)
    if person.cc is not None:
        if not isinstance(person.cc, list):
            raise ValueError("Invalid CC list in the saved draw.")
        text += tuple(person.cc)
    if not all(isinstance(value, str) for value in text):
        raise ValueError("Invalid participant details in the saved draw.")
    return person


class Draw:
    def __init__(self, path):
        self.path = path

    def assignments(self) -> list[Assignment]:
        if not self.path.exists():
            return []
        with closing(sqlite3.connect(self.path)) as db:
            counts = db.execute("SELECT count FROM draw").fetchall()
            rows = db.execute(
                "SELECT id, giver, receiver, status FROM assignments ORDER BY id"
            )
            result = []
            for number, giver, receiver, status in rows:
                if number != len(result) + 1 or status not in {
                    "pending",
                    "uncertain",
                    "confirmed",
                }:
                    raise ValueError("Invalid assignment in the saved draw.")
                result.append(
                    Assignment(number, _unpack(giver), _unpack(receiver), status)
                )
        if not result or counts != [(len(result),)]:
            raise ValueError("The saved draw is incomplete.")
        return result

    def save_pairs(self, pairs):
        rows = [(_pack(giver), _pack(receiver)) for giver, receiver in pairs]
        if not rows:
            raise ValueError("Cannot save an empty draw.")
        if self.path.exists():
            raise ValueError("This draw has already been saved.")
        # Publish only after the whole draw commits. An interrupt during setup
        # cannot leave a partial database at the name used for future sends.
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as temp:
            temporary_path = Path(temp.name)
        try:
            with closing(sqlite3.connect(temporary_path)) as db, db:
                db.execute("PRAGMA synchronous = FULL")
                db.execute("BEGIN")
                db.execute("CREATE TABLE draw (count INTEGER NOT NULL)")
                db.execute("INSERT INTO draw VALUES (?)", (len(rows),))
                db.execute(
                    """CREATE TABLE assignments (
                        id INTEGER PRIMARY KEY,
                        giver TEXT NOT NULL,
                        receiver TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending'
                            CHECK(status IN ('pending', 'uncertain', 'confirmed'))
                    )"""
                )
                db.executemany(
                    "INSERT INTO assignments (giver, receiver) VALUES (?, ?)", rows
                )
            temporary_path.replace(self.path)
            if os.name == "posix":
                # Persist both the rename and the possibly new .secret-santa directory.
                for directory in (self.path.parent, self.path.parent.parent):
                    fd = os.open(directory, os.O_RDONLY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
        finally:
            temporary_path.unlink(missing_ok=True)

    def set_status(self, assignment_id, status):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA synchronous = EXTRA")
            updated = db.execute(
                "UPDATE assignments SET status = ? WHERE id = ?",
                (status, assignment_id),
            )
            if updated.rowcount != 1:
                raise ValueError(f"Unknown assignment ID {assignment_id}.")


@contextmanager
def open_draw(name, *, create=True):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        raise ValueError(
            "Use a draw name of 1–64 letters, digits, dots, hyphens or underscores, "
            "starting with a letter or digit."
        )
    directory = Path(".secret-santa")
    path = directory / f"draw-{name}.sqlite3"
    if not create and not path.exists():
        raise ValueError(f"No saved draw named {name!r}.")
    directory.mkdir(mode=0o700, exist_ok=True)
    # Hold an independent SQLite write lock across SMTP calls. The assignments
    # database can then commit each state change while other sessions stay out.
    lock_path = directory / f"draw-{name}.lock"
    with closing(sqlite3.connect(lock_path, timeout=0)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc):
                raise ValueError(f"Draw {name!r} is already in use.") from exc
            raise
        yield Draw(path)
