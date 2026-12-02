from collections import Counter
from random import Random

import pytest

from santa_common import matchmaker
from santa_common.houses import Household
from santa_common.people import Person


def roster_for(household_numbers):
    households = {
        number: Household(f"{number} Elm St", "Town")
        for number in set(household_numbers)
    }
    return tuple(
        Person(
            f"Member {i}", "Example", f"member{i}@example.invalid", households[number]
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
