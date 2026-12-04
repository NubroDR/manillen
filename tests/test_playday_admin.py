import csv
import json
import os
from pathlib import Path

import pytest

from data_paths import validate_active_data
from manillen_core import safe_write
from manillen_core.playday_admin import (
    PlaydayExistsError,
    delete_playday,
    playday_summary,
    save_playday,
)
from manillen_core.safe_write import DataWriteError, replace_csv_files
from manillen_functions import update_pairs_in_csv
from reserve_assignments import save_reserve_assignments
from score_functions import save_game_scores
from tests.test_reference_adapter import _activate_version


DAY = "2026-10-17"
FIRST = [("An", "Bruno", "José", "Fred")]
SECOND = [("An", "José", "Bruno", "Reserve 1")]


@pytest.fixture
def id_store(tmp_path):
    root = tmp_path / "store"
    root.mkdir()
    version = _activate_version(root)
    return root, version


@pytest.fixture
def legacy_store(tmp_path):
    root = tmp_path / "legacy"
    root.mkdir()
    (root / "AllPlayers.csv").write_text("An\nBruno\nJosé\nFred\n", encoding="utf-8")
    (root / "pairings_history.csv").write_text(
        "Date,Table,Players,Season,Location\n"
        "2026-10-10,1,An | Bruno | José | Fred,2026-2027,Gent\n",
        encoding="utf-8",
    )
    (root / "pairings.csv").write_text("Player1,Player2,Count\n", encoding="utf-8")
    return root, root


def _snapshot(directory):
    return {
        path.name: path.read_bytes()
        for path in sorted(Path(directory).glob("*.csv"))
    }


def _pairs(directory):
    """Partner counts; a count of 0 means the same as a missing pair."""
    with (Path(directory) / "pairings.csv").open(encoding="utf-8", newline="") as file:
        return {
            tuple(sorted((row["Player1"], row["Player2"]))): int(row["Count"])
            for row in csv.DictReader(file)
            if int(row["Count"])
        }


def _save(directory, config, play_date=DAY, **kwargs):
    return update_pairs_in_csv(
        config,
        str(Path(directory) / "pairings.csv"),
        history_filename=str(Path(directory) / "pairings_history.csv"),
        play_date=play_date,
        season="2026-2027",
        **kwargs,
    )


@pytest.mark.parametrize("store_name", ["id_store", "legacy_store"])
def test_second_save_on_the_same_date_is_refused_and_changes_nothing(store_name, request):
    _, directory = request.getfixturevalue(store_name)
    _save(directory, FIRST)
    before = _snapshot(directory)

    with pytest.raises(PlaydayExistsError, match="Op 2026-10-17 bestaat al een speeldag "
                                                 r"\(1 tafel, 0 spellen met scores\)"):
        _save(directory, SECOND)

    assert _snapshot(directory) == before


def test_replacing_without_scores_gives_exactly_the_new_tables_and_counts(id_store, tmp_path):
    root, directory = id_store
    pairs_before = _pairs(directory)
    _save(directory, FIRST)

    result = _save(directory, SECOND, replace=True)

    assert result["replaced"] is True
    validate_active_data(root)
    with (directory / "pairings_history.csv").open(encoding="utf-8", newline="") as file:
        day_rows = [row for row in csv.DictReader(file) if row["Date"] == DAY]
    assert [row["Players"] for row in day_rows] == ["plr_abcde | plr_mnpqr | plr_fghjk | RESERVE:1"]

    # The counts equal those of a store where only the second layout was saved.
    fresh_root = tmp_path / "fresh"
    fresh_root.mkdir()
    fresh = _activate_version(fresh_root)
    _save(fresh, SECOND)
    assert _pairs(directory) == _pairs(fresh)
    assert sum(_pairs(directory).values()) == sum(pairs_before.values()) + 3
    recovery = json.loads(Path(result["recovery_file"]).read_text(encoding="utf-8"))
    assert recovery["reden"] == "vervangen"
    assert len(recovery["verwijderde_rijen"]["pairings_history.csv"]) == 1


def test_replacing_a_playday_with_scores_is_refused(id_store):
    _, directory = id_store
    _save(directory, FIRST)
    save_game_scores(DAY, [{
        "table": 1, "game": 1, "team1": ["An", "Bruno"], "team2": ["José", "Fred"],
        "team1_score": 101, "team2_score": 40,
    }], str(directory / "scores_history.csv"))
    before = _snapshot(directory)

    with pytest.raises(PlaydayExistsError, match="Vervangen kan niet zolang er scores zijn"):
        _save(directory, SECOND, replace=True)

    assert _snapshot(directory) == before


def test_deleting_a_playday_with_scores_and_reserves_keeps_the_data_valid(id_store):
    root, directory = id_store
    pairs_before = _pairs(directory)
    _save(directory, SECOND)
    save_game_scores(DAY, [{
        "table": 1, "game": 1, "team1": ["An", "José"], "team2": ["Bruno", "Reserve 1"],
        "team1_score": 101, "team2_score": 40,
    }], str(directory / "scores_history.csv"))
    save_reserve_assignments(DAY, {"Reserve 1": "Fred"}, directory / "reserve_assignments.csv")
    assert playday_summary(DAY, directory / "pairings_history.csv") == {
        "date": DAY, "tables": 1, "scored_games": 1, "reserve_names": 1,
    }

    result = delete_playday(DAY, directory / "pairings.csv", directory / "pairings_history.csv")

    validate_active_data(root)
    assert (result["tables"], result["scored_games"], result["reserve_names"]) == (1, 1, 1)
    assert _pairs(directory) == pairs_before
    assert playday_summary(DAY, directory / "pairings_history.csv")["tables"] == 0
    recovery_path = Path(result["recovery_file"])
    assert recovery_path.parent == root / "verwijderd"
    recovery = json.loads(recovery_path.read_text(encoding="utf-8"))
    assert recovery["datum"] == DAY
    assert set(recovery["verwijderde_rijen"]) == {
        "pairings_history.csv", "scores_history.csv", "reserve_assignments.csv",
    }


def test_deleting_a_date_without_playday_is_refused(id_store):
    _, directory = id_store
    before = _snapshot(directory)

    with pytest.raises(DataWriteError, match="geen speeldag"):
        delete_playday(DAY, directory / "pairings.csv", directory / "pairings_history.csv")

    assert _snapshot(directory) == before


@pytest.mark.parametrize("play_date", [None, "", "None"])
def test_a_playday_needs_a_date_instead_of_falling_back_to_today(id_store, play_date):
    _, directory = id_store
    before = _snapshot(directory)

    with pytest.raises(DataWriteError, match="Kies eerst een datum"):
        _save(directory, FIRST, play_date=play_date)

    assert _snapshot(directory) == before


def test_a_failure_halfway_through_restores_the_files_already_replaced(id_store, monkeypatch):
    _, directory = id_store
    before = _snapshot(directory)
    real_replace = os.replace
    calls = {"count": 0}

    def failing_replace(source, target):
        calls["count"] += 1
        if calls["count"] == 2:
            raise OSError("disk full")
        return real_replace(source, target)

    monkeypatch.setattr(safe_write.os, "replace", failing_replace)

    with pytest.raises(OSError, match="disk full"):
        _save(directory, FIRST)

    monkeypatch.setattr(safe_write.os, "replace", real_replace)
    assert _snapshot(directory) == before
    assert not list(directory.glob(".*.tmp"))


def test_an_invalid_result_is_refused_before_anything_is_written(id_store):
    _, directory = id_store
    before = _snapshot(directory)
    history = directory / "pairings_history.csv"
    with history.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader) * 2

    with pytest.raises(ValueError, match="Duplicate table"):
        replace_csv_files({history: (list(reader.fieldnames), rows)})

    assert _snapshot(directory) == before


def test_save_playday_returns_a_summary(id_store):
    _, directory = id_store

    result = save_playday(FIRST, DAY, directory / "pairings.csv", directory / "pairings_history.csv")

    assert result == {"date": DAY, "tables": 1, "replaced": False, "recovery_file": None}
