"""Pure season, legacy award, and Hall of Fame helpers."""

import csv
import os
import shutil
from pathlib import Path

try:
    from .data_helpers import DEFAULT_SEASON, load_pairing_records
    from .reference_adapter import ReferenceAdapter
    from .reference_helpers import normalize_reference_name
    from .safe_write import read_csv_rows, replace_csv_files, version_directory
    from .score_helpers import compute_standings, load_scores
except ImportError:
    from data_helpers import DEFAULT_SEASON, load_pairing_records
    from reference_adapter import ReferenceAdapter
    from reference_helpers import normalize_reference_name
    from safe_write import read_csv_rows, replace_csv_files, version_directory
    from score_helpers import compute_standings, load_scores


SEASONS_HEADER = ("Season", "SeasonNumber", "SeasonStartYear", "Status")
SEASON_AWARDS_FILE = "season_awards.csv"
SEASON_AWARDS_HEADER = ("Season", "Award", "PlayerID")
AWARD_FIELDS = ("Gold", "Silver", "Bronze", "RedLantern")
MIN_GAMES_FOR_AWARD = 3
LEGACY_SEASON_FILE = "seasons_history.csv"
LEGACY_PLAYDAYS_FILE = "seasons_playdays_legacy.csv"
HALL_OF_FAME_CHECK_FILE = "hall_of_fame_check.csv"


class SeasonError(ValueError):
    """A season change that is refused; the message is Dutch and meant for people."""


def _atomic_write_csv(path, fieldnames, rows):
    """Replace one CSV file; in an ID version only when the result is valid."""
    replace_csv_files({Path(path): (list(fieldnames), rows)})


def _ensure_preseason_backup(history_path):
    backup_path = Path(f"{history_path}.bak-pre-seasons")
    if backup_path.exists():
        if not backup_path.is_file():
            raise OSError(f"Season migration backup is not a file: {backup_path}")
        return backup_path
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with Path(history_path).open("rb") as source, backup_path.open("xb") as backup:
            created = True
            shutil.copyfileobj(source, backup)
            backup.flush()
            os.fsync(backup.fileno())
    except FileExistsError:
        pass
    except Exception:
        if created:
            backup_path.unlink(missing_ok=True)
        raise
    return backup_path


def migrate_pairing_history(history_path, default_season=DEFAULT_SEASON):
    """Back up and atomically add/fill the Season and Location columns."""
    history_path = Path(history_path)
    if not history_path.exists():
        return False

    _ensure_preseason_backup(history_path)
    with history_path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        original_fields = list(reader.fieldnames or [])
        if not original_fields:
            return False
        rows = list(reader)

    fields = original_fields.copy()
    for field in ("Season", "Location"):
        if field not in fields:
            fields.append(field)
    changed = fields != original_fields
    for row in rows:
        for field in fields:
            row.setdefault(field, "")
        if not (row.get("Season") or "").strip():
            row["Season"] = default_season
            changed = True
    if changed:
        _atomic_write_csv(history_path, fields, rows)
    return changed


def ensure_season_data(data_dir):
    """Create the initial register and safely migrate an existing history file."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    seasons_path = data_dir / "seasons.csv"
    if not seasons_path.exists() or seasons_path.stat().st_size == 0:
        _atomic_write_csv(seasons_path, SEASONS_HEADER, [{
            "Season": DEFAULT_SEASON,
            "SeasonNumber": "11",
            "SeasonStartYear": "2026",
            "Status": "actief",
        }])
    migrate_pairing_history(data_dir / "pairings_history.csv")


def load_seasons(seasons_path):
    path = Path(seasons_path)
    if not path.exists():
        return []
    seasons = []
    with path.open("r", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            label = (row.get("Season") or "").strip()
            if not label:
                continue
            try:
                number = int(row.get("SeasonNumber", ""))
                start_year = int(row.get("SeasonStartYear", ""))
            except (TypeError, ValueError):
                continue
            seasons.append({
                "Season": label,
                "SeasonNumber": number,
                "SeasonStartYear": start_year,
                "Status": (row.get("Status") or "").strip().casefold(),
            })
    return sorted(seasons, key=lambda row: row["SeasonNumber"])


def sort_season_rows_newest_first(rows):
    """Sort season display rows by season number, newest first."""
    return sorted(rows, key=lambda row: row[0], reverse=True)


def get_active_season(seasons_path):
    active = [row for row in load_seasons(seasons_path) if row["Status"] == "actief"]
    if len(active) != 1:
        raise ValueError("Er moet precies één actief seizoen zijn.")
    return active[0]


def _season_rows(seasons):
    return [{
        "Season": row["Season"],
        "SeasonNumber": row["SeasonNumber"],
        "SeasonStartYear": row["SeasonStartYear"],
        "Status": row["Status"],
    } for row in seasons]


def save_seasons(seasons_path, seasons):
    _atomic_write_csv(seasons_path, SEASONS_HEADER, _season_rows(seasons))


def next_season_values(seasons_path):
    seasons = load_seasons(seasons_path)
    if not seasons:
        return {"Season": DEFAULT_SEASON, "SeasonNumber": 11, "SeasonStartYear": 2026}
    number = max(row["SeasonNumber"] for row in seasons) + 1
    start_year = max(row["SeasonStartYear"] for row in seasons) + 1
    return {
        "Season": f"{start_year}-{start_year + 1}",
        "SeasonNumber": number,
        "SeasonStartYear": start_year,
    }


def append_season_and_close_current(seasons_path, new_label):
    seasons = load_seasons(seasons_path)
    active = [row for row in seasons if row["Status"] == "actief"]
    if len(active) != 1:
        raise SeasonError("Er moet precies één actief seizoen zijn.")
    label = str(new_label).strip()
    if not label or any(row["Season"] == label for row in seasons):
        raise SeasonError("Seizoensnaam is leeg of bestaat al.")
    next_values = next_season_values(seasons_path)
    for row in active:
        row["Status"] = "afgesloten"
    seasons.append({
        **next_values,
        "Season": label,
        "Status": "actief",
    })
    version = version_directory(seasons_path)
    if version is None:
        save_seasons(seasons_path, seasons)
        return
    # ID version: fix the awards of the closed season as PlayerIDs, in the
    # same validated write (review R-06, decision B5).
    closed = active[0]["Season"]
    awards = _award_rows_for(version, closed, ReferenceAdapter.for_data_file(seasons_path))
    awards_path = version / SEASON_AWARDS_FILE
    _, existing = read_csv_rows(awards_path)
    rows = [row for row in existing if row.get("Season") != closed] + awards
    replace_csv_files({
        Path(seasons_path): (list(SEASONS_HEADER), _season_rows(seasons)),
        awards_path: (list(SEASON_AWARDS_HEADER), rows),
    })


def _award_rows_for(version, season_label, adapter):
    """The awards of one season as rows, with the current pool (B5)."""
    standings = compute_standings(
        str(version / "scores_history.csv"),
        season=season_label,
        history_filename=str(version / "pairings_history.csv"),
    )
    awards = compute_tool_awards(standings, adapter.player_pool())
    return [
        {"Season": season_label, "Award": field, "PlayerID": adapter.player_id(awards[field])}
        for field in AWARD_FIELDS
        if awards.get(field)
    ]


def load_fixed_season_awards(seasons_path, adapter):
    """``{season: {award: current name}}`` from ``season_awards.csv``, if any."""
    path = Path(seasons_path).with_name(SEASON_AWARDS_FILE)
    _, rows = read_csv_rows(path)
    result = {}
    for row in rows:
        result.setdefault(row["Season"], {})[row["Award"]] = adapter.player_name(row["PlayerID"])
    return result


def season_playday_count(seasons_path, season_label):
    """The number of playdays saved for a season (dates in the history)."""
    history = Path(seasons_path).with_name("pairings_history.csv")
    return len({
        row["Date"] for row in load_pairing_records(history)
        if row["Season"] == season_label
    })


def reopen_season(seasons_path, season_label):
    """Reopen a closed season and return the label of a removed empty season.

    Review R-13, decision B7: a closed season always has an active successor,
    so reopening is allowed while that successor has no playdays; the empty
    successor is then removed. Only the most recently closed season can be
    reopened this way. In an ID version the fixed awards of the reopened
    season are removed in the same validated write: it is open again.
    """
    seasons = load_seasons(seasons_path)
    selected = next((row for row in seasons if row["Season"] == season_label), None)
    if selected is None or selected["Status"] != "afgesloten":
        raise SeasonError("Alleen een bestaand afgesloten seizoen kan worden heropend.")
    successors = [
        row for row in seasons
        if row["Status"] == "actief" and row["SeasonNumber"] > selected["SeasonNumber"]
    ]
    removed = None
    if successors:
        successor = successors[0]
        between = [
            row for row in seasons
            if selected["SeasonNumber"] < row["SeasonNumber"] < successor["SeasonNumber"]
            or row["SeasonNumber"] > successor["SeasonNumber"]
        ]
        if len(successors) > 1 or between:
            raise SeasonError(
                "Alleen het laatst afgesloten seizoen kan heropend worden, "
                f"en alleen zolang seizoen {successor['Season']} nog leeg is."
            )
        playdays = season_playday_count(seasons_path, successor["Season"])
        if playdays:
            raise SeasonError(
                f"Seizoen {successor['Season']} heeft al {playdays} "
                f"{'speeldag' if playdays == 1 else 'speeldagen'}. Heropenen kan alleen "
                "zolang het nieuwe seizoen nog geen speeldagen heeft. Verwijder eerst "
                "die speeldagen als het nieuwe seizoen een vergissing was."
            )
        removed = successor["Season"]
        seasons = [row for row in seasons if row is not successor]
    for row in seasons:
        if row["Status"] == "actief":
            row["Status"] = "afgesloten"
    selected["Status"] = "actief"
    version = version_directory(seasons_path)
    if version is None:
        save_seasons(seasons_path, seasons)
        return removed
    awards_path = version / SEASON_AWARDS_FILE
    changes = {Path(seasons_path): (list(SEASONS_HEADER), _season_rows(seasons))}
    if awards_path.exists():
        _, existing = read_csv_rows(awards_path)
        changes[awards_path] = (
            list(SEASON_AWARDS_HEADER),
            [row for row in existing if row.get("Season") != season_label],
        )
    replace_csv_files(changes)
    return removed


def season_for_date(history_path):
    return {row["Date"]: row["Season"] for row in load_pairing_records(history_path)}


def scores_for_season(scores_path, history_path, season_label):
    dates = {
        row["Date"]
        for row in load_pairing_records(history_path)
        if row["Season"] == season_label
    }
    return [row for row in load_scores(scores_path) if row["Date"] in dates]


def legacy_player_name(name, reference_adapter=None):
    """Return today's name for a player name from the legacy award files.

    The registry decides (review R-05, R-17): a player name or alias leads to
    the PlayerID and so to the current name, also after a rename. A name the
    registry does not know stays as written, as a former player; nothing is
    guessed. Without an ID version only the exact name (case and spaces
    ignored) of a known player is matched.
    """
    clean = " ".join(str(name).split())
    if not clean or reference_adapter is None:
        return clean
    if reference_adapter.is_versioned:
        player_id = reference_adapter.find_player_id(clean)
        return reference_adapter.player_name(player_id) if player_id else clean
    known = {
        normalize_reference_name(player): player
        for player in reference_adapter.active_players()
    }
    return known.get(normalize_reference_name(clean), clean)


def load_legacy_seasons(seasons_path, playdays_path=None, reference_adapter=None):
    path = Path(seasons_path)
    playdays_by_season = {}
    if playdays_path and Path(playdays_path).exists():
        with Path(playdays_path).open("r", encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                playdays_by_season.setdefault(row.get("Season", "").strip(), []).append(row)
    if not path.exists():
        return []
    result = []
    with path.open("r", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            try:
                pool_size = int(row.get("Pool", ""))
                number = int(row.get("SeasonNumber", ""))
            except (TypeError, ValueError):
                continue
            awards = {
                field: (row.get(field) or "").strip()
                for field in AWARD_FIELDS
            }
            if reference_adapter is not None:
                awards = {
                    field: " | ".join(
                        legacy_player_name(name, reference_adapter)
                        for name in awards[field].split("|")
                        if name.strip()
                    )
                    for field in AWARD_FIELDS
                }
            result.append({
                "Season": (row.get("Season") or "").strip(),
                "SeasonNumber": number,
                "Pool": pool_size,
                **awards,
                "Playdays": playdays_by_season.get((row.get("Season") or "").strip(), []),
            })
    return result


def load_season_playdays(history_path, season_label, reference_adapter=None):
    """Summarize current-tool-season dates and the attendees recorded per date."""
    attendees_by_date = {}
    locations_by_date = {}
    for row in load_pairing_records(history_path, reference_adapter):
        if row["Season"] == season_label:
            attendees_by_date.setdefault(row["Date"], set()).update(row["Players"])
            if row["Location"]:
                locations_by_date.setdefault(row["Date"], row["Location"])
    return [
        {
            "Date": play_date,
            "Location": locations_by_date.get(play_date, ""),
            "PlayersPresent": len(attendees),
        }
        for play_date, attendees in sorted(attendees_by_date.items())
    ]


def compute_legacy_hall_of_fame(seasons_path, pool_players, reference_adapter=None):
    pool_players = list(dict.fromkeys(str(name).strip() for name in pool_players if str(name).strip()))
    totals = {
        name: {"Gold": 0, "Silver": 0, "Bronze": 0, "RedLantern": 0}
        for name in pool_players
    }
    for season in load_legacy_seasons(seasons_path):
        for field in AWARD_FIELDS:
            for legacy_name in season[field].split("|"):
                legacy_name = legacy_name.strip()
                if legacy_name:
                    name = legacy_player_name(legacy_name, reference_adapter)
                    totals.setdefault(name, {award: 0 for award in AWARD_FIELDS})
                    totals[name][field] += 1
    return totals


def is_award_eligible(row, pool_players, minimum_games=MIN_GAMES_FOR_AWARD):
    """Whether a standings row competes for awards: a pool player (not a
    reserve) with at least ``minimum_games`` games. The season awards and the
    medals in the public standings use this one rule (review R-16, B6)."""
    pool = {str(name).casefold() for name in pool_players}
    return row["player"].casefold() in pool and row["games_played"] >= minimum_games


def compute_tool_awards(standings, pool_players, minimum_games=MIN_GAMES_FOR_AWARD):
    pool_by_fold = {str(name).casefold(): str(name) for name in pool_players}
    eligible = [
        row for row in standings
        if is_award_eligible(row, pool_players, minimum_games)
    ]
    eligible.sort(key=lambda row: (
        -row["wins"],
        -row["point_diff"],
        -row["games_played"],
        row["player"].casefold(),
    ))
    awards = {}
    for place, medal in enumerate(("Gold", "Silver", "Bronze")):
        if place < len(eligible):
            awards[medal] = pool_by_fold[eligible[place]["player"].casefold()]
    if eligible:
        awards["RedLantern"] = pool_by_fold[eligible[-1]["player"].casefold()]
    return awards


def compute_closed_season_awards(
    seasons_path,
    scores_path,
    history_path,
    pool_players,
    minimum_games=MIN_GAMES_FOR_AWARD,
):
    """Compute awards only for closed seasons from their score history."""
    result = []
    for season in load_seasons(seasons_path):
        if season["Status"] != "afgesloten":
            continue
        standings = compute_standings(
            str(scores_path),
            season=season["Season"],
            history_filename=str(history_path),
        )
        result.append((
            season["Season"],
            compute_tool_awards(standings, pool_players, minimum_games),
        ))
    return result


def compute_hall_of_fame(
    pool_players, legacy_seasons_path, tool_seasons=(), reference_adapter=None
):
    pool_players = list(dict.fromkeys(str(name).strip() for name in pool_players if str(name).strip()))
    totals = compute_legacy_hall_of_fame(
        legacy_seasons_path, pool_players, reference_adapter
    )
    for season, awards in tool_seasons:
        for field in AWARD_FIELDS:
            name = awards.get(field)
            if name:
                totals.setdefault(name, {award: 0 for award in AWARD_FIELDS})[field] += 1
    return [
        {"Player": name, **awards, "InPool": name in pool_players}
        for name, awards in sorted(
            totals.items(),
            key=lambda item: (
                -item[1]["Gold"],
                -item[1]["Silver"],
                -item[1]["Bronze"],
                item[1]["RedLantern"],
                item[0].casefold(),
            ),
        )
    ]
