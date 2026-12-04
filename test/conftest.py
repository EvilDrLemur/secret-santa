"""
Common test fixtures.
"""

import json
from dataclasses import asdict

import pytest

from secret_santa.people import Person
from secret_santa.houses import Household


@pytest.fixture
def write_roster(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    def write(people, filename="roster.json"):
        path = tmp_path / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"participants": [asdict(person) for person in people]}),
            encoding="utf-8",
        )
        return path

    return write


@pytest.fixture
def email() -> str:
    return "fakeEmail@fakeEmailsRus.com"


@pytest.fixture
def email2() -> str:
    return "fakeEmail2@fakeEmailsRus.com"


@pytest.fixture
def household() -> Household:
    house = Household("2222 Robot Lane", "Epcot, FL 99999")
    return house


@pytest.fixture
def household_w_notes() -> Household:
    house_w_notes = Household(
        "1111 Robot Lane",
        "Epcot, FL 99999",
        "Some Amazon companies won't ship to a PO box, so the gifter may need to use the Amazon store "
        "that's downtown for pickups.",
    )
    return house_w_notes


@pytest.fixture
def person_simple(email: str, household: Household) -> Person:
    person = Person("Simple", "Person", email, household)
    return person


@pytest.fixture
def person_parent(email: str, household_w_notes: Household) -> Person:
    person = Person("Parent", "Person", email, household_w_notes)
    return person


@pytest.fixture
def person_child_w_parent(
    email: str, email2: str, household_w_notes: Household
) -> Person:
    person = Person("Child", "Person", email, household_w_notes, cc=[email2])

    return person
