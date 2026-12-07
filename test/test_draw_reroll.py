import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, replace

import pytest

from secret_santa.draw import Draw
from secret_santa.houses import Household
from secret_santa.people import Person
from secret_santa.settings import DrawSettings


@pytest.fixture
def people():
    return [
        Person(
            name,
            "Example",
            f"{name}@example.invalid",
            Household("", "", household_id=name),
            participant_id=name,
        )
        for name in ("Ada", "Ben", "Cam")
    ]


@pytest.fixture
def saved(tmp_path, people):
    saved = Draw(tmp_path / "example.sqlite3")
    saved.save_pairs(zip(people, people[1:] + people[:1]))
    return saved


def alternate(people):
    return list(zip(people, people[-1:] + people[:-1]))


def test_replace_pairs_preserves_saved_contacts_and_assignment_numbers(saved, people):
    replacements = [
        (giver, replace(receiver, email="edited@example.invalid"))
        for giver, receiver in alternate(people)
    ]
    saved.replace_pairs(reversed(replacements))

    assert saved.can_reroll()
    for number, (row, (giver, receiver)) in enumerate(
        zip(saved.assignments(), alternate(people)), 1
    ):
        assert (row.id, row.giver, row.receiver, row.status) == (
            number,
            giver,
            receiver,
            "pending",
        )
        assert row.giver.email == giver.email and row.receiver.email == receiver.email


def test_replacement_failure_rolls_back_the_entire_draw(saved, people):
    before = saved.assignments()
    with closing(sqlite3.connect(saved.path)) as db, db:
        db.execute(
            """CREATE TRIGGER fail_second BEFORE UPDATE OF receiver ON assignments
                      WHEN NEW.id = 2 BEGIN SELECT RAISE(ABORT, 'test interrupted write'); END"""
        )
    with pytest.raises(sqlite3.IntegrityError, match="interrupted write"):
        saved.replace_pairs(alternate(people))
    assert saved.assignments() == before


def test_duplicate_receiver_cannot_be_saved(saved, people):
    before = saved.assignments()
    with pytest.raises(ValueError, match="exactly once"):
        saved.replace_pairs([(giver, people[0]) for giver in people])
    assert saved.assignments() == before


@pytest.mark.parametrize("status", ["pending", "confirmed", "uncertain"])
def test_attempt_permanently_prevents_reroll(saved, people, status):
    saved.set_status(1, "uncertain")
    saved.set_status(1, status)
    reopened = Draw(saved.path)
    before = reopened.assignments()
    assert not reopened.can_reroll()
    with pytest.raises(ValueError, match="ineligible"):
        reopened.replace_pairs(alternate(people))
    assert reopened.assignments() == before


def old_draw(tmp_path, people, *, stable_ids=True):
    """Build an old-format draw in the original single creation transaction."""
    saved = Draw(tmp_path / "older.sqlite3")
    snapshots = [asdict(p) for p in people]
    if not stable_ids:
        for fields in snapshots:
            del fields["participant_id"], fields["household"]["household_id"]
    encoded = [json.dumps(fields) for fields in snapshots]
    with closing(sqlite3.connect(saved.path)) as db, db:
        db.execute("BEGIN")
        db.execute("CREATE TABLE draw (count INTEGER NOT NULL)")
        db.execute("INSERT INTO draw VALUES (?)", (len(people),))
        db.execute(
            "CREATE TABLE assignments (id INTEGER PRIMARY KEY, giver TEXT, receiver TEXT, status TEXT)"
        )
        db.executemany(
            "INSERT INTO assignments (giver, receiver, status) VALUES (?, ?, 'pending')",
            zip(encoded, encoded[1:] + encoded[:1]),
        )
    return saved


def test_pristine_older_draw_can_reroll_repeatedly(tmp_path, people):
    saved = old_draw(tmp_path, people)
    assert saved.can_reroll()
    saved.replace_pairs(alternate(people))
    assert Draw(saved.path).can_reroll()
    saved.replace_pairs(zip(people, people[1:] + people[:1]))


@pytest.mark.parametrize("reviewed_by_old_version", [True, False])
def test_older_attempt_requeued_by_either_version_still_locks_draw(
    tmp_path, people, reviewed_by_old_version
):
    saved = old_draw(tmp_path, people)
    with closing(sqlite3.connect(saved.path)) as db, db:
        db.execute("UPDATE assignments SET status = 'uncertain' WHERE id = 1")
    assert not saved.can_reroll()
    if reviewed_by_old_version:
        with closing(sqlite3.connect(saved.path)) as db, db:
            db.execute("UPDATE assignments SET status = 'pending' WHERE id = 1")
    else:
        saved.set_status(1, "pending")
    assert all(a.status == "pending" for a in saved.assignments())
    assert not Draw(saved.path).can_reroll()
    with pytest.raises(ValueError, match="ineligible"):
        saved.replace_pairs(alternate(people))


def test_pre_id_draw_remains_readable_without_reroll(tmp_path, people):
    saved = old_draw(tmp_path, people, stable_ids=False)
    assert not saved.can_reroll()
    assert len(saved.assignments()) == 3


@pytest.mark.parametrize("eligible", [True, False])
def test_saving_email_settings_preserves_older_draw_history(tmp_path, people, eligible):
    saved = old_draw(tmp_path, people)
    if not eligible:
        with closing(sqlite3.connect(saved.path)) as db, db:
            db.execute("UPDATE assignments SET status = 'uncertain' WHERE id = 1")
            db.commit()
            db.execute("UPDATE assignments SET status = 'pending' WHERE id = 1")
    before = saved.assignments()
    assert saved.email_settings() is None
    assert saved.can_reroll() == eligible

    settings = DrawSettings(season=2025)
    saved.save_email_settings(settings)
    reopened = Draw(saved.path)
    assert reopened.email_settings() == settings
    assert reopened.can_reroll() == eligible
    assert reopened.assignments() == before


@pytest.mark.parametrize(
    "stable_ids,requeued", [(True, False), (True, True), (False, False)]
)
def test_group_delivery_preserves_older_draw_reroll_history(
    tmp_path, people, stable_ids, requeued
):
    saved = old_draw(tmp_path, people, stable_ids=stable_ids)
    if requeued:
        with closing(sqlite3.connect(saved.path)) as db, db:
            db.execute("UPDATE assignments SET status = 'uncertain' WHERE id = 1")
            db.commit()
            db.execute("UPDATE assignments SET status = 'pending' WHERE id = 1")

    before = saved.assignments()
    eligible = stable_ids and not requeued
    assert saved.can_reroll() == eligible
    assert saved.gift_ideas_status() == "pending"
    for status in ("uncertain", "confirmed"):
        saved.set_gift_ideas_status(status)
        reopened = Draw(saved.path)
        assert reopened.gift_ideas_status() == status
        assert reopened.can_reroll() == eligible
        assert reopened.assignments() == before
