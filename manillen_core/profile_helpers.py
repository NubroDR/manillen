"""Pure player-profile statistics for the public static mirror.

Only individual score and participant rows are used; legacy sources that hold
only counts never produce per-player statistics.
"""

from collections import defaultdict

from .reference_helpers import reserve_reference_token
from .score_helpers import (
    duplicate_game_keys,
    is_valid_game_score,
    standings_from_rows,
)

RECENT_FORM_PLAYDAYS = 5
GAMES_PER_TABLE = 3


def split_team(value):
    return [token.strip() for token in str(value).split("|") if token.strip()]


def _display_player(name, date_assignments):
    """Show an assigned reserve as ``Name*``; keep unassigned placeholders."""
    token = reserve_reference_token(name)
    if token is None:
        return name
    number = token.split(":", 1)[1]
    assigned = (
        date_assignments.get(name)
        or date_assignments.get(token)
        or date_assignments.get(f"Reserve {number}")
    )
    return f"{assigned}*" if assigned else name


def player_games(name, scores):
    """Return the valid games of ``name`` as dicts, oldest first.

    A game counts only when both teams have two players, the score is not
    a tie and the game row is not duplicated. The player is matched on their own seat, so games played as an
    assigned reserve stay with the reserve slot (reserve appearances are out
    of scope for the first release).
    """
    games = []
    duplicates = duplicate_game_keys(scores)
    for row in scores:
        if (row["Date"], row["Table"], row["Game"]) in duplicates:
            continue
        if not is_valid_game_score(row["Team1Score"], row["Team2Score"]):
            continue
        team1 = split_team(row["Team1Players"])
        team2 = split_team(row["Team2Players"])
        if len(team1) != 2 or len(team2) != 2:
            continue
        if name in team1:
            team, points_for, points_against = team1, row["Team1Score"], row["Team2Score"]
        elif name in team2:
            team, points_for, points_against = team2, row["Team2Score"], row["Team1Score"]
        else:
            continue
        partner = next((player for player in team if player != name), None)
        if partner is None:
            continue
        games.append({
            "date": row["Date"],
            "table": row["Table"],
            "game": row["Game"],
            "partner": partner,
            "won": points_for > points_against,
            "pointsFor": points_for,
            "pointsAgainst": points_against,
        })
    games.sort(key=lambda game: (game["date"], game["table"], game["game"]))
    return games


def recent_form(games, limit=RECENT_FORM_PLAYDAYS):
    """W-L per playday for the last ``limit`` playdays with valid games, newest first."""
    by_date = {}
    for game in games:
        entry = by_date.setdefault(game["date"], {"date": game["date"], "wins": 0, "losses": 0})
        entry["wins" if game["won"] else "losses"] += 1
    return [by_date[play_date] for play_date in sorted(by_date, reverse=True)[:limit]]


def perfect_tables(games):
    """Number of tables where the player won all three games (3-0)."""
    per_table = defaultdict(lambda: [0, 0])
    for game in games:
        record = per_table[(game["date"], game["table"])]
        record[0 if game["won"] else 1] += 1
    return sum(
        1 for wins, losses in per_table.values()
        if wins == GAMES_PER_TABLE and losses == 0
    )


def partner_overview(games, assignments):
    """All partners with games together, wins and win rate; most played first."""
    partners = {}
    for game in games:
        partner = _display_player(game["partner"], assignments.get(game["date"], {}))
        if reserve_reference_token(partner) is not None:
            continue
        entry = partners.setdefault(partner, {"partner": partner, "games": 0, "wins": 0})
        entry["games"] += 1
        entry["wins"] += int(game["won"])
    rows = [
        {**entry, "winRate": round(entry["wins"] / entry["games"], 3)}
        for entry in partners.values()
    ]
    rows.sort(key=lambda row: (
        -row["games"],
        -row["wins"],
        row["partner"].removesuffix("*").casefold(),
    ))
    return rows


def cumulative_season_standings(scores, season_by_date, seasons, assignments):
    """Return ``{season: [(date, standings), ...]}`` with running standings.

    Each entry ranks all valid games of the season up to and including that
    playday, with the same ordering as the Tussenstand.
    """
    by_season = defaultdict(list)
    for row in scores:
        season = season_by_date.get(row["Date"])
        if season in seasons:
            by_season[season].append(row)
    result = {}
    for season, rows in by_season.items():
        dates = sorted({row["Date"] for row in rows})
        result[season] = [
            (
                play_date,
                standings_from_rows(
                    [row for row in rows if row["Date"] <= play_date],
                    assignments,
                ),
            )
            for play_date in dates
        ]
    return result


def standing_position(standings, name):
    """1-based place of ``name`` in a standings list, or None if absent."""
    for index, row in enumerate(standings):
        if row["player"] == name:
            return index + 1
    return None


def ranking_history(name, cumulative):
    """Running rank of ``name`` after each playday of each tool season."""
    history = []
    for season in sorted(cumulative):
        for play_date, standings in cumulative[season]:
            place = standing_position(standings, name)
            if place is None:
                continue
            history.append({
                "season": season,
                "date": play_date,
                "rank": place,
                "rankedPlayers": len(standings),
            })
    return history
