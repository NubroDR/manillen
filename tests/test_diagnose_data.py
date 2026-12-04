import csv
import hashlib
import json
from pathlib import Path

from data_paths import VERSIONED_FILES
from diagnose_data import diagnose, format_report, main
from versioned_data import VERSIONED_SCHEMAS


SEASON = "2026-2027"
PLAYERS = [
    {"PlayerID": "plr_abcde", "Name": "Anna Proef", "PoolMember": "1", "Active": "1"},
    {"PlayerID": "plr_fghjk", "Name": "Bram Proef", "PoolMember": "1", "Active": "1"},
    {"PlayerID": "plr_mnpqr", "Name": "José Proef", "PoolMember": "1", "Active": "1"},
    {"PlayerID": "plr_stuvw", "Name": "Dirk Proef", "PoolMember": "1", "Active": "1"},
    {"PlayerID": "plr_xyz23", "Name": "Eva Proef", "PoolMember": "1", "Active": "1"},
    {"PlayerID": "plr_ddddd", "Name": "Fien Proef", "PoolMember": "1", "Active": "1"},
    {"PlayerID": "plr_aaaaa", "Name": "Oud Lid", "PoolMember": "0", "Active": "0"},
]
RESERVE_TABLES = (
    "plr_abcde | plr_fghjk | plr_mnpqr | RESERVE:1",
    "plr_stuvw | plr_xyz23 | plr_ddddd | RESERVE:2",
)


def _write_csv(path, headers, rows=()):
    with Path(path).open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _history(date, table, players):
    return {"Date": date, "Table": str(table), "Players": players, "Season": SEASON,
            "Location": "loc_abcde"}


def _score(date, game, first, second):
    return {"Date": date, "Table": "1", "Game": str(game),
            "Team1Players": "plr_abcde | plr_fghjk", "Team2Players": "plr_mnpqr | RESERVE:1",
            "Team1Score": str(first), "Team2Score": str(second)}


def _id_store(root, **overrides):
    rows = {
        "players.csv": PLAYERS,
        "player_aliases.csv": [],
        "locations.csv": [{"LocationID": "loc_abcde", "Name": "Zaal", "Active": "1"}],
        "location_aliases.csv": [],
        "pairings.csv": [],
        "pairings_history.csv": [
            _history("2026-10-10", 1, RESERVE_TABLES[0]),
            _history("2026-10-10", 2, RESERVE_TABLES[1]),
        ],
        "scores_history.csv": [_score("2026-10-10", 1, 101, 40)],
        "reserve_assignments.csv": [
            {"Date": "2026-10-10", "Slot": "RESERVE:1", "PlayerID": "plr_aaaaa"},
        ],
        "seasons.csv": [{"Season": SEASON, "SeasonNumber": "1",
                         "SeasonStartYear": "2026", "Status": "actief"}],
    }
    rows.update(overrides)
    version_dir = root / "versions" / "v_test123"
    version_dir.mkdir(parents=True)
    for filename in VERSIONED_FILES:
        _write_csv(version_dir / filename, VERSIONED_SCHEMAS[filename], rows[filename])
    (root / "active-version.json").write_text(json.dumps({
        "manifest_version": 1, "active_version": "v_test123",
    }), encoding="utf-8")
    _write_csv(root / "seasons_history.csv",
               ["Season", "SeasonNumber", "Pool", "Gold", "Silver", "Bronze", "RedLantern"],
               [{"Season": "2019-2020", "SeasonNumber": "1", "Pool": "12",
                 "Gold": "Anna Proef", "Silver": "Bram Proef", "Bronze": "José Proef",
                 "RedLantern": "Dirk Proef"}])
    return root


def _hashes(root):
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(Path(root).rglob("*")) if path.is_file()
    }


def test_clean_id_store_reports_nothing_and_changes_no_file(tmp_path):
    root = _id_store(tmp_path)
    before = _hashes(root)

    result = diagnose(root)

    assert result["version"] == {"manifest": True, "valid": True, "error": None,
                                 "versioned": True, "version": "v_test123"}
    for key in ("duplicate_tables", "scores_without_playday", "accent_groups",
                "unsafe_names", "unresolved_legacy_names", "legacy_names_outside_pool",
                "closed_seasons", "games_without_101", "award_names_changing"):
        assert result[key] == [], key
    day = result["reserves"][0]
    assert day["assigned"] == [("RESERVE:1", "Oud Lid")]
    assert day["open_slots"] == ["RESERVE:2"]
    assert day["problems"] == []
    assert main(["--data-dir", str(root)]) == 0
    assert _hashes(root) == before


def test_damaged_id_store_shows_every_trace_even_when_validation_fails(tmp_path):
    players = PLAYERS + [
        {"PlayerID": "plr_bbbbb", "Name": "=Som", "PoolMember": "0", "Active": "1"},
        {"PlayerID": "plr_ccccc", "Name": "Kim <b>", "PoolMember": "0", "Active": "1"},
    ]
    root = _id_store(
        tmp_path,
        **{
            "players.csv": players,
            "player_aliases.csv": [
                {"Alias": "Jose Proef", "PlayerID": "plr_mnpqr", "Source": "manual"},
            ],
            "pairings_history.csv": [
                _history("2026-10-10", 1, RESERVE_TABLES[0]),
                _history("2026-10-10", 1, RESERVE_TABLES[0]),
                _history("2026-10-17", 1, "plr_xyz23 | plr_fghjk | plr_mnpqr | RESERVE:1"),
            ],
            "scores_history.csv": [
                _score("2026-10-10", 1, 50, 20),
                _score("2026-09-01", 1, 101, 10),
            ],
            "reserve_assignments.csv": [
                {"Date": "2026-10-17", "Slot": "RESERVE:1", "PlayerID": "plr_fghjk"},
                {"Date": "2026-10-17", "Slot": "RESERVE:2", "PlayerID": "plr_abcde"},
                {"Date": "2026-08-01", "Slot": "RESERVE:1", "PlayerID": "plr_abcde"},
            ],
            "seasons.csv": [
                {"Season": "2025-2026", "SeasonNumber": "1", "SeasonStartYear": "2025",
                 "Status": "afgesloten"},
                {"Season": SEASON, "SeasonNumber": "2", "SeasonStartYear": "2026",
                 "Status": "actief"},
            ],
        },
    )
    _write_csv(root / "seasons_history.csv",
               ["Season", "SeasonNumber", "Pool", "Gold", "Silver", "Bronze", "RedLantern"],
               [{"Season": "2019-2020", "SeasonNumber": "1", "Pool": "12",
                 "Gold": "Anna Proef | Vroeger Lid", "Silver": "Oud Lid", "Bronze": "",
                 "RedLantern": "jose proef"}])
    before = _hashes(root)

    result = diagnose(root)

    assert result["version"]["valid"] is False
    assert "failed validation" in result["version"]["error"]
    assert result["duplicate_tables"] == [("2026-10-10", "1")]
    assert result["scores_without_playday"] == ["2026-09-01"]
    reserves = {day["date"]: day for day in result["reserves"]}
    assert reserves["2026-10-17"]["problems"] == [
        "Bram Proef speelt deze dag ook als gewone speler",
        "RESERVE:2 bestaat niet op deze speeldag",
    ]
    assert reserves["2026-08-01"]["problems"] == ["reservenamen voor een datum zonder speeldag"]
    assert result["accent_groups"] == [["Jose Proef", "José Proef"]]
    assert result["unsafe_names"] == ["=Som", "Kim <b>"]
    assert result["unresolved_legacy_names"] == [("Vroeger Lid", ["2019-2020"])]
    assert result["legacy_names_outside_pool"] == [("Oud Lid", ["2019-2020"])]
    assert result["closed_seasons"] == ["2025-2026"]
    assert result["games_without_101"] == [("2026-10-10", "1", "1", "50-20")]
    assert main(["--data-dir", str(root)]) == 1
    assert _hashes(root) == before


def test_legacy_store_uses_names_and_flags_a_reserve_who_also_played(tmp_path):
    (tmp_path / "AllPlayers.csv").write_text("Anna Proef\nBram Proef\nCor Proef\nDirk Proef\n",
                                             encoding="utf-8")
    _write_csv(tmp_path / "pairings_history.csv", VERSIONED_SCHEMAS["pairings_history.csv"], [
        {"Date": "2026-10-10", "Table": "1",
         "Players": "Anna Proef | Bram Proef | Cor Proef | Reserve 1",
         "Season": SEASON, "Location": "Zaal"},
    ])
    _write_csv(tmp_path / "reserve_assignments.csv", ["Date", "Slot", "Name"],
               [{"Date": "2026-10-10", "Slot": "Reserve 1", "Name": "Anna Proef"}])
    _write_csv(tmp_path / "scores_history.csv", VERSIONED_SCHEMAS["scores_history.csv"])
    before = _hashes(tmp_path)

    result = diagnose(tmp_path)

    assert result["version"]["version"] == "legacy"
    assert result["version"]["valid"] is True
    assert result["reserves"][0]["assigned"] == [("RESERVE:1", "Anna Proef")]
    assert result["reserves"][0]["problems"] == [
        "Anna Proef speelt deze dag ook als gewone speler",
    ]
    assert _hashes(tmp_path) == before


def test_award_names_that_fase_3_links_differently_are_listed(tmp_path, capsys):
    """Gate for Fase 3 step 3: compare today's name rule with the registry."""
    root = _id_store(tmp_path, **{"player_aliases.csv": [
        {"Alias": "Eva Vroeger", "PlayerID": "plr_xyz23", "Source": "rename"},
    ]})
    _write_csv(root / "seasons_history.csv",
               ["Season", "SeasonNumber", "Pool", "Gold", "Silver", "Bronze", "RedLantern"],
               [{"Season": "2019-2020", "SeasonNumber": "1", "Pool": "12",
                 "Gold": "Anna Proef", "Silver": "Bram Proef B", "Bronze": "Eva Vroeger",
                 "RedLantern": "Dirk Proef"}])

    result = diagnose(root)

    assert result["award_names_changing"] == [
        ("Bram Proef B", "Bram Proef", "Bram Proef B", ["2019-2020"]),
        # Today's rule drops the last word, so the old name became "Eva".
        ("Eva Vroeger", "Eva", "Eva Proef", ["2019-2020"]),
    ]
    assert main(["--data-dir", str(root), "--alleen-aantallen"]) == 1
    output = capsys.readouterr().out
    assert "10. Oude prijsnamen die na Fase 3 anders gekoppeld worden: 2" in output
    assert "Bram" not in output
    main(["--data-dir", str(root)])
    output = capsys.readouterr().out
    assert "Bram Proef B: nu bij Bram Proef, straks een oud-speler zonder registratie" in output
    assert "Eva Vroeger: nu als oud-speler Eva, straks bij Eva Proef" in output


def test_counts_only_report_contains_no_names(tmp_path, capsys):
    root = _id_store(tmp_path)
    _write_csv(root / "seasons_history.csv",
               ["Season", "SeasonNumber", "Pool", "Gold", "Silver", "Bronze", "RedLantern"],
               [{"Season": "2019-2020", "SeasonNumber": "1", "Pool": "12",
                 "Gold": "Vroeger Lid", "Silver": "", "Bronze": "", "RedLantern": ""}])

    main(["--data-dir", str(root), "--alleen-aantallen"])
    counts = capsys.readouterr().out
    full = format_report(diagnose(root))

    assert "Vroeger Lid" in full and "Oud Lid" in full
    assert "Proef" not in counts and "Lid" not in counts and "LET OP" not in counts
    assert "Legacyprijsnamen zonder speler of alias (R-05, R-17): 1" in counts


def test_unreadable_manifest_is_reported_and_other_checks_are_skipped(tmp_path, capsys):
    (tmp_path / "active-version.json").write_text("{kapot", encoding="utf-8")
    before = _hashes(tmp_path)

    assert main(["--data-dir", str(tmp_path)]) == 1

    output = capsys.readouterr().out
    assert "FOUT: de gegevensmap kan niet bepaald worden" in output
    assert "overgeslagen" in output
    assert _hashes(tmp_path) == before
