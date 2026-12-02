"""Fase 2: W-L ranking per Speeldagen table (F2-02 to F2-13), hand-calculated."""

from manillen_core.score_helpers import standings_from_rows, table_ranking

PLAYERS = ["An", "Bruno", "Carl", "Dirk"]


def game(number, team1, team2, score1, score2, table=1, date="2026-01-10"):
    return {
        "Date": date,
        "Table": table,
        "Game": number,
        "Team1Players": team1,
        "Team2Players": team2,
        "Team1Score": score1,
        "Team2Score": score2,
    }


def by_player(result):
    return {
        row["player"]: (row.get("place"), row["wins"], row["losses"], row["games"])
        for row in result["standings"]
    }


def test_complete_table_one_3_0_and_three_shared_second_places():
    # F2-01/F2-02/F2-03: AB-CD, AC-BD, AD-BC; An wins all three.
    scores = [
        game(1, "An | Bruno", "Carl | Dirk", 101, 50),
        game(2, "An | Carl", "Bruno | Dirk", 101, 99),
        game(3, "An | Dirk", "Bruno | Carl", 101, 10),
    ]
    result = table_ranking(PLAYERS, scores)
    assert result["complete"] is True
    assert result["duplicateGames"] == []
    assert sum(row["wins"] for row in result["standings"]) == 6
    assert by_player(result) == {
        "An": (1, 3, 0, 3),
        "Bruno": (2, 1, 2, 3),
        "Carl": (2, 1, 2, 3),
        "Dirk": (2, 1, 2, 3),
    }
    # F2-04/F2-05: same place, alphabetical order; saldo differs but is ignored.
    assert [row["player"] for row in result["standings"]] == ["An", "Bruno", "Carl", "Dirk"]
    assert all("saldo" not in row and "pointDiff" not in row for row in result["standings"])


def test_shared_first_place_uses_standard_competition_ranking():
    scores = [
        game(1, "An | Bruno", "Carl | Dirk", 101, 50),
        game(2, "An | Carl", "Bruno | Dirk", 101, 99),
        game(3, "Bruno | Carl", "An | Dirk", 101, 10),
    ]
    places = {player: values[0] for player, values in by_player(table_ranking(PLAYERS, scores)).items()}
    # An, Bruno and Carl are 2-1; Dirk is 0-3.
    assert places == {"An": 1, "Bruno": 1, "Carl": 1, "Dirk": 4}


def test_missing_game_and_missing_score_make_table_incomplete():
    # F2-07/F2-08: a row with a missing score is never loaded, so it is absent.
    scores = [
        game(1, "An | Bruno", "Carl | Dirk", 101, 50),
        game(2, "An | Carl", "Bruno | Dirk", 101, 99),
    ]
    result = table_ranking(PLAYERS, scores)
    assert result["complete"] is False
    assert by_player(result)["An"] == (1, 2, 0, 2)


def test_duplicate_game_row_is_not_counted_and_marks_table():
    # F2-09: game 2 appears twice; neither copy counts.
    scores = [
        game(1, "An | Bruno", "Carl | Dirk", 101, 50),
        game(2, "An | Carl", "Bruno | Dirk", 101, 99),
        game(2, "An | Carl", "Bruno | Dirk", 101, 99),
        game(3, "An | Dirk", "Bruno | Carl", 101, 10),
    ]
    result = table_ranking(PLAYERS, scores)
    assert result["complete"] is False
    assert result["duplicateGames"] == [2]
    assert by_player(result)["An"] == (1, 2, 0, 2)
    # The same rule applies to the Tussenstand.
    standings = {row["player"]: row["games_played"] for row in standings_from_rows(scores)}
    assert standings["An"] == 2


def test_table_without_four_players_gets_no_ranking():
    # F2-10
    players = ["An", "Bruno", "Carl"]
    result = table_ranking(players, [game(1, "An | Bruno", "Carl | Dirk", 101, 50)])
    assert result["validPlayerCount"] is False
    assert result["complete"] is False
    assert all("place" not in row for row in result["standings"])


def test_tie_game_is_invalid_and_not_counted():
    # F2-11
    scores = [
        game(1, "An | Bruno", "Carl | Dirk", 101, 101),
        game(2, "An | Carl", "Bruno | Dirk", 101, 99),
        game(3, "An | Dirk", "Bruno | Carl", 101, 10),
    ]
    result = table_ranking(PLAYERS, scores)
    assert result["complete"] is False
    assert by_player(result)["An"] == (1, 2, 0, 2)


def test_assigned_and_unassigned_reserves_keep_their_display_names():
    # F2-12
    players = ["An", "Bruno", "Carl", "Zoë*"]
    scores = [game(1, "An | Reserve 1", "Bruno | Carl", 101, 50, date="2026-02-14")]
    result = table_ranking(players, scores, {"2026-02-14": {"Reserve 1": "Zoë"}})
    assert by_player(result)["Zoë*"] == (1, 1, 0, 1)

    unassigned = ["An", "Bruno", "Carl", "Reserve 1"]
    result = table_ranking(unassigned, scores, {})
    assert by_player(result)["Reserve 1"] == (1, 1, 0, 1)


def test_table_without_scores_has_no_places():
    # F2-13
    result = table_ranking(PLAYERS, [])
    assert result["complete"] is False
    assert all(row["games"] == 0 and "place" not in row for row in result["standings"])
