import pytest

from secret_santa.houses import Household
from secret_santa.people import Person


def test_household_id_survives_delivery_changes():
    home = Household("1 Elm St", "Town", household_id="elm")
    same_home = Household("1 Elm St", "Town", household_id="elm")
    households = {home}
    home.address_1 = "5 Elm St"
    home.notes = "Use porch"

    assert same_home in households
    assert home != Household("5 Elm St", "Town", "Use porch", household_id="Elm")
    assert home != Household("5 Elm St", "Town", "Use porch")
    with pytest.raises(AttributeError):
        home.household_id = "another-home"


def test_participant_id_survives_name_contact_and_household_changes():
    home = Household("1 Elm St", "Town", household_id="elm")
    original = ("Avery", "Example", "family@example.invalid", home)
    person = Person(*original, participant_id="p1")
    people = {person}
    person.last = "Newname"
    person.email = "avery@example.invalid"
    person.household = Household("1 Oak St", "Town", household_id="oak")

    assert Person(*original, participant_id="p1") in people
    details = (person.first, person.last, person.email, person.household)
    assert person != Person(*details, participant_id="p2")
    assert person != Person(*details)
    assert person != Household("1 Oak St", "Town", household_id="p1")
    with pytest.raises(AttributeError):
        person.participant_id = "another-person"


def test_legacy_positional_constructors_and_equality_use_descriptive_fields():
    home = Household("1 Elm St", "Town", "Use porch")
    same_home = Household("1 Elm St", "Town", "Use porch")
    other_notes = Household("1 Elm St", "Town", "Ring bell")
    cc = ["helper@example.invalid"]
    person = Person("Blair", "Example", "family@example.invalid", home, cc)
    same_person = Person("Blair", "Example", "family@example.invalid", same_home)

    assert home.household_id is None and person.participant_id is None
    assert person.cc == cc
    assert same_home in {home}
    assert home != other_notes
    assert same_person in {person}
    assert person != Person("Blair", "Example", "family@example.invalid", other_notes)
