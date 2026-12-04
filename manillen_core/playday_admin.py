"""Save, replace, and delete whole playdays without ever writing invalid data.

A playday spans four files in the same directory: the tables in
``pairings_history.csv``, the partner counts in ``pairings.csv``, the scores in
``scores_history.csv`` and the reserve names in ``reserve_assignments.csv``.
Every change here rewrites the affected files in one call of
``replace_csv_files``. Deleted rows are first copied to a recovery file in the
``verwijderd/`` folder of the datastore root.
"""

import itertools as it
import json
from datetime import date, datetime, timezone
from pathlib import Path

from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.reference_helpers import is_reserve_reference
from manillen_core.safe_write import (
    DataWriteError,
    read_csv_rows,
    replace_csv_files,
    version_directory,
)
from manillen_core.season_helpers import DEFAULT_SEASON, migrate_pairing_history


HISTORY_FIELDS = ["Date", "Table", "Players", "Season", "Location"]
PAIR_FIELDS = ["Player1", "Player2", "Count"]
RECOVERY_FOLDER = "verwijderd"


class PlaydayExistsError(DataWriteError):
    """A playday already exists on the chosen date."""


def _iso_date(play_date):
    if isinstance(play_date, date):
        return play_date.isoformat()
    text = str(play_date or "").strip()
    if not text or text.casefold() == "none":
        raise DataWriteError("Kies eerst een datum voor de speeldag.")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as error:
        raise DataWriteError(f"'{text}' is geen geldige datum (JJJJ-MM-DD).") from error


def _dutch_date(iso):
    return date.fromisoformat(iso).strftime("%d-%m-%Y")


def _sibling(history_filename, name):
    return Path(history_filename).resolve().parent / name


def _tokens(players):
    return [token.strip() for token in str(players or "").split("|") if token.strip()]


def _pair_keys(tokens):
    people = [token for token in tokens if not is_reserve_reference(token)]
    return [tuple(sorted(pair)) for pair in it.combinations(people, 2)]


def _read_pair_counts(path):
    _, rows = read_csv_rows(path)
    counts = {}
    for row in rows:
        key = tuple(sorted(((row.get("Player1") or "").strip(), (row.get("Player2") or "").strip())))
        counts[key] = int((row.get("Count") or "0").strip() or 0)
    return counts


def _pair_rows(counts):
    return [
        {"Player1": first, "Player2": second, "Count": str(count)}
        for (first, second), count in sorted(counts.items())
    ]


def playday_summary(play_date, history_filename):
    """Return what exists on one date: tables, scored games and reserve names."""
    iso = _iso_date(play_date)
    _, history = read_csv_rows(history_filename)
    _, scores = read_csv_rows(_sibling(history_filename, "scores_history.csv"))
    _, reserves = read_csv_rows(_sibling(history_filename, "reserve_assignments.csv"))
    return {
        "date": iso,
        "tables": sum(1 for row in history if (row.get("Date") or "").strip() == iso),
        "scored_games": sum(1 for row in scores if (row.get("Date") or "").strip() == iso),
        "reserve_names": sum(1 for row in reserves if (row.get("Date") or "").strip() == iso),
    }


def describe_existing_playday(summary):
    """One Dutch sentence about an existing playday, for confirmation dialogs."""
    tables = summary["tables"]
    games = summary["scored_games"]
    return (
        f"Op {_dutch_date(summary['date'])} bestaat al een speeldag "
        f"({tables} {'tafel' if tables == 1 else 'tafels'}, "
        f"{games} {'spel' if games == 1 else 'spellen'} met scores)."
    )


def _datastore_root(history_filename):
    directory = version_directory(history_filename)
    if directory is not None:
        return directory.parent.parent
    return Path(history_filename).resolve().parent


def _write_recovery_file(history_filename, iso, reason, removed):
    folder = _datastore_root(history_filename) / RECOVERY_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = folder / f"speeldag-{iso}-{reason}-{stamp}.json"
    payload = {
        "datum": iso,
        "reden": reason,
        "tijdstip_utc": stamp,
        "gegevensmap": str(Path(history_filename).resolve().parent),
        "verwijderde_rijen": removed,
    }
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
    return path


def _plan_removal(iso, history_filename, pairs_filename):
    """Compute the files without the playday on ``iso`` and the removed rows."""
    history_fields, history = read_csv_rows(history_filename)
    scores_path = _sibling(history_filename, "scores_history.csv")
    reserves_path = _sibling(history_filename, "reserve_assignments.csv")
    score_fields, scores = read_csv_rows(scores_path)
    reserve_fields, reserves = read_csv_rows(reserves_path)

    removed_tables = [row for row in history if (row.get("Date") or "").strip() == iso]
    counts = _read_pair_counts(pairs_filename)
    for row in removed_tables:
        for key in _pair_keys(_tokens(row.get("Players"))):
            counts[key] = max(0, counts.get(key, 0) - 1)

    changes = {
        Path(history_filename): (
            history_fields or HISTORY_FIELDS,
            [row for row in history if (row.get("Date") or "").strip() != iso],
        ),
        Path(pairs_filename): (PAIR_FIELDS, _pair_rows(counts)),
    }
    removed = {"pairings_history.csv": removed_tables}
    removed_scores = [row for row in scores if (row.get("Date") or "").strip() == iso]
    if removed_scores:
        changes[scores_path] = (
            score_fields, [row for row in scores if (row.get("Date") or "").strip() != iso]
        )
        removed["scores_history.csv"] = removed_scores
    removed_reserves = [row for row in reserves if (row.get("Date") or "").strip() == iso]
    if removed_reserves:
        changes[reserves_path] = (
            reserve_fields, [row for row in reserves if (row.get("Date") or "").strip() != iso]
        )
        removed["reserve_assignments.csv"] = removed_reserves
    return changes, removed, counts


def _apply(changes, history_filename, iso, reason, removed):
    """Write the recovery file, then the data; drop the recovery file on failure."""
    recovery = None
    if any(removed.values()):
        recovery = _write_recovery_file(history_filename, iso, reason, removed)
    try:
        replace_csv_files(changes)
    except Exception:
        if recovery is not None:
            recovery.unlink(missing_ok=True)
        raise
    return recovery


def delete_playday(play_date, pairs_filename, history_filename):
    """Delete a playday with its scores and reserve names in one validated write.

    Returns a summary with the number of removed tables, scored games and
    reserve names, and the recovery file. Raises DataWriteError when there is
    no playday on that date.
    """
    iso = _iso_date(play_date)
    changes, removed, _ = _plan_removal(iso, history_filename, pairs_filename)
    if not removed["pairings_history.csv"]:
        raise DataWriteError(f"Op {_dutch_date(iso)} is er geen speeldag om te verwijderen.")
    recovery = _apply(changes, history_filename, iso, "verwijderd", removed)
    return {
        "date": iso,
        "tables": len(removed["pairings_history.csv"]),
        "scored_games": len(removed.get("scores_history.csv", [])),
        "reserve_names": len(removed.get("reserve_assignments.csv", [])),
        "removed_tables": removed["pairings_history.csv"],
        "recovery_file": str(recovery) if recovery else None,
    }


def save_playday(
    config,
    play_date,
    pairs_filename,
    history_filename,
    season=DEFAULT_SEASON,
    location="",
    replace=False,
):
    """Save a new playday: its tables and the raised partner counts, together.

    An existing playday on the same date is refused (PlaydayExistsError), or
    replaced when ``replace`` is true and none of its games has a score.
    """
    iso = _iso_date(play_date)
    adapter = ReferenceAdapter.for_data_file(history_filename)
    history_path = Path(history_filename)
    if history_path.exists() and not adapter.is_versioned:
        migrate_pairing_history(history_path)
    # Resolve every reference first: an unknown name or location changes nothing.
    location_token = adapter.location_id(location)
    tables = [[adapter.player_id(player) for player in group] for group in config]

    summary = playday_summary(iso, history_filename)
    removed = {}
    if summary["tables"]:
        if not replace:
            raise PlaydayExistsError(describe_existing_playday(summary))
        if summary["scored_games"]:
            raise PlaydayExistsError(
                describe_existing_playday(summary)
                + " Vervangen kan niet zolang er scores zijn; verwijder eerst die speeldag."
            )
        changes, removed, counts = _plan_removal(iso, history_filename, pairs_filename)
        history_fields, history_rows = changes[history_path]
        extra = {path: change for path, change in changes.items()
                 if path not in (history_path, Path(pairs_filename))}
    else:
        history_fields, history_rows = read_csv_rows(history_filename)
        counts = _read_pair_counts(pairs_filename)
        extra = {}
    history_fields = history_fields or HISTORY_FIELDS

    new_rows = []
    for number, tokens in enumerate(tables, start=1):
        for key in _pair_keys(tokens):
            counts[key] = counts.get(key, 0) + 1
        new_rows.append({
            "Date": iso,
            "Table": str(number),
            "Players": " | ".join(tokens),
            "Season": season,
            "Location": location_token,
        })

    changes = {
        history_path: (history_fields, list(history_rows) + new_rows),
        Path(pairs_filename): (PAIR_FIELDS, _pair_rows(counts)),
        **extra,
    }
    if removed:
        recovery = _apply(changes, history_filename, iso, "vervangen", removed)
    else:
        recovery = None
        replace_csv_files(changes)
    return {"date": iso, "tables": len(new_rows), "replaced": bool(removed),
            "recovery_file": str(recovery) if recovery else None}
