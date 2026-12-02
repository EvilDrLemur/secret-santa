"""Draw gift recipients outside each giver's household."""

import random
from collections import defaultdict
from collections.abc import Sequence

from .people import Person


def make_pairs(all_people: Sequence[Person]) -> list[tuple[Person, Person]]:
    """Return one cross-household pair per giver, in the original roster order."""
    if not all_people:
        raise ValueError("Add participants to the roster before drawing names.")

    members_by_household = defaultdict(list)
    for index, person in enumerate(all_people):
        members_by_household[person.household].append(index)

    households = list(members_by_household.values())
    largest = max(len(members) for members in households)
    outside = len(all_people) - largest
    if largest > outside:
        raise ValueError(
            f"The largest household has {largest} participants and only {outside} "
            "eligible recipients outside it. Add participants from other households "
            "or reduce the size of the largest household."
        )

    random.shuffle(households)
    giver_order = []
    receiver_order = []
    for members in households:
        # Keep the household blocks aligned, but draw the two member orders independently.
        random.shuffle(members)
        giver_order.extend(members)
        random.shuffle(members)
        receiver_order.extend(members)

    # Moving at least one full block in either direction on the circle leaves
    # every receiver outside the giver's block, including across the wraparound.
    offset = random.randint(largest, outside)
    receivers = list(all_people)
    for position, giver_index in enumerate(giver_order):
        receiver_index = receiver_order[(position + offset) % len(all_people)]
        receivers[giver_index] = all_people[receiver_index]
    return list(zip(all_people, receivers))
