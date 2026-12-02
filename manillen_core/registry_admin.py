"""Player and location management on the active ID version (beheer-app, 7D).

Every change rewrites one CSV of the active version atomically, then checks the
whole version with ``validate_version_directory``; on a failed check the old
file is put back. Names are compared like the reference adapter compares them,
so a new name may not equal another player's name or alias.
"""

import csv
import os
import tempfile
from pathlib import Path

from data_paths import DATA_DIR, active_data_dir
from versioned_data import VERSIONED_SCHEMAS, validate_version_directory
from manillen_core.reference_helpers import (
    generate_reference_id,
    is_reserve_reference,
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
    """Replace files atomically; restore them all if the version stops validating."""
    previous = {name: (directory / name).read_bytes() for name in changes}
    try:
        for filename, rows in changes.items():
            fieldnames = VERSIONED_SCHEMAS[filename]
            handle, temp_name = tempfile.mkstemp(
                prefix=f".{filename}.", suffix=".tmp", dir=directory
            )
            try:
                with os.fdopen(handle, "w", encoding="utf-8", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows({key: row[key] for key in fieldnames} for row in rows)
                os.replace(temp_name, directory / filename)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
        validate_version_directory(directory)
    except Exception:
        for filename, content in previous.items():
            (directory / filename).write_bytes(content)
        raise


def _clean_name(name, label):
    name = " ".join(str(name or "").split())
    if not name:
        raise RegistryError(f"Geef een {label} op.")
    if len(name) > 60:
        raise RegistryError(f"Een {label} mag hoogstens 60 tekens hebben.")
    if "|" in name or is_reserve_reference(name):
        raise RegistryError(f"'{name}' kan niet als {label} gebruikt worden.")
    return name


def _owner_of(name, rows, aliases, id_column):
    """The ID that already uses this name or alias, if any."""
    normalized = normalize_reference_name(name)
    for row in rows:
        if normalize_reference_name(row["Name"]) == normalized:
            return row[id_column]
    for row in aliases:
        if normalize_reference_name(row["Alias"]) == normalized:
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
