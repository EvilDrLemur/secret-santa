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


GIFT_IDEAS_COLUMN = """gift_ideas_status TEXT NOT NULL DEFAULT 'pending'
    CHECK(gift_ideas_status IN ('pending', 'uncertain', 'confirmed'))"""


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


def _read_assignments(db):
    counts = db.execute("SELECT count FROM draw").fetchall()
    rows = db.execute("SELECT id, giver, receiver, status FROM assignments ORDER BY id")
    result = []
    for number, giver, receiver, status in rows:
        if number != len(result) + 1 or status not in {
            "pending",
            "uncertain",
            "confirmed",
        }:
            raise ValueError("Invalid assignment in the saved draw.")
        result.append(Assignment(number, _unpack(giver), _unpack(receiver), status))
    if not result or counts != [(len(result),)]:
        raise ValueError("The saved draw is incomplete.")
    return result


def _has_draw_column(db, name):
    columns = db.execute("PRAGMA table_info(draw)")
    return any(column[1] == name for column in columns)


def _ensure_delivery_flag(db):
    if not _has_draw_column(db, "delivery_started"):
        db.execute(
            "ALTER TABLE draw ADD COLUMN delivery_started INTEGER NOT NULL DEFAULT 0"
        )


def _can_reroll(db, assignments, db_file):
    if any(
        a.status != "pending" or a.giver.participant_id is None for a in assignments
    ):
        return False
    if _has_draw_column(db, "delivery_started"):
        return db.execute("SELECT delivery_started FROM draw").fetchone() == (0,)
    # Older versions created a rollback-journal database in one transaction.
    # A later write could have requeued an attempted delivery. Only accept the
    # original change counter. Keep the file open until SQLite releases its locks.
    header = db_file.read(28)
    return header[18:20] == b"\x01\x01" and header[24:28] == b"\x00\x00\x00\x01"


class Draw:
    def __init__(self, path):
        self.path = path

    def assignments(self) -> list[Assignment]:
        if not self.path.exists():
            return []
        with closing(sqlite3.connect(self.path)) as db:
            return _read_assignments(db)

    def gift_ideas_status(self):
        if not self.path.exists():
            raise ValueError("No saved draw for the gift-ideas thread.")
        with closing(sqlite3.connect(self.path)) as db:
            if not _has_draw_column(db, "gift_ideas_status"):
                return "pending"
            (status,) = db.execute("SELECT gift_ideas_status FROM draw").fetchone()
            return status

    def set_gift_ideas_status(self, status):
        with (
            self.path.open("rb") as db_file,
            closing(sqlite3.connect(self.path)) as db,
            db,
        ):
            db.execute("PRAGMA synchronous = EXTRA")
            db.execute("BEGIN IMMEDIATE")
            if not _has_draw_column(db, "gift_ideas_status"):
                if not _has_draw_column(db, "delivery_started"):
                    # Preserve the old file's reroll eligibility before changing
                    # the SQLite header that older draws rely on for that check.
                    eligible = _can_reroll(db, _read_assignments(db), db_file)
                    _ensure_delivery_flag(db)
                    db.execute("UPDATE draw SET delivery_started = ?", (not eligible,))
                db.execute(f"ALTER TABLE draw ADD COLUMN {GIFT_IDEAS_COLUMN}")
            db.execute("UPDATE draw SET gift_ideas_status = ?", (status,))

    def can_reroll(self):
        if not self.path.exists():
            return False
        with self.path.open("rb") as db_file, closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN")
            return _can_reroll(db, _read_assignments(db), db_file)

    def replace_pairs(self, pairs):
        if not self.path.exists():
            raise ValueError("No saved draw to reroll.")
        with (
            self.path.open("rb") as db_file,
            closing(sqlite3.connect(self.path)) as db,
            db,
        ):
            db.execute("PRAGMA synchronous = EXTRA")
            db.execute("BEGIN IMMEDIATE")
            assignments = _read_assignments(db)
            if not _can_reroll(db, assignments, db_file):
                raise ValueError("This saved draw is ineligible for reroll.")

            ids = {a.giver.participant_id: a.id for a in assignments}
            new_pairs = [
                (giver.participant_id, receiver.participant_id)
                for giver, receiver in pairs
            ]
            if (
                len(new_pairs) != len(assignments)
                or len(ids) != len(assignments)
                or {giver for giver, _ in new_pairs} != ids.keys()
                or {receiver for _, receiver in new_pairs} != ids.keys()
            ):
                raise ValueError(
                    "A reroll must use every saved giver and recipient exactly once."
                )
            _ensure_delivery_flag(db)
            # Copy the saved participant snapshot, including its original contact
            # details. Rerolling changes only the receiver of each numbered row.
            db.executemany(
                """UPDATE assignments SET receiver = (SELECT giver FROM assignments WHERE id = ?)
                   WHERE id = ?""",
                [(ids[receiver], ids[giver]) for giver, receiver in new_pairs],
            )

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
                db.execute(
                    f"""CREATE TABLE draw (
                        count INTEGER NOT NULL,
                        delivery_started INTEGER NOT NULL DEFAULT 0,
                        {GIFT_IDEAS_COLUMN}
                    )"""
                )
                db.execute("INSERT INTO draw (count) VALUES (?)", (len(rows),))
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
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT status FROM assignments WHERE id = ?", (assignment_id,)
            ).fetchone()
            if old is None:
                raise ValueError(f"Unknown assignment ID {assignment_id}.")
            if old == ("pending",) and status == "pending":
                return
            _ensure_delivery_flag(db)
            db.execute(
                "UPDATE draw SET delivery_started = 1 WHERE delivery_started = 0"
            )
            db.execute(
                "UPDATE assignments SET status = ? WHERE id = ?",
                (status, assignment_id),
            )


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
