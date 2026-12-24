"""Suggest at which table each reserve of a playday sits best.

The tables are already made when the organiser looks for reserves, so the
normal suggestion only divides the given names over the reserve seats. As an
alternative it looks for one swap at the tables that avoids more repeats.

Nothing extra is stored: who sat with whom follows from the partner counts
(``pairings.csv``, regular players) plus the reserve names of earlier playdays
(``reserve_assignments.csv``) at the tables of ``pairings_history.csv``.

A division is compared lexicographically like in ``table_allocation`` (lower
is better): the highest number of earlier playdays together of a pair, how
many pairs reach it, and the sum of the squared counts.
"""

import itertools as it
from collections import Counter

from manillen_core.reference_helpers import is_reserve_reference, reserve_reference_token
from manillen_core.table_allocation import reserve_load_from_history


class PlacementError(ValueError):
    """The entered reserves cannot be placed (shown to the user)."""


def _pair(first, second):
    return (first, second) if first < second else (second, first)


def _slot(label):
    return f"Reserve {reserve_reference_token(label).split(':', 1)[1]}"


def meeting_counts(pair_counts, records, assignments, exclude_date):
    """How often each pair shared a table, reserves included.

    ``pair_counts`` holds the regular pairs of all playdays, ``records`` the
    history rows and ``assignments`` ``{date: {slot: name}}``, all with display
    names. The playday on ``exclude_date`` itself does not count.
    """
    counts = Counter({_pair(*pair): count for pair, count in pair_counts.items()})
    for record in records:
        names = {_slot(slot): name for slot, name in assignments.get(record["Date"], {}).items()}
        regulars = [name for name in record["Players"] if name and not is_reserve_reference(name)]
        if record["Date"] == exclude_date:
            for pair in it.combinations(regulars, 2):
                counts[_pair(*pair)] = max(0, counts[_pair(*pair)] - 1)
            continue
        for label in record["Players"]:
            reserve = names.get(_slot(label)) if is_reserve_reference(label) else None
            if reserve:
                for name in regulars:
                    if name != reserve:
                        counts[_pair(reserve, name)] += 1
    return counts


def _goal(values):
    highest = max(values, default=0)
    return (highest, values.count(highest) if highest else 0, sum(v * v for v in values))


def _regulars(table):
    return [name for name in table if not is_reserve_reference(name)]


def _reserve_values(name, table, counts):
    return [counts.get(_pair(name, other), 0) for other in _regulars(table)]


def _regular_values(tables, counts):
    return [
        counts.get(_pair(a, b), 0)
        for table in tables for a, b in it.combinations(_regulars(table), 2)
    ]


def _best_seats(tables, names, counts, current):
    """Best ``{name: table index}``; at a tie as many as possible stay put."""
    seats = [i for i, table in enumerate(tables) if any(map(is_reserve_reference, table))]
    values = {
        (name, seat): _reserve_values(name, tables[seat], counts)
        for name in names for seat in seats
    }
    best = None
    for chosen in it.permutations(seats, len(names)):
        goal = _goal([v for name, seat in zip(names, chosen) for v in values[name, seat]])
        moved = sum(current.get(name) != seat for name, seat in zip(names, chosen))
        if best is None or (goal, moved, chosen) < best:
            best = (goal, moved, chosen)
    return best[0], dict(zip(names, best[2]))


def _swaps(tables):
    """Every trade of two seats that keeps at most one reserve per table."""
    for a, b in it.combinations(range(len(tables)), 2):
        for x, y in it.product(tables[a], tables[b]):
            if is_reserve_reference(x) and is_reserve_reference(y):
                continue
            swapped = [list(table) for table in tables]
            swapped[a][swapped[a].index(x)] = y
            swapped[b][swapped[b].index(y)] = x
            if all(sum(map(is_reserve_reference, swapped[i])) <= 1 for i in (a, b)):
                moves = [
                    (name, source, target)
                    for name, source, target in ((x, a, b), (y, b, a))
                    if not is_reserve_reference(name)
                ]
                yield moves, swapped


def _describe(tables, seats, counts):
    """Per reserve the table number, the table-mates and earlier meetings."""
    return [
        {
            "name": name,
            "table": seat + 1,
            "mates": _regulars(tables[seat]),
            "met": {
                other: counts[_pair(name, other)]
                for other in _regulars(tables[seat]) if counts.get(_pair(name, other), 0)
            },
        }
        for name, seat in sorted(seats.items(), key=lambda item: item[1])
    ]


def suggest_placement(tables, assigned, counts, reserve_load=None):
    """Compare the entered reserves with better placements.

    ``tables`` are the saved tables in order, ``assigned`` maps ``Reserve n``
    to a name. Returns ``current``, ``best`` and ``swap``:

    - ``current``: the entered placement, described per reserve;
    - ``best``: the best placement at the same tables with its ``assigned``
      names, or None when the entered placement is already as good;
    - ``swap``: the best division after one swap, or None when no swap brings a
      reserve less often to the same people without more repeats overall. Its
      ``tables`` carry the labels so that ``assigned`` stays valid as entered.
    """
    reserve_load = reserve_load or {}
    tables = [list(table) for table in tables]
    seat_of = {
        _slot(label): index for index, table in enumerate(tables)
        for label in table if is_reserve_reference(label)
    }
    assigned = {slot: name for slot, name in assigned.items() if name and slot in seat_of}
    names = sorted(assigned.values())
    regulars = {name for table in tables for name in _regulars(table)}
    double = next((name for name in names if names.count(name) > 1), None)
    if double:
        raise PlacementError(f"{double} staat op meer dan één reserveplaats.")
    playing = next((name for name in names if name in regulars), None)
    if playing:
        raise PlacementError(f"{playing} zit die dag al als gewone speler aan een tafel.")
    if not names:
        return {"current": [], "best": None, "swap": None}

    current = {name: seat_of[slot] for slot, name in assigned.items()}
    current_goal = _goal([
        value for name, seat in current.items()
        for value in _reserve_values(name, tables[seat], counts)
    ])
    best_goal, best_seats = _best_seats(tables, names, counts, current)
    best = None
    if best_goal < current_goal:
        slot_at = {seat: slot for slot, seat in seat_of.items()}
        best = {
            "assigned": {slot_at[seat]: name for name, seat in best_seats.items()},
            "reserves": _describe(tables, best_seats, counts),
        }
    return {
        "current": _describe(tables, current, counts),
        "best": best,
        "swap": _best_swap(
            tables, assigned, counts, reserve_load, best_goal, best_seats, set(seat_of)
        ),
    }


def _best_swap(tables, assigned, counts, reserve_load, best_goal, best_seats, slots):
    if best_goal[0] == 0:
        return None
    names = sorted(assigned.values())

    def total_goal(option, seats):
        return _goal(_regular_values(option, counts) + [
            v for name, seat in seats.items() for v in _reserve_values(name, option[seat], counts)
        ])

    limit = total_goal(tables, best_seats)
    found = None
    for moves, option in _swaps(tables):
        goal, seats = _best_seats(option, names, counts, best_seats)
        if goal >= best_goal:
            continue
        total = total_goal(option, seats)
        if total >= limit:
            continue
        # At a tie: move one player rather than two, then rotate reserve tables.
        load = sum(
            reserve_load.get(name, 0) for table in option
            if len(_regulars(table)) < len(table) for name in _regulars(table)
        )
        key = (total, len(moves), load, moves)
        if found is None or key < found[0]:
            found = (key, option, seats)
    if found is None:
        return None
    (_, _, _, moves), option, seats = found
    label_at = {seats[name]: slot for slot, name in assigned.items()}
    free = iter(sorted(slots - set(assigned)))
    labelled = []
    for index, table in enumerate(option):
        label = None
        if len(_regulars(table)) < len(table):
            label = label_at.get(index) or next(free)
        labelled.append(sorted(_regulars(table) + ([label] if label else [])))
    return {
        "moves": [
            {"name": name, "from": source + 1, "to": target + 1}
            for name, source, target in moves
        ],
        "tables": labelled,
        "reserves": _describe(labelled, seats, counts),
    }


def load_placement(play_date, tables, assigned, pair_counts, records, assignments, adapter):
    """``suggest_placement`` on stored data; every name becomes the player's name."""

    def display(name):
        known = adapter.find_player_id(name)
        return adapter.player_name(known) if known else " ".join(str(name).split())

    by_date = {
        day: {slot: display(name) for slot, name in slots.items()}
        for day, slots in assignments.items()
    }
    counts = meeting_counts(pair_counts, records, by_date, play_date)
    load = reserve_load_from_history(r for r in records if r["Date"] != play_date)
    return suggest_placement(
        tables, {slot: display(name) for slot, name in assigned.items()}, counts, load
    )
