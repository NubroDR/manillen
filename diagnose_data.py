"""Read-only diagnosis of a Manillen datastore.

Reports traces of the problems found in the review (plans/REVIEW_BEVINDINGEN.md)
without changing any file. Every file is opened for reading only; nothing is
written, renamed, or created.

The full report contains player names. View it locally, for example inside the
NAS container, and never commit or share it. ``--alleen-aantallen`` prints
counts only and is safe to share.

Usage:
    python diagnose_data.py [--data-dir DIR] [--alleen-aantallen]
"""

import argparse
import csv
import sys
import unicodedata
from pathlib import Path

from data_paths import ACTIVE_VERSION_MANIFEST, DATA_DIR, active_data_dir, validate_active_data
from manillen_core.reference_helpers import normalize_reference_name, reserve_reference_token
from manillen_core.season_helpers import _canonical_player


RECENT_PLAYDAYS = 10
AWARD_FIELDS = ("Gold", "Silver", "Bronze", "RedLantern")
UNSAFE_FIRST_CHARACTERS = ("=", "+", "-", "@")
WINNING_SCORE = 101


def _read_rows(path):
    """Return the rows of a CSV file, or None when it does not exist."""
    path = Path(path)
    if not path.is_file():
        return None
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _read_first_column(path):
    path = Path(path)
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return [row[0].strip() for row in csv.reader(file) if row and row[0].strip()]


def fold_accents(value):
    """Normalize spaces, case, and accents, so "René" and "Rene" compare equal."""
    decomposed = unicodedata.normalize("NFKD", normalize_reference_name(value))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _split_players(value):
    return [token.strip() for token in (value or "").split("|") if token.strip()]


def _score(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _load_version(data_root):
    """Return (section, data_dir); data_dir is None when it cannot be resolved."""
    manifest = data_root / ACTIVE_VERSION_MANIFEST
    section = {"manifest": manifest.is_file(), "valid": True, "error": None}
    try:
        data_dir = active_data_dir(data_root)
    except RuntimeError as error:
        section.update(valid=False, error=str(error))
        return section, None
    section["versioned"] = data_dir != data_root
    section["version"] = data_dir.name if section["versioned"] else "legacy"
    try:
        validate_active_data(data_root)
    except RuntimeError as error:
        section.update(valid=False, error=str(error))
    return section, data_dir


def _load_people(data_root, data_dir, versioned):
    """Return (names by ID, display names, aliases, ID by normalized name, pool IDs).

    Legacy stores have no IDs: every name in AllPlayers.csv is its own ID.
    """
    if not versioned:
        names = _read_first_column(data_root / "AllPlayers.csv")
        lookup = {normalize_reference_name(name): name for name in names}
        return {}, names, [], lookup, set(names)
    players = _read_rows(data_dir / "players.csv") or []
    aliases = _read_rows(data_dir / "player_aliases.csv") or []
    names_by_id = {row.get("PlayerID", ""): (row.get("Name") or "").strip() for row in players}
    pool = {
        row.get("PlayerID", "") for row in players
        if row.get("PoolMember") == "1" and row.get("Active") == "1"
    }
    lookup = {normalize_reference_name(name): player_id for player_id, name in names_by_id.items()}
    for row in aliases:
        lookup[normalize_reference_name(row.get("Alias"))] = row.get("PlayerID", "")
    alias_names = [(row.get("Alias") or "").strip() for row in aliases]
    return names_by_id, list(names_by_id.values()), alias_names, lookup, pool


def _reserve_section(history, assignments, names_by_id, versioned):
    """Reserve names per playday for the most recent playdays, with anomalies."""
    tables_by_date = {}
    for row in history:
        date = (row.get("Date") or "").strip()
        tables_by_date.setdefault(date, []).append(row)

    assigned_by_date = {}
    for row in assignments:
        date = (row.get("Date") or "").strip()
        slot = reserve_reference_token(row.get("Slot")) or (row.get("Slot") or "").strip()
        reference = (row.get("PlayerID") if versioned else row.get("Name")) or ""
        reference = reference.strip()
        name = names_by_id.get(reference, f"{reference} (onbekende ID)") if versioned else reference
        assigned_by_date.setdefault(date, []).append((slot, name))

    def describe(date):
        rows = tables_by_date.get(date, [])
        reserve_slots, regular = set(), set()
        for row in rows:
            for token in _split_players(row.get("Players")):
                reserve = reserve_reference_token(token)
                if reserve:
                    reserve_slots.add(reserve)
                else:
                    regular.add(names_by_id.get(token, token) if versioned else token)
        assigned = sorted(assigned_by_date.get(date, []))
        problems = []
        if not rows:
            problems.append("reservenamen voor een datum zonder speeldag")
        names = [name for _, name in assigned]
        for slot, name in assigned:
            if rows and slot not in reserve_slots:
                problems.append(f"{slot} bestaat niet op deze speeldag")
            if fold_accents(name) in {fold_accents(player) for player in regular}:
                problems.append(f"{name} speelt deze dag ook als gewone speler")
        for name in sorted({name for name in names if names.count(name) > 1}):
            problems.append(f"{name} staat op meer dan één reserveplaats")
        return {
            "date": date,
            "tables": len(rows),
            "reserve_slots": sorted(reserve_slots),
            "assigned": assigned,
            "open_slots": sorted(reserve_slots - {slot for slot, _ in assigned}),
            "problems": problems,
        }

    recent = sorted(tables_by_date, reverse=True)[:RECENT_PLAYDAYS]
    orphan_dates = sorted(set(assigned_by_date) - set(tables_by_date))
    return [describe(date) for date in recent + orphan_dates]


def diagnose(data_root=DATA_DIR):
    """Collect all diagnostic findings for a datastore without writing anything."""
    data_root = Path(data_root).resolve()
    result = {"data_root": str(data_root)}
    version, data_dir = _load_version(data_root)
    result["version"] = version
    if data_dir is None:
        return result
    versioned = version["versioned"]

    history = _read_rows(data_dir / "pairings_history.csv") or []
    scores = _read_rows(data_dir / "scores_history.csv") or []
    assignments = _read_rows(data_dir / "reserve_assignments.csv") or []
    seasons = _read_rows(data_dir / "seasons.csv") or []
    names_by_id, names, aliases, lookup, pool = _load_people(data_root, data_dir, versioned)

    # R-01 and R-02: duplicate tables on a date, scores for deleted playdays.
    seen, duplicates = set(), set()
    for row in history:
        key = ((row.get("Date") or "").strip(), (row.get("Table") or "").strip())
        (duplicates if key in seen else seen).add(key)
    playdays = {date for date, _ in seen}
    result["duplicate_tables"] = sorted(duplicates)
    result["scores_without_playday"] = sorted(
        {(row.get("Date") or "").strip() for row in scores} - playdays
    )

    # R-03: reserve names on the latest playdays.
    result["reserves"] = _reserve_section(history, assignments, names_by_id, versioned)

    # R-12: names that differ only by accents.
    groups = {}
    for name in names + aliases:
        if name:
            groups.setdefault(fold_accents(name), set()).add(name)
    result["accent_groups"] = sorted(
        sorted(group) for group in groups.values()
        if len({normalize_reference_name(name) for name in group}) > 1
    )

    # R-14: names that break the page or could become spreadsheet formulas.
    result["unsafe_names"] = sorted(
        name for name in set(names + aliases)
        if "<" in name or ">" in name or name.startswith(UNSAFE_FIRST_CHARACTERS)
    )

    # R-05 and R-17: legacy award names that no player name or alias matches.
    # Names matching a player outside the pool are listed too: the awards of the
    # Hall of Fame only count for pool players, so an alias may be missing there.
    unresolved, outside_pool = {}, {}
    for row in _read_rows(data_root / "seasons_history.csv") or []:
        label = (row.get("Season") or "").strip()
        for field in AWARD_FIELDS:
            for name in _split_players(row.get(field)):
                player = lookup.get(normalize_reference_name(name))
                if player is None:
                    unresolved.setdefault(name, set()).add(label)
                elif player not in pool:
                    outside_pool.setdefault(name, set()).add(label)
    result["unresolved_legacy_names"] = sorted(
        (name, sorted(labels)) for name, labels in unresolved.items()
    )
    result["legacy_names_outside_pool"] = sorted(
        (name, sorted(labels)) for name, labels in outside_pool.items()
    )

    # Gate for Fase 3 step 3: legacy award names that the registry (name or
    # alias -> PlayerID -> current name) links to someone else than today's
    # name rule in season_helpers._canonical_player does. Zero means step 3
    # changes no award. This check goes away together with that rule.
    pool_names = [names_by_id[player] for player in pool] if versioned else list(pool)
    changing = {}
    for row in _read_rows(data_root / "seasons_history.csv") or []:
        label = (row.get("Season") or "").strip()
        for field in AWARD_FIELDS:
            for name in _split_players(row.get(field)):
                today = _canonical_player(name, pool_names)
                player = lookup.get(normalize_reference_name(name))
                registry = names_by_id.get(player, player) if versioned else player
                registry = registry or name
                if today != registry:
                    changing.setdefault((name, today, registry), set()).add(label)
    result["award_names_changing"] = sorted(
        (name, today, registry, sorted(labels))
        for (name, today, registry), labels in changing.items()
    )
    result["registered_names"] = sorted(set(names))

    # R-06: closed seasons from the tool without fixed awards: their awards
    # still follow the current pool. Closing a season in an ID version now
    # fixes them in season_awards.csv.
    fixed = {
        (row.get("Season") or "").strip()
        for row in _read_rows(data_dir / "season_awards.csv") or []
    }
    result["closed_seasons"] = sorted(
        (row.get("Season") or "").strip() for row in seasons
        if (row.get("Status") or "").strip().casefold() == "afgesloten"
        and (row.get("Season") or "").strip() not in fixed
    )

    # R-23: games where neither team reached 101.
    low = []
    for row in scores:
        first, second = _score(row.get("Team1Score")), _score(row.get("Team2Score"))
        if first is None or second is None or max(first, second) < WINNING_SCORE:
            low.append((
                (row.get("Date") or "").strip(),
                (row.get("Table") or "").strip(),
                (row.get("Game") or "").strip(),
                f"{row.get('Team1Score', '')}-{row.get('Team2Score', '')}",
            ))
    result["games_without_101"] = sorted(low)
    return result


def count_problems(result):
    """Return the number of findings that point to damage or risk."""
    if "duplicate_tables" not in result:
        return 1
    return (
        (0 if result["version"]["valid"] else 1)
        + len(result["duplicate_tables"])
        + len(result["scores_without_playday"])
        + sum(len(day["problems"]) for day in result["reserves"])
        + len(result["accent_groups"])
        + len(result["unsafe_names"])
        + len(result["unresolved_legacy_names"])
        + len(result["games_without_101"])
    )


def format_report(result, counts_only=False):
    """Render the diagnosis as Dutch text; counts_only leaves out all names."""
    lines = ["Diagnose Manillen-gegevens (alleen gelezen, niets gewijzigd)"]
    if not counts_only:
        lines.append("LET OP: dit rapport bevat namen. Niet delen en niet in de repository zetten.")
    version = result["version"]
    lines.append("")
    lines.append("1. Actieve versie")
    if "duplicate_tables" not in result:
        lines.append(f"   FOUT: de gegevensmap kan niet bepaald worden: {version['error']}")
        lines.append("   De andere controles zijn overgeslagen.")
        return "\n".join(lines)
    lines.append(f"   Versie: {version['version']}")
    if version["valid"]:
        lines.append("   Geldig.")
    else:
        lines.append(f"   ONGELDIG: {version['error']}")

    def section(title, items, render):
        lines.append("")
        lines.append(f"{title}: {len(items)}")
        if not counts_only:
            lines.extend(f"   - {render(item)}" for item in items)

    section("2. Datums met dubbele tafelnummers (R-02)", result["duplicate_tables"],
            lambda item: f"{item[0]} tafel {item[1]}")
    section("3. Scores voor een datum zonder speeldag (R-01)", result["scores_without_playday"],
            lambda item: item)

    reserves = result["reserves"]
    problems = [problem for day in reserves for problem in day["problems"]]
    lines.append("")
    lines.append(f"4. Reservenamen, laatste {RECENT_PLAYDAYS} speeldagen (R-03): "
                 f"{len(problems)} opvallend")
    for day in reserves:
        if counts_only:
            lines.append(
                f"   {day['date']}: {len(day['reserve_slots'])} reserveplaats(en), "
                f"{len(day['assigned'])} ingevuld, {len(day['problems'])} opvallend"
            )
            continue
        assigned = ", ".join(f"{slot}={name}" for slot, name in day["assigned"]) or "geen"
        lines.append(f"   {day['date']} ({day['tables']} tafels): {assigned}")
        if day["open_slots"]:
            lines.append(f"      nog leeg: {', '.join(day['open_slots'])}")
        lines.extend(f"      ! {problem}" for problem in day["problems"])

    section("5. Namen die alleen in accenten verschillen (R-12)", result["accent_groups"],
            lambda group: " / ".join(group))
    section("6. Namen met < of >, of die beginnen met = + - @ (R-14)", result["unsafe_names"],
            lambda name: repr(name))
    section("7. Legacyprijsnamen zonder speler of alias (R-05, R-17)",
            result["unresolved_legacy_names"],
            lambda item: f"{item[0]} (seizoenen: {', '.join(item[1])})")
    section("   Ter info: legacyprijsnamen van een speler buiten de pool",
            result["legacy_names_outside_pool"],
            lambda item: f"{item[0]} (seizoenen: {', '.join(item[1])})")
    section("8. Afgesloten seizoenen uit de tool zonder vastgelegde prijzen (R-06)",
            result["closed_seasons"],
            lambda item: item)
    section("9. Spellen zonder 101 punten (R-23)", result["games_without_101"],
            lambda item: f"{item[0]} tafel {item[1]} spel {item[2]}: {item[3]}")

    registered = set(result["registered_names"])

    def changing(item):
        name, today, registry, labels = item
        now = f"nu bij {today}" if today in registered else f"nu als oud-speler {today}"
        later = (f"straks bij {registry}" if registry in registered
                 else "straks een oud-speler zonder registratie")
        return f"{name}: {now}, {later} (seizoenen: {', '.join(labels)})"

    section("10. Oude prijsnamen die na Fase 3 anders gekoppeld worden",
            result["award_names_changing"], changing)
    if result["award_names_changing"]:
        lines.append("   Voeg in Beheer > Spelers een schrijfwijze toe waar de koppeling niet klopt.")
    lines.append("")
    lines.append(f"Totaal opvallende punten: {count_problems(result)}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Lees de Manillen-gegevens en meld sporen van bekende fouten. Wijzigt niets."
    )
    parser.add_argument("--data-dir", default=str(DATA_DIR),
                        help="datastore-root (standaard MANILLEN_DATA_DIR of ./data)")
    parser.add_argument("--alleen-aantallen", action="store_true",
                        help="toon alleen aantallen, zonder namen (veilig om te delen)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    result = diagnose(args.data_dir)
    print(format_report(result, counts_only=args.alleen_aantallen))
    return 1 if count_problems(result) else 0


if __name__ == "__main__":
    sys.exit(main())
