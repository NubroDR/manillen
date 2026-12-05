"""Fase 3 step 4 (R-06, decision B5): awards of a closed season are fixed."""
import csv

import pytest

from data_paths import validate_active_data
from generate_static_snapshot import build_snapshot
from manillen_core import registry_admin
from manillen_core.season_helpers import (
    append_season_and_close_current,
    is_award_eligible,
    load_seasons,
    reopen_season,
)
from score_functions import save_game_scores
from tests.test_reference_adapter import _activate_version
from versioned_data import validate_version_directory

SEASON = "2026-2027"
AN, BRUNO, JOSE = "plr_abcde", "plr_fghjk", "plr_mnpqr"


@pytest.fixture
def closed_store(tmp_path):
    """One table (An, Bruno, José, Fred) with three games; An wins them all.

    Eligible pool players: An 3 wins, Bruno 1 win (-21), José 1 win (-41);
    Fred is not in the pool. So: gold An, silver Bruno, bronze and lantern José.
    """
    root = tmp_path / "store"
    root.mkdir()
    version = _activate_version(root)
    games = [
        {"table": 1, "game": 1, "team1": ["An", "Bruno"], "team2": ["José", "Fred"],
         "team1_score": 101, "team2_score": 50},
        {"table": 1, "game": 2, "team1": ["An", "José"], "team2": ["Bruno", "Fred"],
         "team1_score": 101, "team2_score": 60},
        {"table": 1, "game": 3, "team1": ["An", "Fred"], "team2": ["Bruno", "José"],
         "team1_score": 101, "team2_score": 70},
    ]
    save_game_scores("2026-10-10", games, str(version / "scores_history.csv"))
    append_season_and_close_current(version / "seasons.csv", "2027-2028")
    return root, version


def _award_rows(version):
    with (version / "season_awards.csv").open(encoding="utf-8", newline="") as file:
        return [(row["Season"], row["Award"], row["PlayerID"]) for row in csv.DictReader(file)]


def _season_awards(root):
    _, files = build_snapshot(root)
    return files[f"seasons/{SEASON}.json"]["awards"]


def test_closing_a_season_fixes_its_awards_as_player_ids(closed_store):
    root, version = closed_store
    validate_active_data(root)
    assert _award_rows(version) == [
        (SEASON, "Gold", AN), (SEASON, "Silver", BRUNO),
        (SEASON, "Bronze", JOSE), (SEASON, "RedLantern", JOSE),
    ]
    assert _season_awards(root) == {
        "Gold": "An", "Silver": "Bruno", "Bronze": "José", "RedLantern": "José",
    }


def test_a_pool_change_after_closing_keeps_the_awards(closed_store):
    """R-06: before, the gold went to Bruno once An left the pool."""
    root, _ = closed_store
    registry_admin.set_player_status(AN, False, True, data_root=root)

    awards = _season_awards(root)

    assert awards["Gold"] == "An"
    _, files = build_snapshot(root)
    hall = {row["Player"]: row for row in files["hall-of-fame.json"]}
    assert hall["An"]["Gold"] == 1 and hall["An"]["InPool"] is False
    assert hall["Bruno"]["Gold"] == 0 and hall["Bruno"]["Silver"] == 1


def test_a_renamed_winner_keeps_the_award_under_the_new_name(closed_store):
    root, _ = closed_store
    registry_admin.rename_player(AN, "Anneke", data_root=root)
    assert _season_awards(root)["Gold"] == "Anneke"


@pytest.mark.parametrize("row", [
    [SEASON, "Gold", "plr_zzzzz"],          # unknown player
    ["1999-2000", "Gold", AN],              # unknown season
    [SEASON, "Platinum", AN],               # unknown award
    [SEASON, "Silver", AN],                 # second silver of the season
])
def test_invalid_award_rows_make_the_version_invalid(closed_store, row):
    _, version = closed_store
    with (version / "season_awards.csv").open("a", encoding="utf-8", newline="") as file:
        csv.writer(file, lineterminator="\r\n").writerow(row)
    with pytest.raises(ValueError, match="season award"):
        validate_version_directory(version)


def test_standings_mark_who_can_get_a_medal(closed_store):
    """R-16 / B6: the same rule as the season awards; Fred is not in the pool."""
    root, _ = closed_store
    _, files = build_snapshot(root)
    season = files[f"seasons/{SEASON}.json"]
    flags = {row["player"]: row["eligible"] for row in season["standings"]}
    assert flags == {"An": True, "Bruno": True, "José": True, "Fred": False}
    day = {row["player"]: row["eligible"] for row in season["playdays"][0]["standings"]}
    assert day == flags


@pytest.mark.parametrize("row, eligible", [
    ({"player": "An", "games_played": 3}, True),
    ({"player": "an", "games_played": 3}, True),
    ({"player": "An", "games_played": 2}, False),       # too few games
    ({"player": "An*", "games_played": 3}, False),      # as a reserve
    ({"player": "Fred", "games_played": 9}, False),     # not in the pool
])
def test_award_eligibility_rule(row, eligible):
    assert is_award_eligible(row, ["An", "Bruno"]) is eligible


def test_a_version_without_the_awards_file_stays_valid(tmp_path):
    root = tmp_path / "store"
    root.mkdir()
    version = _activate_version(root)
    assert not (version / "season_awards.csv").exists()
    validate_version_directory(version)


def test_reopening_removes_the_empty_season_and_the_fixed_awards(closed_store):
    """R-13 (B7): the season is open again, so its awards are no longer fixed."""
    root, version = closed_store

    removed = reopen_season(version / "seasons.csv", "2026-2027")

    assert removed == "2027-2028"
    assert [(row["Season"], row["Status"]) for row in load_seasons(version / "seasons.csv")] == [
        ("2026-2027", "actief"),
    ]
    assert _award_rows(version) == []
    # An open season shows no awards yet.
    assert not any(_season_awards(root).values())
    validate_active_data(root)
