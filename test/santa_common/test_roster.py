import json

import pytest

from secret_santa.roster import load_roster


def _participant(first="Avery"):
    return {
        "participant_id": first.lower(),
        "first": first,
        "last": "Reed",
        "email": "reed@example.invalid",
        "household": {
            "household_id": "elm",
            "address_1": "10 Elm Lane",
            "address_2": "Example Town",
        },
    }


def test_load_roster_preserves_order_and_personal_delivery_details(tmp_path):
    blair = _participant("Blair")
    avery = _participant()
    avery["cc"] = ["helper@example.invalid", "other@example.invalid"]
    avery["household"]["notes"] = "Ring twice"
    cam = _participant("Cam")
    cam["cc"] = None
    cam["household"]["notes"] = None
    path = tmp_path / "roster.json"
    path.write_text(json.dumps({"participants": [blair, avery, cam]}), encoding="utf-8")

    first, second, third = load_roster(path)

    assert [person.participant_id for person in (first, second, third)] == [
        "blair",
        "avery",
        "cam",
    ]
    assert first.email == second.email == "reed@example.invalid"
    assert first.household.household_id == second.household.household_id == "elm"
    assert first.cc is None and first.household.notes is None
    assert second.cc == avery["cc"] and second.household.notes == "Ring twice"
    assert third.cc is None and third.household.notes is None


@pytest.mark.parametrize(
    ("roster", "diagnostic"),
    [
        ([], "object with a participants array"),
        ({}, "participants must be an array"),
        ({"participants": {}}, "participants must be an array"),
        ({"participants": [None]}, "participants[0] must be an object"),
        ({"participants": [{}]}, "participants[0].participant_id requires a string"),
        (
            {"participants": [_participant() | {"first": 1}]},
            "participants[0].first requires a string",
        ),
        (
            {"participants": [_participant() | {"household": []}]},
            "participants[0].household must be an object",
        ),
        (
            {"participants": [_participant() | {"household": {}}]},
            "participants[0].household.household_id requires a string",
        ),
    ],
)
def test_invalid_record_identifies_file_and_field(tmp_path, roster, diagnostic):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(roster), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_roster(path)
    assert str(path) in str(error.value)
    assert diagnostic in str(error.value)


@pytest.mark.parametrize("cc", ["helper@example.invalid", [17]])
def test_wrong_cc_type_identifies_second_entry(tmp_path, cc):
    path = tmp_path / "bad.json"
    participants = [_participant(), _participant("Blair") | {"cc": cc}]
    path.write_text(json.dumps({"participants": participants}), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_roster(path)
    assert str(path) in str(error.value)
    assert "participants[1].cc must be an array of email strings" in str(error.value)


def test_wrong_note_type_identifies_nested_field(tmp_path):
    path = tmp_path / "bad.json"
    participant = _participant()
    participant["household"]["notes"] = []
    path.write_text(json.dumps({"participants": [participant]}), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_roster(path)
    assert str(path) in str(error.value)
    assert "participants[0].household.notes must be a string" in str(error.value)


def test_read_errors_include_file_and_cause(tmp_path):
    for path in (tmp_path / "missing.json", tmp_path):
        with pytest.raises(ValueError) as error:
            load_roster(path)
        assert str(path) in str(error.value)
        assert error.value.__cause__.strerror in str(error.value)


def test_malformed_json_identifies_file_line_and_column(tmp_path):
    path = tmp_path / "malformed.json"
    path.write_text('{\n  "participants": }', encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_roster(path)
    assert str(path) in str(error.value)
    assert "line 2 column 19" in str(error.value)
