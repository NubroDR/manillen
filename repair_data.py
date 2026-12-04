"""Repair the two known kinds of damage in a Manillen datastore.

1. A playday saved twice on one date (review finding R-02): the same table
   numbers appear twice on that date. A save that only repeats rows of an
   earlier save is removed automatically. When the saves really differ, the
   organiser chooses with ``--behoud eerste`` or ``--behoud laatste``; nothing
   is guessed. The partner counts of the removed saves are lowered again.
2. Orphaned rows after deleting a playday with scores (R-01): scores and
   reserve names that belong to a table or reserve slot that no longer exists
   are removed.

Without ``--toepassen`` this only shows what would change (a dry run). With
``--toepassen`` it first copies the active data, verified, to
``herstel-backups/<tijdstip>/`` in the datastore (visible in File Station on the
NAS), stores every removed row in ``verwijderd/``, and then writes all files in
one validated step. ``--backup`` makes an extra full backup outside the
datastore. Problems of any other kind are reported, never guessed at.

Usage (in the Portainer console of the container, or with docker exec):
    python repair_data.py [--data-dir DIR] [--namen]
    python repair_data.py --toepassen [--behoud eerste|laatste] [--backup MAP]
"""

import argparse
import hashlib
import itertools as it
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from data_paths import DATA_DIR, active_data_dir
from data_versions import create_full_backup
from manillen_core.data_problems import explain_data_problem
from manillen_core.reference_helpers import is_reserve_reference, reserve_reference_token
from manillen_core.safe_write import read_csv_rows, replace_csv_files


HISTORY = "pairings_history.csv"
PAIRS = "pairings.csv"
SCORES = "scores_history.csv"
RESERVES = "reserve_assignments.csv"


def _value(row, field):
    return (row.get(field) or "").strip()


def _tokens(players):
    return [token.strip() for token in str(players or "").split("|") if token.strip()]


def _pair_keys(tokens):
    people = [token for token in tokens if not is_reserve_reference(token)]
    return [tuple(sorted(pair)) for pair in it.combinations(people, 2)]


def _saves_per_date(history):
    """Split each date's rows, in file order, into saves that each restart at a
    table number already seen."""
    saves = {}
    for index, row in enumerate(history):
        date = _value(row, "Date")
        blocks = saves.setdefault(date, [[]])
        if any(_value(history[i], "Table") == _value(row, "Table") for i in blocks[-1]):
            blocks.append([])
        blocks[-1].append(index)
    return saves


def _signature(row):
    return tuple(_value(row, field) for field in ("Date", "Table", "Players", "Season", "Location"))


def plan_repair(directory, keep=None):
    """Return the planned changes and a description; reads only."""
    directory = Path(directory)
    history_fields, history = read_csv_rows(directory / HISTORY)
    pair_fields, pair_rows = read_csv_rows(directory / PAIRS)
    score_fields, scores = read_csv_rows(directory / SCORES)
    reserve_fields, reserves = read_csv_rows(directory / RESERVES)
    players_path = directory / "players.csv"
    player_ids = None
    if players_path.exists() and (directory.parent.name == "versions"):
        player_ids = {_value(row, "PlayerID") for row in read_csv_rows(players_path)[1]}

    removed = {HISTORY: [], SCORES: [], RESERVES: []}
    duplicates = []
    drop_history = set()
    score_tables = {}
    for row in scores:
        key = (_value(row, "Date"), _value(row, "Table"))
        score_tables[key] = score_tables.get(key, 0) + 1
    for date, blocks in sorted(_saves_per_date(history).items()):
        if len(blocks) < 2:
            continue
        # A save that only repeats rows of an earlier save is a plain repeat.
        distinct, repeats = [], []
        for block in blocks:
            rows = {_signature(history[i]) for i in block}
            if any(rows <= {_signature(history[i]) for i in kept} for kept in distinct):
                repeats.append(block)
            else:
                distinct.append(block)
        if len(distinct) == 1:
            kept = distinct[0]
        elif keep in ("eerste", "laatste"):
            kept = distinct[0] if keep == "eerste" else distinct[-1]
        else:
            kept = None
        duplicates.append({
            "date": date,
            "saves": [[history[i] for i in block] for block in blocks],
            "kept": blocks.index(kept) if kept is not None else None,
            "repeats": [blocks.index(block) for block in repeats],
            "choice_needed": len(distinct) > 1,
            "scores": [
                sum(score_tables.get((date, _value(history[i], "Table")), 0) for i in block)
                for block in blocks
            ],
        })
        if kept is not None:
            drop_history.update(i for block in blocks if block is not kept for i in block)

    counts = {
        tuple(sorted((_value(row, "Player1"), _value(row, "Player2")))): int(_value(row, "Count") or 0)
        for row in pair_rows
    }
    for index in sorted(drop_history):
        row = history[index]
        removed[HISTORY].append(row)
        for key in _pair_keys(_tokens(row.get("Players"))):
            counts[key] = max(0, counts.get(key, 0) - 1)
    kept_history = [row for index, row in enumerate(history) if index not in drop_history]

    tables = {(_value(row, "Date"), _value(row, "Table")) for row in kept_history}
    slots = {
        (_value(row, "Date"), reserve_reference_token(token))
        for row in kept_history
        for token in _tokens(row.get("Players"))
        if is_reserve_reference(token)
    }

    kept_scores = []
    for row in scores:
        date = _value(row, "Date")
        reserve_tokens = [
            reserve_reference_token(token)
            for column in ("Team1Players", "Team2Players")
            for token in _tokens(row.get(column))
            if is_reserve_reference(token)
        ]
        if (date, _value(row, "Table")) not in tables or any(
            (date, token) not in slots for token in reserve_tokens
        ):
            removed[SCORES].append(row)
        else:
            kept_scores.append(row)

    kept_reserves, seen = [], set()
    for row in reserves:
        key = (_value(row, "Date"), reserve_reference_token(_value(row, "Slot")))
        person = _value(row, "PlayerID") if "PlayerID" in row else _value(row, "Name")
        unknown_person = player_ids is not None and person not in player_ids
        if key not in slots or key in seen or unknown_person:
            removed[RESERVES].append(row)
        else:
            seen.add(key)
            kept_reserves.append(row)

    changes = {}
    if removed[HISTORY]:
        changes[directory / HISTORY] = (history_fields, kept_history)
        changes[directory / PAIRS] = (
            pair_fields or ["Player1", "Player2", "Count"],
            [{"Player1": a, "Player2": b, "Count": str(c)} for (a, b), c in sorted(counts.items())],
        )
    if removed[SCORES]:
        changes[directory / SCORES] = (score_fields, kept_scores)
    if removed[RESERVES]:
        changes[directory / RESERVES] = (reserve_fields, kept_reserves)
    return {
        "changes": changes,
        "removed": removed,
        "duplicates": duplicates,
        "choice_needed": any(item["kept"] is None for item in duplicates),
    }


def describe(plan, show_names=False):
    lines = []
    for item in plan["duplicates"]:
        if item["kept"] is None:
            lines.append(
                f"- {item['date']}: de speeldag is {len(item['saves'])} keer bewaard, met "
                "verschillende indelingen. Kies met --behoud eerste of --behoud laatste "
                "welke bewaring blijft; zonder keuze wordt deze datum niet hersteld."
            )
        else:
            lines.append(
                f"- {item['date']}: de speeldag is {len(item['saves'])} keer bewaard; "
                f"bewaring {item['kept'] + 1} blijft, de andere gaan weg (en hun paartellingen)."
            )
        for number, save in enumerate(item["saves"], start=1):
            index = number - 1
            if item["kept"] is None:
                marker = "herhaling, gaat weg" if index in item["repeats"] else "keuze"
            else:
                marker = "blijft" if index == item["kept"] else "weg"
            tables = ", ".join(_value(row, "Table") for row in save)
            detail = (f"tafel(s) {tables}; {item['scores'][index]} score(s) op deze "
                      "tafelnummers")
            if show_names:
                detail += ": " + " / ".join(_value(row, "Players") for row in save)
            lines.append(f"    bewaring {number} ({marker}): {detail}")
    if plan["removed"][SCORES]:
        dates = sorted({_value(row, "Date") for row in plan["removed"][SCORES]})
        lines.append(f"- {len(plan['removed'][SCORES])} score(s) zonder tafel of reserveplaats "
                     f"worden verwijderd ({', '.join(dates)}).")
    if plan["removed"][RESERVES]:
        dates = sorted({_value(row, "Date") for row in plan["removed"][RESERVES]})
        lines.append(f"- {len(plan['removed'][RESERVES])} reservenaam/-namen zonder reserveplaats "
                     f"worden verwijderd ({', '.join(dates)}).")
    return lines


def backup_active_data(data_root, directory):
    """Copy the active data (the version folder and manifest, or the legacy CSVs)
    to ``herstel-backups/<tijdstip>/`` in the datastore and verify the copy."""
    data_root, directory = Path(data_root), Path(directory)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = data_root / "herstel-backups" / stamp
    if directory == data_root:
        sources = {path: target / path.name for path in sorted(data_root.glob("*.csv"))}
    else:
        sources = {
            path: target / "versions" / directory.name / path.relative_to(directory)
            for path in sorted(directory.rglob("*")) if path.is_file()
        }
        manifest = data_root / "active-version.json"
        sources[manifest] = target / manifest.name
    for source, copy in sources.items():
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, copy)
        if hashlib.sha256(copy.read_bytes()).digest() != hashlib.sha256(source.read_bytes()).digest():
            raise RuntimeError(f"De kopie van {source.name} wijkt af; er is niets hersteld.")
    return target, len(sources)


def _write_recovery(data_root, removed):
    folder = Path(data_root) / "verwijderd"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = folder / f"herstel-{stamp}.json"
    payload = {"reden": "repair_data.py", "tijdstip_utc": stamp,
               "verwijderde_rijen": {name: rows for name, rows in removed.items() if rows}}
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Herstel dubbele speeldagen en verweesde scores of reservenamen."
    )
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--toepassen", action="store_true",
                        help="voer het herstel echt uit (anders alleen tonen)")
    parser.add_argument("--backup",
                        help="extra volledige backup naar deze nieuwe map, buiten de datastore")
    parser.add_argument("--behoud", choices=("laatste", "eerste"),
                        help="welke bewaring blijft als een speeldag met verschillende "
                             "indelingen dubbel bewaard is (geen standaard)")
    parser.add_argument("--namen", action="store_true",
                        help="toon de spelers per tafel (niet delen)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    data_root = Path(args.data_dir).resolve()
    try:
        directory = active_data_dir(data_root)
    except RuntimeError as error:
        print("Herstel kan niet: " + explain_data_problem(error)["text"])
        return 2

    plan = plan_repair(directory, keep=args.behoud)
    lines = describe(plan, show_names=args.namen)
    if not lines:
        print("Geen dubbele speeldagen en geen verweesde scores of reservenamen gevonden.")
        return 0
    print("Gevonden:")
    print("\n".join(lines))
    if not args.toepassen:
        print("\nDit was een proefrun; er is niets gewijzigd. Voer het herstel uit met "
              "--toepassen.")
        return 1
    if plan["choice_needed"]:
        print("")
        print("Niet hersteld: kies eerst met --behoud eerste of --behoud laatste welke bewaring "
              "blijft. Er is niets gewijzigd.")
        return 2

    if args.backup:
        backup = create_full_backup(data_root, Path(args.backup))
        print(f"\nVolledige backup gemaakt: {backup['path']} ({backup['files']} bestanden).")
    copy, files = backup_active_data(data_root, directory)
    print(f"\nKopie van de gegevens gemaakt: {copy} ({files} bestanden).")
    recovery = _write_recovery(data_root, plan["removed"])
    try:
        replace_csv_files(plan["changes"])
    except ValueError as error:
        recovery.unlink(missing_ok=True)
        print("Niet hersteld: na dit herstel blijft er een ander probleem over. "
              + explain_data_problem(error)["text"] + " Er is niets gewijzigd.")
        return 2
    print(f"Hersteld. De verwijderde rijen staan in {recovery}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
