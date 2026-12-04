"""Player and location management on the active ID version (beheer-app, 7D).

Every change goes through ``safe_write.replace_csv_files``: the new version is
validated first and only then written. A new name or alias may not share its
``name_key`` (accents, case, spaces and punctuation ignored, like the profile
link on the public site) with another player's name or alias (review R-12),
and may not contain HTML or start like a spreadsheet formula (R-14).
"""

import csv
from pathlib import Path

from data_paths import DATA_DIR, active_data_dir
from versioned_data import VERSIONED_SCHEMAS
from manillen_core.safe_write import replace_csv_files
from manillen_core.reference_helpers import (
    generate_reference_id,
    is_reserve_reference,
    name_key,
    normalize_reference_name,
)


class RegistryError(ValueError):
    """A management action that cannot be carried out (shown to the user)."""


_KINDS = {
    "player": ("players.csv", "player_aliases.csv", "PlayerID"),
    "location": ("locations.csv", "location_aliases.csv", "LocationID"),
}


def _version_dir(data_root):
    data_root = Path(data_root).resolve()
    directory = active_data_dir(data_root)
    if directory == data_root:
        raise RegistryError(
            "Spelers- en locatiebeheer werkt pas met een actieve ID-versie."
        )
    return directory


def is_available(data_root=DATA_DIR):
    """True when an ID version is active, so the registry can be edited."""
    try:
        _version_dir(data_root)
    except RegistryError:
        return False
    return True


def _read(directory, filename):
    with (directory / filename).open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _write_validated(directory, changes):
    """Validate the new version first, then replace the files all-or-nothing."""
    replace_csv_files({
        Path(directory) / filename: (VERSIONED_SCHEMAS[filename], rows)
        for filename, rows in changes.items()
    })


# A spreadsheet reads a cell that starts with one of these as a formula.
FORMULA_STARTS = ("=", "+", "-", "@")
ALIAS_SOURCE = "beheer"


def _clean_name(name, label):
    name = " ".join(str(name or "").split())
    if not name:
        raise RegistryError(f"Geef een {label} op.")
    if len(name) > 60:
        raise RegistryError(f"Een {label} mag hoogstens 60 tekens hebben.")
    if "|" in name or is_reserve_reference(name):
        raise RegistryError(f"'{name}' kan niet als {label} gebruikt worden.")
    if "<" in name or ">" in name:
        raise RegistryError(f"Een {label} mag geen < of > bevatten.")
    if name.startswith(FORMULA_STARTS):
        raise RegistryError(
            f"Een {label} mag niet beginnen met =, +, - of @ (Excel leest dat als formule)."
        )
    if not name_key(name):
        raise RegistryError(f"Een {label} moet minstens één letter of cijfer bevatten.")
    return name


def _owner_of(name, rows, aliases, id_column):
    """The ID whose name or alias shares the name key (R-12), if any."""
    key = name_key(name)
    for row in rows:
        if name_key(row["Name"]) == key:
            return row[id_column]
    for row in aliases:
        if name_key(row["Alias"]) == key:
            return row[id_column]
    return None


def _load(kind, data_root):
    directory = _version_dir(data_root)
    filename, alias_file, id_column = _KINDS[kind]
    return directory, filename, alias_file, id_column, _read(directory, filename), _read(directory, alias_file)


def list_players(data_root=DATA_DIR):
    """Players sorted by name, with pool and active flags as booleans."""
    rows = _read(_version_dir(data_root), "players.csv")
    return sorted(
        (
            {
                "id": row["PlayerID"],
                "name": row["Name"],
                "pool": row["PoolMember"] == "1",
                "active": row["Active"] == "1",
            }
            for row in rows
        ),
        key=lambda row: row["name"].casefold(),
    )


def list_locations(data_root=DATA_DIR):
    rows = _read(_version_dir(data_root), "locations.csv")
    return sorted(
        ({"id": row["LocationID"], "name": row["Name"], "active": row["Active"] == "1"} for row in rows),
        key=lambda row: row["name"].casefold(),
    )


def list_player_aliases(data_root=DATA_DIR):
    """``{PlayerID: [{"alias", "source", "removable"}]}``, sorted by alias.

    Only aliases added in Beheer can be removed there; aliases from a rename
    or the migration keep old names and links working.
    """
    aliases = {}
    for row in _read(_version_dir(data_root), "player_aliases.csv"):
        aliases.setdefault(row["PlayerID"], []).append({
            "alias": row["Alias"],
            "source": row["Source"],
            "removable": row["Source"] == ALIAS_SOURCE,
        })
    for items in aliases.values():
        items.sort(key=lambda item: item["alias"].casefold())
    return aliases


def add_player_alias(player_id, alias, data_root=DATA_DIR):
    """Register another spelling of a player's name, for example an old name.

    Refused when the alias shares its name key with another player, or when
    this player already has exactly this name or alias. A spelling that only
    adds or drops accents of the player's own names is allowed, because a
    lookup is exact and an old list may spell the name without accents.
    """
    alias = _clean_name(alias, "schrijfwijze")
    directory, filename, alias_file, id_column, rows, aliases = _load("player", data_root)
    player = next((row for row in rows if row[id_column] == player_id), None)
    if player is None:
        raise RegistryError("Onbekende speler; herlaad de pagina.")
    owner = _owner_of(alias, rows, aliases, id_column)
    if owner is not None and owner != player_id:
        other = next((row["Name"] for row in rows if row[id_column] == owner), owner)
        raise RegistryError(f"'{alias}' is al in gebruik bij {other}.")
    normalized = normalize_reference_name(alias)
    own = [player["Name"]] + [row["Alias"] for row in aliases if row[id_column] == player_id]
    if any(normalize_reference_name(name) == normalized for name in own):
        raise RegistryError(f"'{alias}' is al een naam of schrijfwijze van {player['Name']}.")
    aliases.append({"Alias": alias, id_column: player_id, "Source": ALIAS_SOURCE})
    _write_validated(directory, {alias_file: aliases})
    return alias


def remove_player_alias(player_id, alias, data_root=DATA_DIR):
    """Remove an alias that was added in Beheer."""
    directory, _, alias_file, id_column, _, aliases = _load("player", data_root)
    normalized = normalize_reference_name(alias)
    match = next(
        (row for row in aliases
         if row[id_column] == player_id and normalize_reference_name(row["Alias"]) == normalized),
        None,
    )
    if match is None:
        raise RegistryError("Onbekende schrijfwijze; herlaad de pagina.")
    if match["Source"] != ALIAS_SOURCE:
        raise RegistryError(
            f"'{match['Alias']}' komt van een hernoeming of de migratie en blijft staan, "
            "zodat oude namen en links blijven werken."
        )
    _write_validated(directory, {alias_file: [row for row in aliases if row is not match]})


def _add(kind, name, data_root, extra):
    label = "naam" if kind == "player" else "locatienaam"
    name = _clean_name(name, label)
    directory, filename, alias_file, id_column, rows, aliases = _load(kind, data_root)
    if _owner_of(name, rows, aliases, id_column) is not None:
        raise RegistryError(f"'{name}' bestaat al.")
    new_id = generate_reference_id(kind, {row[id_column] for row in rows})
    rows.append({id_column: new_id, "Name": name, **extra})
    _write_validated(directory, {filename: rows})
    return new_id


def add_player(name, pool_member=True, data_root=DATA_DIR):
    """Register a new active player; returns the new PlayerID."""
    return _add(
        "player", name, data_root,
        {"PoolMember": "1" if pool_member else "0", "Active": "1"},
    )


def add_location(name, data_root=DATA_DIR):
    return _add("location", name, data_root, {"Active": "1"})


def ensure_location(name, data_root=DATA_DIR):
    """Return the LocationID for a name or alias, registering a new location."""
    name = " ".join(str(name or "").split())
    if not name:
        return ""
    directory, _, _, id_column, rows, aliases = _load("location", data_root)
    existing = _owner_of(name, rows, aliases, id_column)
    if existing is not None:
        return existing
    return add_location(name, data_root)


def _rename(kind, reference_id, new_name, data_root):
    label = "naam" if kind == "player" else "locatienaam"
    new_name = _clean_name(new_name, label)
    directory, filename, alias_file, id_column, rows, aliases = _load(kind, data_root)
    row = next((row for row in rows if row[id_column] == reference_id), None)
    if row is None:
        raise RegistryError("Onbekende verwijzing; herlaad de pagina.")
    old_name = row["Name"]
    if new_name == old_name:
        raise RegistryError("De nieuwe naam is gelijk aan de huidige.")
    owner = _owner_of(new_name, [r for r in rows if r is not row], aliases, id_column)
    if owner is not None and owner != reference_id:
        raise RegistryError(f"'{new_name}' is al in gebruik.")
    row["Name"] = new_name
    normalized_new = normalize_reference_name(new_name)
    normalized_old = normalize_reference_name(old_name)
    # The new name is the main name now, so it is no longer an alias; the old
    # name becomes an alias so old links and typed names keep working.
    aliases = [a for a in aliases if normalize_reference_name(a["Alias"]) != normalized_new]
    if normalized_old != normalized_new and not any(
        normalize_reference_name(a["Alias"]) == normalized_old for a in aliases
    ):
        aliases.append({"Alias": old_name, id_column: reference_id, "Source": "rename"})
    _write_validated(directory, {filename: rows, alias_file: aliases})
    return old_name


def rename_player(player_id, new_name, data_root=DATA_DIR):
    """Rename a player; history keeps the ID and the old name becomes an alias."""
    return _rename("player", player_id, new_name, data_root)


def rename_location(location_id, new_name, data_root=DATA_DIR):
    return _rename("location", location_id, new_name, data_root)


def set_player_status(player_id, pool_member, active, data_root=DATA_DIR):
    """Set pool membership and activity; an inactive player is never in the pool."""
    directory, filename, _, id_column, rows, _ = _load("player", data_root)
    row = next((row for row in rows if row[id_column] == player_id), None)
    if row is None:
        raise RegistryError("Onbekende speler; herlaad de pagina.")
    row["Active"] = "1" if active else "0"
    row["PoolMember"] = "1" if (pool_member and active) else "0"
    _write_validated(directory, {filename: rows})


def set_location_active(location_id, active, data_root=DATA_DIR):
    directory, filename, _, id_column, rows, _ = _load("location", data_root)
    row = next((row for row in rows if row[id_column] == location_id), None)
    if row is None:
        raise RegistryError("Onbekende locatie; herlaad de pagina.")
    row["Active"] = "1" if active else "0"
    _write_validated(directory, {filename: rows})
