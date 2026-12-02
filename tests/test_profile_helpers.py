"""Hand-calculated fixtures for Fase 5 profile statistics (F5-10 to F5-24)."""

from manillen_core.profile_helpers import (
    cumulative_season_standings,
    partner_overview,
    perfect_tables,
    player_games,
    ranking_history,
    recent_form,
)


def game(date, table, number, team1, team2, score1, score2):
    return {
        "Date": date,
        "Table": table,
        "Game": number,
        "Team1Players": team1,
        "Team2Players": team2,
        "Team1Score": score1,
        "Team2Score": score2,
    }


# Day 1, table 1: An wins all three games (3-0).
# Day 1, table 2: a tie and a malformed row must not count.
# Day 2, table 1: An plays with a reserve slot that is assigned to Zoë.
SCORES = [
    game("2026-01-10", 1, 1, "An | Bruno", "Carl | Dirk", 101, 40),
    game("2026-01-10", 1, 2, "An | Carl", "Bruno | Dirk", 101, 70),
    game("2026-01-10", 1, 3, "An | Dirk", "Bruno | Carl", 101, 99),
    game("2026-01-10", 2, 1, "Eva | Fien", "Gert | Hans", 101, 101),
    game("2026-01-10", 2, 2, "Eva", "Gert | Hans", 101, 10),
    game("2026-02-14", 1, 1, "An | Reserve 1", "Bruno | Carl", 50, 101),
    game("2026-02-14", 1, 2, "An | Bruno", "Carl | Reserve 1", 101, 80),
    game("2026-02-14", 1, 3, "An | Carl", "Bruno | Reserve 2", 30, 101),
]
ASSIGNMENTS = {"2026-02-14": {"Reserve 1": "Zoë"}}
SEASON_BY_DATE = {"2026-01-10": "2025-2026", "2026-02-14": "2025-2026"}


def test_player_games_skip_ties_and_malformed_teams():
    games = player_games("An", SCORES)
    assert len(games) == 6
    assert [game["won"] for game in games] == [True, True, True, False, True, False]
    assert player_games("Eva", SCORES) == []


def test_perfect_tables_counts_only_three_wins_at_one_table():
    assert perfect_tables(player_games("An", SCORES)) == 1
    # Bruno wins all three games at table 1 on day 2.
    assert perfect_tables(player_games("Bruno", SCORES)) == 1
    assert perfect_tables(player_games("Carl", SCORES)) == 0


def test_recent_form_is_newest_first_and_limited_to_five_playdays():
    assert recent_form(player_games("An", SCORES)) == [
        {"date": "2026-02-14", "wins": 1, "losses": 2},
        {"date": "2026-01-10", "wins": 3, "losses": 0},
    ]
    many = [
        game(f"2026-03-0{day}", 1, 1, "An | Bruno", "Carl | Dirk", 101, 10)
        for day in range(1, 8)
    ]
    form = recent_form(player_games("An", many))
    assert [day["date"] for day in form] == [
        "2026-03-07", "2026-03-06", "2026-03-05", "2026-03-04", "2026-03-03",
    ]


def test_partner_overview_marks_assigned_reserves_and_skips_placeholders():
    rows = partner_overview(player_games("An", SCORES), ASSIGNMENTS)
    assert rows == [
        {"partner": "Bruno", "games": 2, "wins": 2, "winRate": 1.0},
        {"partner": "Carl", "games": 2, "wins": 1, "winRate": 0.5},
        {"partner": "Dirk", "games": 1, "wins": 1, "winRate": 1.0},
        {"partner": "Zoë*", "games": 1, "wins": 0, "winRate": 0.0},
    ]
    unassigned = partner_overview(player_games("An", SCORES), {})
    assert all(row["partner"] != "Reserve 1" for row in unassigned)


def test_ranking_history_uses_running_season_standings():
    cumulative = cumulative_season_standings(
        SCORES, SEASON_BY_DATE, {"2025-2026"}, ASSIGNMENTS,
    )
    # After day 1: An 3W +94, Bruno 1W +28, Carl 1W -32, Dirk 1W -90.
    # After day 2: Bruno 4W +171, An 4W -7, Carl 2W -73, Reserve 2* 1W +71,
    # Dirk 1W -90, Zoë* 0W -72 (wins, then saldo, like the Tussenstand).
    assert ranking_history("An", cumulative) == [
        {"season": "2025-2026", "date": "2026-01-10", "rank": 1, "rankedPlayers": 4},
        {"season": "2025-2026", "date": "2026-02-14", "rank": 2, "rankedPlayers": 6},
    ]
    assert [point["rank"] for point in ranking_history("Dirk", cumulative)] == [4, 5]


def test_ranking_history_ignores_seasons_outside_the_tool_register():
    cumulative = cumulative_season_standings(
        SCORES, SEASON_BY_DATE, {"2026-2027"}, ASSIGNMENTS,
    )
    assert cumulative == {}
    assert ranking_history("An", cumulative) == []
