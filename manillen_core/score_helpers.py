"""Pure score loading and standings logic shared with the NAS app."""

import csv
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from manillen_core.reference_adapter import ReferenceAdapter

try:
    from .data_helpers import load_pairing_records, load_reserve_assignments
except ImportError:
    from data_helpers import load_pairing_records, load_reserve_assignments

try:
    from .reference_helpers import reserve_reference_token
except ImportError:
    from reference_helpers import reserve_reference_token

DEFAULT_SCORES_FILE = Path(__file__).resolve().parent / "data" / "scores_history.csv"


GAMES_PER_TABLE = 3
PLAYERS_PER_TABLE = 4


def is_valid_game_score(team1_score, team2_score):
    return team1_score != team2_score


def _game_key(row):
    return (row["Date"], row["Table"], row["Game"])


def duplicate_game_keys(scores):
    """(Date, Table, Game) keys that occur more than once in the score rows.

    A duplicated game row is never counted; the source file is not changed.
    """
    counts = Counter(_game_key(row) for row in scores)
    return {key for key, count in counts.items() if count > 1}


def _score_date(play_date):
    if play_date is None:
        return date.today().isoformat()
    if isinstance(play_date, date):
        return play_date.isoformat()
    if isinstance(play_date, str):
        try:
            return date.fromisoformat(play_date).isoformat()
        except ValueError:
            pass
        if len(play_date) == 8 and play_date.isdigit():
            return f"{play_date[:4]}-{play_date[4:6]}-{play_date[6:]}"
    raise ValueError("play_date must be a date or string in YYYY-MM-DD / YYYYMMDD format")


def load_scores(scores_filename=str(DEFAULT_SCORES_FILE), play_date=None):
    selected_date = _score_date(play_date) if play_date is not None else None
    path = Path(scores_filename)
    if not path.exists():
        return []
    adapter = ReferenceAdapter.for_data_file(path)
    rows = []
    with path.open("r", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            if selected_date is not None and row.get("Date") != selected_date:
                continue
            try:
                row["Table"] = int(row["Table"])
                row["Game"] = int(row["Game"])
                row["Team1Score"] = int(row["Team1Score"])
                row["Team2Score"] = int(row["Team2Score"])
            except (TypeError, ValueError, KeyError):
                continue
            row["Team1Players"] = adapter.player_names(row["Team1Players"])
            row["Team2Players"] = adapter.player_names(row["Team2Players"])
            rows.append(row)
    return rows


def compute_standings(
    scores_filename=str(DEFAULT_SCORES_FILE),
    play_date=None,
    season=None,
    history_filename=None,
    reserve_assignments_filename=None,
    table_number=None,
):
    selected_date = _score_date(play_date) if play_date is not None else None
    scores = load_scores(scores_filename, selected_date)
    if table_number is not None:
        scores = [row for row in scores if row["Table"] == table_number]
    if season is not None:
        if history_filename is None:
            raise ValueError("history_filename is required when filtering by season")
        season_dates = {
            row["Date"]
            for row in load_pairing_records(history_filename)
            if row["Season"] == season
        }
        scores = [row for row in scores if row["Date"] in season_dates]

    assignments = {}
    if reserve_assignments_filename is not None:
        assignments = load_reserve_assignments(reserve_assignments_filename)
        adapter = ReferenceAdapter.for_data_file(scores_filename)
        assignments = {
            playday: {
                slot: adapter.player_name(reference)
                for slot, reference in playday_assignments.items()
            }
            for playday, playday_assignments in assignments.items()
        }
    return standings_from_rows(scores, assignments)


def standings_from_rows(scores, assignments=None):
    """Rank already-loaded score rows; assignments maps date -> slot -> name."""
    assignments = assignments or {}
    duplicates = duplicate_game_keys(scores)
    scores = [row for row in scores if _game_key(row) not in duplicates]
    standings = defaultdict(lambda: {"games_played": 0, "wins": 0, "points_for": 0, "points_against": 0})
    for row in scores:
        if not is_valid_game_score(row["Team1Score"], row["Team2Score"]):
            continue
        team1 = [name.strip() for name in row["Team1Players"].split("|") if name.strip()]
        team2 = [name.strip() for name in row["Team2Players"].split("|") if name.strip()]
        if len(team1) != 2 or len(team2) != 2:
            continue
        reserve_names = assignments.get(row["Date"], {})
        def assigned_player(name):
            slot = reserve_reference_token(name)
            if slot is None:
                return name
            number = slot.split(":", 1)[1]
            assigned = (
                reserve_names.get(name)
                or reserve_names.get(slot)
                or reserve_names.get(f"Reserve {number}")
                or name
            )
            return f"{assigned}*"

        team1 = [assigned_player(name) for name in team1]
        team2 = [assigned_player(name) for name in team2]
        game_scores = (row["Team1Score"], row["Team2Score"])
        for team_index, team in enumerate((team1, team2)):
            points_for, points_against = game_scores[team_index], game_scores[1 - team_index]
            for player in team:
                item = standings[player]
                item["games_played"] += 1
                item["wins"] += int(points_for > points_against)
                item["points_for"] += points_for
                item["points_against"] += points_against
    return sorted([
        {"player": player, **values, "point_diff": values["points_for"] - values["points_against"]}
        for player, values in standings.items()
    ], key=lambda row: (
        -row["wins"],
        -row["point_diff"],
        -row["games_played"],
        row["player"].casefold(),
    ))


def _is_counted_game(row):
    return (
        is_valid_game_score(row["Team1Score"], row["Team2Score"])
        and len([name for name in row["Team1Players"].split("|") if name.strip()]) == 2
        and len([name for name in row["Team2Players"].split("|") if name.strip()]) == 2
    )


def table_ranking(players, scores, assignments=None):
    """W-L ranking of one playday table (Speeldagen).

    ``players`` are the displayed seat names (assigned reserves as ``Name*``);
    ``scores`` are the score rows of this date and table. The place is decided
    by (wins, games) only: equal values share a place (standard competition
    ranking, e.g. 1, 2, 2, 2) and the name only orders rows within a place.
    No place is given when the table does not have four players or has no
    counted games. The table is complete with four players, three counted
    games and no duplicated game rows.
    """
    duplicates = duplicate_game_keys(scores)
    results = {
        row["player"].removesuffix("*"): row
        for row in standings_from_rows(scores, assignments)
    }
    rows = []
    for player in players:
        result = results.get(player.removesuffix("*"))
        wins = result["wins"] if result else 0
        games = result["games_played"] if result else 0
        rows.append({"player": player, "wins": wins, "losses": games - wins, "games": games})
    rows.sort(key=lambda row: (
        -row["wins"],
        -row["games"],
        row["player"].removesuffix("*").casefold(),
    ))
    valid_player_count = len(players) == PLAYERS_PER_TABLE
    if valid_player_count and any(row["games"] for row in rows):
        previous = None
        for index, row in enumerate(rows):
            key = (row["wins"], row["games"])
            if key != previous:
                place = index + 1
                previous = key
            row["place"] = place
    counted_games = {
        row["Game"]
        for row in scores
        if _game_key(row) not in duplicates and _is_counted_game(row)
    }
    return {
        "standings": rows,
        "complete": (
            valid_player_count
            and not duplicates
            and counted_games == set(range(1, GAMES_PER_TABLE + 1))
        ),
        "duplicateGames": sorted({key[2] for key in duplicates}),
        "validPlayerCount": valid_player_count,
    }
