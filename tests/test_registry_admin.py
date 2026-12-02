"""Player and location management on an active ID version (7D)."""

import csv

import pytest

import data_versions
from data_paths import active_data_dir
from generate_static_snapshot import build_snapshot
from manillen_core import registry_admin
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_functions import update_pairs_in_csv
from tests.test_data_versions import _make_staging


@pytest.fixture
def store(tmp_path):
    data_root, staging_dir = _make_staging(tmp_path, active_season=True)
    backup = tmp_path / "backups" / "activation"
    backup.parent.mkdir()
    data_versions.activate_staged_version(data_root, staging_dir, backup)
    return data_root


def _rows(data_root, filename):
    with (active_data_dir(data_root) / filename).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def test_registry_needs_an_active_id_version(tmp_path):
    (tmp_path / "AllPlayers.csv").write_text("Alice\n", encoding="utf-8")
    assert not registry_admin.is_available(tmp_path)
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.add_player("Nieuw", data_root=tmp_path)


def test_add_player_and_pool_status(store):
    player_id = registry_admin.add_player("  Nieuwe   Speler ", pool_member=False, data_root=store)
    adapter = ReferenceAdapter(store)
    assert adapter.player_name(player_id) == "Nieuwe Speler"
    assert "Nieuwe Speler" in adapter.active_players()
    assert "Nieuwe Speler" not in adapter.player_pool()

    registry_admin.set_player_status(player_id, True, True, data_root=store)
    assert "Nieuwe Speler" in ReferenceAdapter(store).player_pool()
    # Inactive players are never in the pool.
    registry_admin.set_player_status(player_id, True, False, data_root=store)
    row = next(r for r in _rows(store, "players.csv") if r["PlayerID"] == player_id)
    assert (row["Active"], row["PoolMember"]) == ("0", "0")


@pytest.mark.parametrize("name", ["", "   ", "alice", "ALICE ", "Reserve 1", "A | B"])
def test_add_player_rejects_empty_duplicate_and_reserved_names(store, name):
    before = (active_data_dir(store) / "players.csv").read_bytes()
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.add_player(name, data_root=store)
    assert (active_data_dir(store) / "players.csv").read_bytes() == before


def test_rename_player_keeps_history_and_old_name_as_alias(store):
    adapter = ReferenceAdapter(store)
    alice_id = adapter.player_id("Alice")
    old_name = registry_admin.rename_player(alice_id, "Alicia", data_root=store)
    assert old_name == "Alice"

    adapter = ReferenceAdapter(store)
    assert adapter.player_name(alice_id) == "Alicia"
    assert adapter.player_id("Alice") == alice_id  # old name still resolves
    _, files = build_snapshot(store)
    assert "Alicia" in files["players.json"]
    assert files["player-routes.json"]["alice"] == "alicia"
    assert files["players/alicia.json"]["name"] == "Alicia"

    # Renaming back makes the old alias the main name again, without a loop.
    registry_admin.rename_player(alice_id, "Alice", data_root=store)
    aliases = [r["Alias"] for r in _rows(store, "player_aliases.csv") if r["PlayerID"] == alice_id]
    assert "Alice" not in aliases and "Alicia" in aliases


def test_rename_player_refuses_a_name_of_another_player(store):
    adapter = ReferenceAdapter(store)
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.rename_player(adapter.player_id("Alice"), "bob", data_root=store)


def test_locations_add_rename_deactivate_and_ensure(store):
    location_id = registry_admin.add_location("Nieuwe zaal", data_root=store)
    assert registry_admin.ensure_location("nieuwe ZAAL", data_root=store) == location_id
    registry_admin.rename_location(location_id, "Grote zaal", data_root=store)
    assert registry_admin.ensure_location("Nieuwe zaal", data_root=store) == location_id
    registry_admin.set_location_active(location_id, False, data_root=store)
    row = next(r for r in registry_admin.list_locations(store) if r["id"] == location_id)
    assert row == {"id": location_id, "name": "Grote zaal", "active": False}

    other = registry_admin.ensure_location("Kantine", data_root=store)
    assert other.startswith("loc_") and other != location_id
    assert registry_admin.ensure_location("  ", data_root=store) == ""


def test_unknown_location_changes_nothing_before_a_playday_is_saved(store):
    directory = active_data_dir(store)
    before = {
        name: (directory / name).read_bytes()
        for name in ("pairings.csv", "pairings_history.csv")
    }
    with pytest.raises(ValueError, match="Unknown location"):
        update_pairs_in_csv(
            [("Alice", "Bob", "Reserve 1", "Reserve 2")],
            str(directory / "pairings.csv"),
            history_filename=str(directory / "pairings_history.csv"),
            play_date="2026-12-12",
            season="2025-2026",
            location="Onbekende zaal",
        )
    assert {name: (directory / name).read_bytes() for name in before} == before

    registry_admin.ensure_location("Onbekende zaal", data_root=store)
    update_pairs_in_csv(
        [("Alice", "Bob", "Reserve 1", "Reserve 2")],
        str(directory / "pairings.csv"),
        history_filename=str(directory / "pairings_history.csv"),
        play_date="2026-12-12",
        season="2025-2026",
        location="Onbekende zaal",
    )
    saved = [r for r in _rows(store, "pairings_history.csv") if r["Date"] == "2026-12-12"]
    assert len(saved) == 1 and saved[0]["Location"].startswith("loc_")
