from collections import Counter
from random import Random

import pytest

from secret_santa import matchmaker
from secret_santa.houses import Household
from secret_santa.people import Person


def test_different_notes_do_not_split_a_household():
    roster = [
        Person(
            name,
            "Example",
            f"{name}@example.invalid",
            Household("1 Elm St", "Town", note, household_id="elm"),
            participant_id=name,
        )
        for name, note in [("Avery", "Use porch"), ("Blair", "Ring bell")]
    ]
    with pytest.raises(ValueError, match=r"2 participants and only 0 eligible"):
        matchmaker.make_pairs(roster)


def roster_for(household_numbers):
    households = {
        number: Household(f"{number} Elm St", "Town", household_id=f"home-{number}")
        for number in set(household_numbers)
    }
    return tuple(
        Person(
            f"Member {i}",
            "Example",
            f"member{i}@example.invalid",
            households[number],
            participant_id=f"person-{i}",
        )
        for i, number in enumerate(household_numbers, start=1)
    )


@pytest.mark.parametrize(
    "household_numbers",
    [(1, 1, 2, 2, 3, 3, 3, 3), (3, 2, 1, 3, 1, 3, 2, 3)],
    ids=["grouped", "interleaved"],
)
def test_make_pairs_with_two_two_four_household_split(monkeypatch, household_numbers):
    roster = roster_for(household_numbers)
    # The previous greedy matcher exhausted its retries on the grouped input at seed 4.
    monkeypatch.setattr(matchmaker, "random", Random(4))

    draws = set()
    for _ in range(12):
        pairs = matchmaker.make_pairs(roster)
        receivers = tuple(receiver for _, receiver in pairs)
        assert tuple(giver for giver, _ in pairs) == roster
        assert Counter(receivers) == Counter(roster)
        assert all(giver.household != receiver.household for giver, receiver in pairs)
        draws.add(receivers)
    assert len(draws) > 1


def test_make_pairs_explains_impossible_five_three_household_split():
    roster = roster_for((1, 1, 1, 1, 1, 2, 2, 2))
    with pytest.raises(ValueError) as error:
        matchmaker.make_pairs(roster)

    message = str(error.value).lower()
    assert "5" in message and "3" in message
    assert "household" in message and "outside" in message
    assert "add" in message or "reduce" in message


def test_recipient_exclusion_applies_only_to_its_giver():
    first, second, third = roster_for((1, 2, 3))
    first.excluded_recipient_ids = [second.participant_id]

    assert matchmaker.make_pairs([first, second, third]) == [
        (first, third),
        (second, first),
        (third, second),
    ]


def test_exclusions_can_prevent_a_complete_draw_across_two_households():
    roster = roster_for((1, 1, 2, 2))
    # Both givers would need the same remaining recipient in the other house.
    for giver in roster[:2]:
        giver.excluded_recipient_ids = [roster[2].participant_id]

    with pytest.raises(ValueError, match="No complete draw.*exclusions"):
        matchmaker.make_pairs(roster)


def test_excluded_id_must_identify_a_participant():
    roster = roster_for((1, 2, 3))
    roster[0].excluded_recipient_ids = ["missing-person"]

    with pytest.raises(ValueError, match="person-1.*unknown.*missing-person"):
        matchmaker.make_pairs(roster)


def test_reroll_preserves_order_households_and_directed_exclusions(monkeypatch):
    roster = roster_for((1, 1, 2, 2, 3))
    roster[0].excluded_recipient_ids = [roster[2].participant_id]
    monkeypatch.setattr(matchmaker, "random", Random(12))
    current = matchmaker.make_pairs(roster)
    for _ in range(12):
        replacement = matchmaker.reroll_pairs(current)
        assert replacement is not None and replacement != current
        assert tuple(g for g, _ in replacement) == roster
        assert Counter(r for _, r in replacement) == Counter(roster)
        assert all(g.household != r.household for g, r in replacement)
        assert replacement[0][1] != roster[2]
        current = replacement


def test_reroll_finds_a_three_giver_cycle_when_random_draw_repeats(monkeypatch):
    a, b, c = roster_for((1, 2, 3))
    current = [(a, b), (b, c), (c, a)]
    monkeypatch.setattr(matchmaker, "make_pairs", lambda people: current.copy())
    assert matchmaker.reroll_pairs(current) == [(a, c), (b, a), (c, b)]
    assert current == [(a, b), (b, c), (c, a)]


def test_reroll_reports_a_unique_draw_under_directed_exclusions():
    a, b, c = roster_for((1, 2, 3))
    a.excluded_recipient_ids = [c.participant_id]
    assert matchmaker.reroll_pairs([(a, b), (b, c), (c, a)]) is None


@pytest.mark.parametrize("invalid", [None, "", "  ", " padded", "padded ", 17])
@pytest.mark.parametrize("field", ["participant_id", "household_id"])
def test_new_draw_rejects_invalid_id(field, invalid):
    household_id = invalid if field == "household_id" else "elm"
    participant_id = invalid if field == "participant_id" else "avery"
    person = Person(
        "Avery",
        "Example",
        "avery@example.invalid",
        Household("1 Elm St", "Town", household_id=household_id),
        participant_id=participant_id,
    )
    with pytest.raises(ValueError, match=f"Roster entry 1 .*{field}"):
        matchmaker.make_pairs([person])
