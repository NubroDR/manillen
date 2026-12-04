import csv
import json
from pathlib import Path

import pytest

from data_paths import validate_active_data
from manillen_core.data_problems import MANUAL, REPAIRABLE, dutch_error, explain_data_problem
from manillen_core.safe_write import DataWriteError
from repair_data import main
from tests.test_reference_adapter import _activate_version


DAY = "2026-10-10"


@pytest.fixture
def store(tmp_path):
    root = tmp_path / "store"
    root.mkdir()
    version = _activate_version(root)
    return root, version


def _append(path, rows):
    with Path(path).open("a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerows(rows)


def _rows(path):
    with Path(path).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(Path(root).rglob("*")) if path.is_file()
    }


def _damage_with_a_second_save(version):
    """R-02: the same playday saved again, with another layout, raising the counts."""
    _append(version / "pairings_history.csv", [
        [DAY, "1", "plr_abcde | plr_mnpqr | plr_fghjk | RESERVE:1", "2026-2027", "loc_abcde"],
    ])
    # Counts after both saves: the first table (An, Bruno, José, Fred) and the
    # second (An, José, Bruno and a reserve) each raised their pairs once.
    _append(version / "pairings.csv", [
        ["plr_abcde", "plr_fghjk", "2"],
        ["plr_abcde", "plr_mnpqr", "2"],
        ["plr_abcde", "plr_stuvw", "1"],
        ["plr_fghjk", "plr_mnpqr", "2"],
        ["plr_fghjk", "plr_stuvw", "1"],
        ["plr_mnpqr", "plr_stuvw", "1"],
    ])


def _damage_with_orphans(version):
    """R-01: scores and a reserve name stayed behind after deleting a playday."""
    _append(version / "scores_history.csv", [
        ["2026-09-01", "1", "1", "plr_abcde | plr_fghjk", "plr_mnpqr | plr_stuvw", "101", "40"],
    ])
    _append(version / "reserve_assignments.csv", [["2026-09-01", "RESERVE:1", "plr_stuvw"]])


def test_dry_run_reports_the_damage_and_changes_nothing(store, capsys):
    root, version = store
    _damage_with_a_second_save(version)
    _damage_with_orphans(version)
    before = _snapshot(root)

    assert main(["--data-dir", str(root)]) == 1

    output = capsys.readouterr().out
    assert f"{DAY}: de speeldag is 2 keer bewaard, met verschillende indelingen" in output
    assert "bewaring 1 (keuze): tafel(s) 1; 0 score(s)" in output
    assert "1 score(s) zonder tafel" in output
    assert "1 reservenaam/-namen zonder reserveplaats" in output
    assert "proefrun" in output
    assert "plr_" not in output
    assert _snapshot(root) == before


def test_applying_first_copies_the_damaged_data_into_the_datastore(store, capsys):
    root, version = store
    _damage_with_orphans(version)
    before = _snapshot(root)

    assert main(["--data-dir", str(root), "--toepassen"]) == 0

    assert "Kopie van de gegevens gemaakt" in capsys.readouterr().out
    validate_active_data(root)
    copy = next((root / "herstel-backups").iterdir())
    assert {
        path.relative_to(copy).as_posix(): path.read_bytes()
        for path in sorted(copy.rglob("*")) if path.is_file()
    } == {name: content for name, content in before.items()
          if name.startswith("versions/") or name == "active-version.json"}


def test_repair_makes_a_broken_copy_valid_after_a_backup(store, tmp_path):
    root, version = store
    _damage_with_a_second_save(version)
    _damage_with_orphans(version)
    with pytest.raises(RuntimeError):
        validate_active_data(root)
    damaged = _snapshot(root)
    backup = tmp_path / "backup"

    # --backup adds a full backup outside the datastore.
    assert main(["--data-dir", str(root), "--toepassen", "--behoud", "laatste",
                 "--backup", str(backup)]) == 0

    validate_active_data(root)
    assert {
        path.relative_to(backup).as_posix(): path.read_bytes()
        for path in sorted(backup.rglob("*")) if path.is_file()
    } == damaged
    day = [row for row in _rows(version / "pairings_history.csv") if row["Date"] == DAY]
    assert [row["Players"] for row in day] == ["plr_abcde | plr_mnpqr | plr_fghjk | RESERVE:1"]
    # The first save of that day is gone, and so are its partner counts.
    counts = {
        tuple(sorted((row["Player1"], row["Player2"]))): row["Count"]
        for row in _rows(version / "pairings.csv")
        if row["Count"] != "0"
    }
    assert counts == {
        ("plr_abcde", "plr_fghjk"): "1",
        ("plr_abcde", "plr_mnpqr"): "1",
        ("plr_fghjk", "plr_mnpqr"): "1",
    }
    assert _rows(version / "scores_history.csv") == []
    assert _rows(version / "reserve_assignments.csv") == []
    recovery = json.loads(next((root / "verwijderd").glob("herstel-*.json")).read_text("utf-8"))
    assert set(recovery["verwijderde_rijen"]) == {
        "pairings_history.csv", "scores_history.csv", "reserve_assignments.csv",
    }


def test_keeping_the_first_save_is_possible(store, tmp_path):
    root, version = store
    _damage_with_a_second_save(version)

    assert main(["--data-dir", str(root), "--toepassen", "--behoud", "eerste",
                 "--backup", str(tmp_path / "backup")]) == 0

    day = [row for row in _rows(version / "pairings_history.csv") if row["Date"] == DAY]
    assert [row["Players"] for row in day] == ["plr_abcde | plr_fghjk | plr_mnpqr | plr_stuvw"]


def test_different_layouts_are_not_repaired_without_a_choice(store, capsys):
    root, version = store
    _damage_with_a_second_save(version)
    before = _snapshot(root)

    assert main(["--data-dir", str(root), "--toepassen"]) == 2

    assert "kies eerst met --behoud" in capsys.readouterr().out
    assert _snapshot(root) == before


def test_an_identical_second_save_is_removed_without_a_choice(store):
    """R-02 as in the review: the same layout saved twice raised the counts twice."""
    root, version = store
    _append(version / "pairings_history.csv", [
        [DAY, "1", "plr_abcde | plr_fghjk | plr_mnpqr | plr_stuvw", "2026-2027", "loc_abcde"],
    ])
    _append(version / "pairings.csv", [
        ["plr_abcde", "plr_fghjk", "2"], ["plr_abcde", "plr_mnpqr", "2"],
        ["plr_abcde", "plr_stuvw", "2"], ["plr_fghjk", "plr_mnpqr", "2"],
        ["plr_fghjk", "plr_stuvw", "2"], ["plr_mnpqr", "plr_stuvw", "2"],
    ])

    assert main(["--data-dir", str(root), "--toepassen"]) == 0

    validate_active_data(root)
    assert len([row for row in _rows(version / "pairings_history.csv") if row["Date"] == DAY]) == 1
    assert {row["Count"] for row in _rows(version / "pairings.csv")} == {"1"}


def test_a_repeated_row_keeps_the_complete_playday_and_its_scores(store, tmp_path):
    """One table written twice must not cost the other tables or their scores."""
    root, version = store
    _append(version / "players.csv", [
        ["plr_ggggg", "Gert", "1", "1"], ["plr_hhhhh", "Hilde", "1", "1"],
    ])
    second_table = ["2026-10-10", "2", "plr_xyz23 | plr_ggggg | plr_hhhhh | RESERVE:1", "2026-2027", ""]
    history = version / "pairings_history.csv"
    _append(history, [second_table, second_table])
    _append(version / "scores_history.csv", [
        ["2026-10-10", "1", "1", "plr_abcde | plr_fghjk", "plr_mnpqr | plr_stuvw", "101", "40"],
    ])

    assert main(["--data-dir", str(root), "--toepassen"]) == 0

    validate_active_data(root)
    assert [row["Table"] for row in _rows(history) if row["Date"] == "2026-10-10"] == ["1", "2"]
    assert len(_rows(version / "scores_history.csv")) == 1


def test_a_healthy_store_needs_no_repair(store, capsys):
    root, _ = store

    assert main(["--data-dir", str(root)]) == 0
    assert "Geen dubbele speeldagen" in capsys.readouterr().out


@pytest.mark.parametrize(("message", "text", "kind"), [
    ("Active data version failed validation: Duplicate table in pairing row 7.",
     "pairings_history.csv, rij 7: hetzelfde tafelnummer staat twee keer", REPAIRABLE),
    ("Active data version failed validation: Score row has no matching table in row 3.",
     "scores_history.csv, rij 3: een score hoort bij een tafel", REPAIRABLE),
    ("Active data version failed validation: Ambiguous normalized player name in row 4.",
     "players.csv, rij 4: twee keer dezelfde spelersnaam", MANUAL),
    ("Active data version failed validation: Conflicting location alias in row 2.",
     "location_aliases.csv, rij 2", MANUAL),
    ("Cannot read active-version manifest: /app/data/active-version.json",
     "active-version.json is onleesbaar", MANUAL),
    ("Something new", "De gegevens zijn ongeldig", MANUAL),
])
def test_validation_messages_are_explained_in_dutch(message, text, kind):
    explained = explain_data_problem(RuntimeError(message))

    assert text in explained["text"]
    assert explained["kind"] == kind
    assert explained["technical"] == message


def test_runtime_errors_get_a_dutch_message():
    assert dutch_error(DataWriteError("Kies eerst een datum.")) == "Kies eerst een datum."
    assert dutch_error(ValueError("Unknown location name or alias: Zaal X")) == (
        "'Zaal X' is geen bekende locatie. Voeg die eerst toe in Beheer."
    )
    assert dutch_error(ValueError("Duplicate table in pairing row 3.")).startswith(
        "Niet bewaard, want dit zou de gegevens ongeldig maken: pairings_history.csv, rij 3"
    )
