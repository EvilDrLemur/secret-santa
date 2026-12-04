"""Draw gift recipients outside each giver's household."""

import random
from collections import defaultdict, deque
from collections.abc import Sequence
from graphlib import CycleError, TopologicalSorter

from .people import Person, valid_excluded_recipient_ids, valid_roster_id


def _assign_recipient(start, choices, giver_by_receiver):
    # Follow existing assignments until a free recipient can take a gift.
    queue = deque([start])
    previous = {start: (None, None)}
    while queue:
        giver = queue.popleft()
        for receiver in choices[giver]:
            owner = giver_by_receiver.get(receiver)
            if owner is None:
                # Switch the whole path so every earlier giver keeps a recipient.
                while giver is not None:
                    giver_by_receiver[receiver] = giver
                    giver, receiver = previous[giver]
                return
            if owner not in previous:
                previous[owner] = (giver, receiver)
                queue.append(owner)
    raise ValueError(
        "No complete draw satisfies the household and recipient exclusions. "
        "Review the exclusions or change the roster."
    )


def _recipient_choices(people, participant_ids):
    choices = {}
    for giver in people:
        excluded = set(giver.excluded_recipient_ids or ())
        unknown = excluded - participant_ids
        if unknown:
            raise ValueError(
                f"{giver.participant_id!r} excludes unknown participant ID(s): "
                + ", ".join(sorted(unknown))
            )
        choices[giver] = [
            receiver
            for receiver in people
            if receiver.household != giver.household
            and receiver.participant_id not in excluded
        ]
        random.shuffle(choices[giver])
    return choices


def _pairs_with_exclusions(people, participant_ids):
    choices = _recipient_choices(people, participant_ids)
    giver_order = list(people)
    random.shuffle(giver_order)
    giver_by_receiver = {}
    for giver in giver_order:
        _assign_recipient(giver, choices, giver_by_receiver)
    receiver_by_giver = {
        giver: receiver for receiver, giver in giver_by_receiver.items()
    }
    return [(giver, receiver_by_giver[giver]) for giver in people]


def make_pairs(all_people: Sequence[Person]) -> list[tuple[Person, Person]]:
    """Return one cross-household pair per giver, in the original roster order."""
    if not all_people:
        raise ValueError("Add participants to the roster before drawing names.")

    members_by_household = defaultdict(list)
    participant_ids = set()
    for index, person in enumerate(all_people):
        participant_id = person.participant_id
        household_id = person.household.household_id
        for field, value in (
            ("participant_id", participant_id),
            ("household_id", household_id),
        ):
            if not valid_roster_id(value):
                raise ValueError(
                    f"Roster entry {index + 1} ({person}) needs a valid {field}. "
                    "Use a nonempty string without surrounding whitespace."
                )
        if participant_id in participant_ids:
            raise ValueError(
                f"Duplicate participant_id {participant_id!r} at roster entry {index + 1}."
            )
        if not valid_excluded_recipient_ids(person.excluded_recipient_ids):
            raise ValueError(
                f"Roster entry {index + 1} ({person}) needs a list of valid "
                "participant IDs for excluded_recipient_ids."
            )
        participant_ids.add(participant_id)
        members_by_household[household_id].append(index)

    households = list(members_by_household.values())
    largest = max(len(members) for members in households)
    outside = len(all_people) - largest
    if largest > outside:
        raise ValueError(
            f"The largest household has {largest} participants and only {outside} "
            "eligible recipients outside it. Add participants from other households "
            "or reduce the size of the largest household."
        )

    if any(person.excluded_recipient_ids for person in all_people):
        return _pairs_with_exclusions(all_people, participant_ids)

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


def reroll_pairs(
    current_pairs: Sequence[tuple[Person, Person]],
) -> list[tuple[Person, Person]] | None:
    """Return a different valid draw in the same giver order, or None if it is unique."""
    people = [giver for giver, _ in current_pairs]
    fresh = make_pairs(people)
    if fresh != list(current_pairs):
        return fresh

    # A different complete draw exists exactly when a cycle of givers can
    # each take the current recipient of the next giver in that cycle.
    original = dict(current_pairs)
    owners = {receiver: giver for giver, receiver in current_pairs}
    choices = _recipient_choices(people, {person.participant_id for person in people})
    exchanges = TopologicalSorter()
    for giver, receivers in choices.items():
        for receiver in receivers:
            owner = owners[receiver]
            if owner != giver:
                exchanges.add(owner, giver)  # giver -> owner

    try:
        exchanges.prepare()
    except CycleError as error:
        cycle = error.args[1]  # graphlib includes the starting giver again at the end.
        replacement = original.copy()
        for giver, next_giver in zip(cycle, cycle[1:]):
            replacement[giver] = original[next_giver]
        return [(giver, replacement[giver]) for giver in people]
    return None
