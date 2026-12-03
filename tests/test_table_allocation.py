"""Table allocation (Fase 8): valid, deterministic, fair and at least as good as before."""

import csv
import itertools as it
import random
from collections import defaultdict

import pytest

from manillen_core.table_allocation import (
    AllocationError,
    allocate_tables,
    check_player_count,
    goal_of,
    reserve_load_from_history,
)
from manillen_functions import create_player_pool, make_groups_greedy


def _pool(count):
    return create_player_pool([f"P{i:02d}" for i in range(count)])[0]


def _history_counts(players, days, seed):
    rng = random.Random(seed)
    counts = defaultdict(int)
    for _ in range(days):
        shuffled = players[:]
        rng.shuffle(shuffled)
        for i in range(0, len(shuffled) - 3, 4):
            for pair in it.combinations(sorted(shuffled[i:i + 4]), 2):
                counts[pair] += 1
    return dict(counts)


@pytest.mark.parametrize("count", [3, 4, 6, 7, 9, 13, 17, 21, 24])
def test_every_player_once_tables_of_four_at_most_one_reserve(count):
    pool = _pool(count)
    results = allocate_tables(pool, {}, max_configs=5)
    assert results
    for _, tables in results:
        assert sorted(p for table in tables for p in table) == sorted(pool)
        assert all(len(table) == 4 for table in tables)
        assert all(sum(p.startswith("Reserve") for p in table) <= 1 for table in tables)


def test_same_players_and_history_give_the_same_proposals():
    pool = _pool(21)
    counts = _history_counts([p for p in pool if not p.startswith("Reserve")], 6, 3)
    shuffled = pool[:]
    random.Random(9).shuffle(shuffled)
    assert allocate_tables(pool, counts) == allocate_tables(shuffled, counts)


@pytest.mark.parametrize("count", [1, 2, 5])
def test_too_few_players_gives_a_clear_message(count):
    with pytest.raises(AllocationError, match="Kies 3, 4 of minstens 6 spelers"):
        check_player_count(_pool(count))


def test_finds_the_division_without_repeated_pairs():
    # 16 players who sat at the same four tables before: the best division
    # takes one player from each earlier table, so nobody sits together again.
    earlier = [[f"T{t}P{i}" for i in range(4)] for t in range(4)]
    counts = {pair: 1 for table in earlier for pair in it.combinations(sorted(table), 2)}
    players = [p for table in earlier for p in table]
    goal, tables = allocate_tables(players, counts)[0]
    assert goal[0] == 0
    for table in tables:
        assert len({p[:2] for p in table}) == 4


def test_unavoidable_repeats_are_spread_as_thin_as_possible():
    # Two earlier tables of 4 and two new tables: every split repeats 4 pairs.
    counts = {}
    for table in (("A", "B", "C", "D"), ("E", "F", "G", "H")):
        for pair in it.combinations(table, 2):
            counts[pair] = 1
    goal, tables = allocate_tables(list("ABCDEFGH"), counts)[0]
    assert goal[:2] == (1, 4)
    for table in tables:
        assert len(set(table) & set("ABCD")) == 2


def test_reserve_table_goes_to_players_who_had_it_least():
    pool = _pool(7)  # two tables, one reserve
    real = [p for p in pool if not p.startswith("Reserve")]
    load = {p: 5 for p in real}
    for p in real[:3]:
        load[p] = 0
    _, tables = allocate_tables(pool, {}, load)[0]
    reserve_table = next(t for t in tables if any(p.startswith("Reserve") for p in t))
    assert sorted(p for p in reserve_table if not p.startswith("Reserve")) == sorted(real[:3])


def test_reported_goal_matches_a_full_recount():
    pool = _pool(23)
    counts = _history_counts([p for p in pool if not p.startswith("Reserve")], 10, 4)
    load = {p: i % 4 for i, p in enumerate(pool)}
    for goal, tables in allocate_tables(pool, counts, load):
        assert goal == goal_of(tables, counts, load)


@pytest.mark.parametrize(
    ("count", "old_result"),
    # (highest count, pairs at that count) of the old greedy method on the same input.
    [(13, (3, 2)), (20, (2, 4)), (23, (2, 2)), (28, (2, 5)), (40, (1, 7))],
)
def test_at_least_as_good_as_the_old_method(count, old_result):
    players = [f"P{i:02d}" for i in range(count)]
    counts = _history_counts(players, 12, count)
    goal, _ = allocate_tables(_pool(count), counts)[0]
    assert goal[:2] <= old_result


def test_reserve_load_from_history_counts_tables_with_a_reserve():
    records = [
        {"Players": ["A", "B", "C", "Reserve 1"]},
        {"Players": ["D", "E", "F", "G"]},
        {"Players": ["A", "D", "E", "Reserve 2"]},
    ]
    assert reserve_load_from_history(records) == {"A": 2, "B": 1, "C": 1, "D": 1, "E": 1}


def test_make_groups_greedy_reads_counts_and_history(tmp_path):
    pairs = tmp_path / "pairings.csv"
    with pairs.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["Player1", "Player2", "Count"])
        for pair in it.combinations("ABCD", 2):
            writer.writerow([*pair, 3])
    history = tmp_path / "pairings_history.csv"
    history.write_text(
        "Date,Table,Players,Season,Location\n"
        "2026-01-01,1,A | B | E | Reserve 1,2026-2027,\n",
        encoding="utf-8",
    )
    pool = create_player_pool(list("ABCDEFG"))[0]
    results = make_groups_greedy(pool, 4, str(pairs), max_configs=3, history_filename=str(history))
    score, tables = results[0]
    # A-D are split two and two (so the highest count is 3, unavoidable); the
    # reserve table goes to C, D and F or G, who never had a reserve.
    assert score == 3
    assert all(len(set(table) & set("ABCD")) == 2 for table in tables)
    reserve_table = next(t for t in tables if "Reserve 1" in t)
    assert {"C", "D"} <= set(reserve_table) and not {"A", "B", "E"} & set(reserve_table)
    assert all(isinstance(table, tuple) for table in tables)
