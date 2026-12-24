"""Where a reserve sits best, from the tables and reserve names of earlier playdays."""

import itertools as it

import pytest

from manillen_core.data_helpers import (
    load_pairing_history,
    load_pairing_records,
    load_reserve_assignments,
)
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.reserve_placement import (
    PlacementError,
    load_placement,
    meeting_counts,
    suggest_placement,
)
from manillen_functions import load_pair_counts, update_pairs_in_csv
from reserve_assignments import get_reserve_assignments, save_reserve_assignments


DAY = "2026-12-10"
TABLES = [["An", "Bert", "Cis", "Reserve 1"], ["Dirk", "Els", "Fien", "Reserve 2"]]


def _record(day, *players):
    return {"Date": day, "Players": list(players)}


def test_meetings_count_reserve_and_regular_days_but_not_the_day_itself():
    records = [
        _record("2026-10-01", "An", "Bert", "Cis", "Reserve 1"),
        _record("2026-11-01", "An", "Dirk", "Els", "Reserve 2"),
        _record(DAY, "An", "Bert", "Dirk", "Reserve 1"),
    ]
    assignments = {
        "2026-10-01": {"RESERVE:1": "Jeroen"},
        "2026-11-01": {"Reserve 1": "Piet"},  # Reserve 2 was never named
        DAY: {"Reserve 1": "Jeroen"},
    }
    regular = {("An", "Bert"): 2, ("An", "Dirk"): 2, ("Bert", "Dirk"): 1, ("An", "Jeroen"): 1}

    counts = meeting_counts(regular, records, assignments, DAY)

    # Once as a regular player and once as a reserve.
    assert counts["An", "Jeroen"] == 2
    assert counts["Bert", "Jeroen"] == counts["Cis", "Jeroen"] == 1
    assert counts["Dirk", "Jeroen"] == 0
    assert (counts["An", "Bert"], counts["An", "Dirk"], counts["Bert", "Dirk"]) == (1, 1, 0)
    assert not any("Piet" in pair for pair in counts)


def test_one_reserve_moves_to_the_seat_without_repeats():
    result = suggest_placement(TABLES, {"Reserve 1": "Jeroen"}, {("An", "Jeroen"): 1})
    assert result["current"][0]["met"] == {"An": 1}
    assert result["best"]["assigned"] == {"Reserve 2": "Jeroen"}
    assert result["best"]["reserves"][0]["table"] == 2
    assert result["swap"] is None


def test_two_reserves_trade_seats_and_an_equal_placement_is_not_suggested():
    counts = {("An", "Jeroen"): 2, ("Dirk", "Piet"): 1}
    names = {"Reserve 1": "Jeroen", "Reserve 2": "Piet"}
    result = suggest_placement(TABLES, names, counts)
    assert result["best"]["assigned"] == {"Reserve 1": "Piet", "Reserve 2": "Jeroen"}
    assert suggest_placement(TABLES, result["best"]["assigned"], counts)["best"] is None
    assert suggest_placement(TABLES, names, {})["best"] is None


def test_a_single_reserve_seat_can_only_improve_with_a_swap():
    tables = [["An", "Bert", "Cis", "Reserve 1"], ["Dirk", "Els", "Fien", "Gust"]]
    result = suggest_placement(tables, {"Reserve 1": "Jeroen"}, {("An", "Jeroen"): 1})
    assert result["best"] is None
    swap = result["swap"]
    # One player changes tables rather than two.
    assert len(swap["moves"]) == 1
    assert swap["reserves"][0]["met"] == {}
    assert sorted(it.chain(*swap["tables"])) == sorted(it.chain(*tables))


def test_no_swap_when_it_only_moves_the_repeat_to_other_players():
    tables = [["An", "Bert", "Cis", "Reserve 1"], ["Dirk", "Els", "Fien", "Gust"]]
    everyone = [name for table in tables for name in table[:3]] + ["Gust"]
    counts = {tuple(sorted(pair)): 1 for pair in it.combinations(everyone + ["Jeroen"], 2)}
    assert suggest_placement(tables, {"Reserve 1": "Jeroen"}, counts)["swap"] is None


def test_a_swap_keeps_the_entered_slots_and_one_reserve_per_table():
    tables = TABLES + [["Gust", "Hans", "Ina", "Reserve 3"], ["Jan", "Kim", "Leo", "Mia"]]
    counts = {
        tuple(sorted((reserve, name))): 1
        for reserve in ("Piet", "Zeger")
        for name in ("An", "Dirk", "Gust")
    }
    names = {"Reserve 1": "Piet", "Reserve 3": "Zeger"}
    result = suggest_placement(tables, names, counts)
    swap = result["swap"]
    labels = {seat: number for number, table in enumerate(swap["tables"], start=1)
              for seat in table if seat.startswith("Reserve")}
    assert set(labels) == {"Reserve 1", "Reserve 2", "Reserve 3"}
    assert len(set(labels.values())) == 3
    assert {row["name"]: row["table"] for row in swap["reserves"]} == {
        name: labels[slot] for slot, name in names.items()
    }
    # What the swap promises is what the saved tables then show.
    after = suggest_placement(swap["tables"], names, counts)
    assert after["best"] is None
    assert after["current"] == swap["reserves"]


@pytest.mark.parametrize("assigned, message", [
    ({"Reserve 1": "Jeroen", "Reserve 2": "Jeroen"}, "meer dan één reserveplaats"),
    ({"Reserve 1": "Els"}, "al als gewone speler"),
])
def test_impossible_reserves_are_reported(assigned, message):
    with pytest.raises(PlacementError, match=message):
        suggest_placement(TABLES, assigned, {})


def test_stored_history_leads_to_a_swap_that_can_be_saved(tmp_path):
    (tmp_path / "AllPlayers.csv").write_text("An\n", encoding="utf-8")
    pairs, history = tmp_path / "pairings.csv", tmp_path / "pairings_history.csv"
    reserves = tmp_path / "reserve_assignments.csv"

    def save(day, tables, **options):
        update_pairs_in_csv(tables, str(pairs), history_filename=str(history), play_date=day,
                            season="2026-2027", **options)

    first = [["An", "Bert", "Cis", "Reserve 1"], ["Dirk", "Els", "Fien", "Gust"]]
    save("2026-10-01", first)
    save_reserve_assignments("2026-10-01", {"Reserve 1": "Jeroen"}, reserves)
    save(DAY, [["An", "Dirk", "Hans", "Reserve 1"], ["Ina", "Jan", "Kim", "Leo"]])

    def placement():
        return load_placement(
            DAY, [table for _, table in load_pairing_history(history)[DAY]],
            {"Reserve 1": " Jeroen "}, load_pair_counts(str(pairs)),
            load_pairing_records(history), load_reserve_assignments(reserves),
            ReferenceAdapter(tmp_path),
        )

    before = placement()
    assert before["current"][0]["met"] == {"An": 1}
    save_reserve_assignments(DAY, {"Reserve 1": "Jeroen"}, reserves)
    save(DAY, before["swap"]["tables"], replace=True, keep_reserve_names=True)

    after = placement()
    assert after["current"] == before["swap"]["reserves"]
    assert after["current"][0]["met"] == {} and after["swap"] is None
    assert get_reserve_assignments(DAY, reserves) == {"Reserve 1": "Jeroen"}
    assert get_reserve_assignments("2026-10-01", reserves) == {"Reserve 1": "Jeroen"}
