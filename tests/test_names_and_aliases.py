"""Fase 3 of the review: aliases in Beheer and safe, unique names (R-12, R-14)."""
import csv
import json
from pathlib import Path

import pytest

from data_paths import active_data_dir, validate_active_data
from generate_static_snapshot import build_snapshot
from manillen_core import registry_admin
from manillen_core.admin_helpers import script_json
from manillen_core.reference_adapter import ReferenceAdapter
from tests.test_registry_admin import store  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]


def _files(data_root):
    directory = active_data_dir(data_root)
    return {path.name: path.read_bytes() for path in sorted(directory.glob("*.csv"))}


def _alias_rows(data_root):
    with (active_data_dir(data_root) / "player_aliases.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def test_an_alias_added_in_beheer_resolves_to_the_player(store):  # noqa: F811
    alice = ReferenceAdapter(store).player_id("Alice")

    registry_admin.add_player_alias(alice, "  Ali   Ce ", data_root=store)

    validate_active_data(store)
    assert ReferenceAdapter(store).player_id("ali ce") == alice
    assert {"Alias": "Ali Ce", "PlayerID": alice, "Source": "beheer"} in _alias_rows(store)
    assert {"alias": "Ali Ce", "source": "beheer", "removable": True} in (
        registry_admin.list_player_aliases(store)[alice]
    )


@pytest.mark.parametrize("alias", [
    "", "Bob", "bob ", "Böb", "Bob!", "Alice", "Reserve 2", "A | B", "<b>", "=1+1", "@x",
])
def test_an_alias_that_collides_or_is_unsafe_is_refused(store, alias):  # noqa: F811
    alice = ReferenceAdapter(store).player_id("Alice")
    before = _files(store)
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.add_player_alias(alice, alias, data_root=store)
    assert _files(store) == before


def test_an_alias_may_drop_the_accents_of_the_own_name(store):  # noqa: F811
    """Old award lists often spell a name without accents (step 2 of Fase 3)."""
    alice = ReferenceAdapter(store).player_id("Alice")
    registry_admin.rename_player(alice, "Alíce Smet", data_root=store)
    registry_admin.add_player_alias(alice, "Alice Smet", data_root=store)
    assert ReferenceAdapter(store).player_id("alice smet") == alice
    with pytest.raises(registry_admin.RegistryError, match="al een naam of schrijfwijze"):
        registry_admin.add_player_alias(alice, "ALICE SMET", data_root=store)


def test_only_aliases_added_in_beheer_can_be_removed(store):  # noqa: F811
    alice = ReferenceAdapter(store).player_id("Alice")
    # The fixture's migration already made "ALICE" an alias of Alice.
    registry_admin.rename_player(alice, "Alicia", data_root=store)
    registry_admin.add_player_alias(alice, "Lies", data_root=store)
    listed = registry_admin.list_player_aliases(store)[alice]
    assert {item["alias"]: item["removable"] for item in listed} == {"ALICE": False, "Lies": True}

    with pytest.raises(registry_admin.RegistryError):
        registry_admin.remove_player_alias(alice, "Alice", data_root=store)
    registry_admin.remove_player_alias(alice, "lies", data_root=store)

    assert [row["Alias"] for row in _alias_rows(store) if row["PlayerID"] == alice] == ["ALICE"]
    validate_active_data(store)


@pytest.mark.parametrize("name", ["Álice", "ALÍCE", "Bób", "Jean-Pierre?"])
def test_names_that_only_differ_in_accents_or_punctuation_are_refused(store, name):  # noqa: F811
    """R-12: such names share a profile link, so they count as the same name."""
    if name == "Jean-Pierre?":
        registry_admin.add_player("Jean Pierre", data_root=store)
    before = _files(store)
    with pytest.raises(registry_admin.RegistryError, match="bestaat al"):
        registry_admin.add_player(name, data_root=store)
    assert _files(store) == before
    bob = ReferenceAdapter(store).player_id("Bob")
    with pytest.raises(registry_admin.RegistryError, match="al in gebruik"):
        registry_admin.rename_player(bob, "Âlice", data_root=store)


def test_a_player_may_add_or_remove_accents_in_the_own_name(store):  # noqa: F811
    alice = ReferenceAdapter(store).player_id("Alice")
    registry_admin.rename_player(alice, "Alíce", data_root=store)
    assert ReferenceAdapter(store).player_name(alice) == "Alíce"


@pytest.mark.parametrize("name", [
    "Test</script><img src=x>", "a<b", "a>b", "=1+1", "+32 470", "-x", "@home", "???",
])
def test_unsafe_names_are_refused(store, name):  # noqa: F811
    """R-14: no HTML and nothing a spreadsheet reads as a formula."""
    before = _files(store)
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.add_player(name, data_root=store)
    alice = ReferenceAdapter(store).player_id("Alice")
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.rename_player(alice, name, data_root=store)
    with pytest.raises(registry_admin.RegistryError):
        registry_admin.add_location(name, data_root=store)
    assert _files(store) == before


@pytest.mark.parametrize("name", ["Jean-Luc", "Anne-Marie D'Hondt", "Zoë & Co", "Jan 2"])
def test_ordinary_names_with_punctuation_stay_allowed(store, name):  # noqa: F811
    registry_admin.add_player(name, data_root=store)
    assert name in ReferenceAdapter(store).active_players()


def test_the_player_list_in_the_inline_script_cannot_end_the_script():
    """R-14: names already stored stay harmless in the Speeldag script."""
    encoded = script_json(["Test</script><img src=x>", "A & B"])
    assert "<" not in encoded and ">" not in encoded and "&" not in encoded
    assert json.loads(encoded) == ["Test</script><img src=x>", "A & B"]
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "player_data = script_json(" in source
    assert "selected_data = script_json(" in source


def test_an_alias_that_shares_a_profile_link_does_not_stop_the_snapshot(store, caplog):  # noqa: F811
    """R-12: an older alias whose link equals another player's link is skipped."""
    alice = ReferenceAdapter(store).player_id("Alice")
    path = active_data_dir(store) / "player_aliases.csv"
    with path.open("a", encoding="utf-8", newline="") as file:
        csv.writer(file, lineterminator="\r\n").writerow(["Bob!", alice, "legacy"])
    validate_active_data(store)

    _, files = build_snapshot(store)

    assert files["players/bob.json"]["name"] == "Bob"
    assert "Player profile link bob" in caplog.text


def _legacy_awards(data_root, **awards):
    row = {"Season": "2019-2020", "SeasonNumber": "1", "Pool": "8",
           "Gold": "", "Silver": "", "Bronze": "", "RedLantern": ""}
    row.update(awards)
    with (Path(data_root) / "seasons_history.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)


def test_a_renamed_player_keeps_the_legacy_awards_in_one_row(store):  # noqa: F811
    """R-05: old award names reach today's name through the registry."""
    _legacy_awards(store, Gold="Alice", Silver="Bob", Bronze="Alice")
    _, before = build_snapshot(store)
    alice = ReferenceAdapter(store).player_id("Alice")
    registry_admin.rename_player(alice, "Alicia", store)

    _, files = build_snapshot(store)

    hall = {row["Player"]: row for row in files["hall-of-fame.json"]}
    assert "Alice" not in hall
    assert (hall["Alicia"]["Gold"], hall["Alicia"]["Bronze"]) == (1, 1)
    assert len(files["hall-of-fame.json"]) == len(before["hall-of-fame.json"])
    assert files["players/alicia.json"]["awards"] == before["players/alice.json"]["awards"]


def test_a_legacy_award_name_only_links_through_a_name_or_alias(store):  # noqa: F811
    """R-17: no guessing; an unknown name stays a former player until an alias says so."""
    _legacy_awards(store, Gold="Bob Vroeger")

    _, files = build_snapshot(store)
    hall = {row["Player"]: row for row in files["hall-of-fame.json"]}
    assert hall["Bob Vroeger"]["Gold"] == 1 and not hall["Bob Vroeger"]["InPool"]
    assert hall["Bob"]["Gold"] == 0

    registry_admin.add_player_alias(ReferenceAdapter(store).player_id("Bob"), "Bob Vroeger", store)
    _, files = build_snapshot(store)
    hall = {row["Player"]: row for row in files["hall-of-fame.json"]}
    assert "Bob Vroeger" not in hall
    assert hall["Bob"]["Gold"] == 1 and hall["Bob"]["InPool"]


def test_the_award_code_holds_no_player_names():
    """R-17: the old name mappings and the last-word rule are gone."""
    source = (ROOT / "manillen_core" / "season_helpers.py").read_text(encoding="utf-8")
    assert "_canonical_player" not in source
    assert "rsplit(" not in source
