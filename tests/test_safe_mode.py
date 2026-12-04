import csv
import json
import os
import subprocess
import sys
from pathlib import Path

from tests.test_reference_adapter import _activate_version


REPO_ROOT = Path(__file__).resolve().parents[1]

# Render the page that a visitor would get, without starting a server.
RENDER = (
    "import app, json; "
    "html = str(app.maintenance_ui(None)) if app.STARTUP_PROBLEM else ''; "
    "print(json.dumps({'safe_mode': app.STARTUP_PROBLEM is not None, "
    "'adapter': app.REFERENCE_ADAPTER is None, 'html': html}, ensure_ascii=False))"
)


def _import_app(data_root):
    environment = os.environ.copy()
    environment["MANILLEN_DATA_DIR"] = str(data_root)
    environment["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-c", RENDER],
        cwd=REPO_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


def _snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(Path(root).rglob("*")) if path.is_file()
    }


def test_app_with_a_duplicate_table_starts_in_safe_mode_with_a_dutch_repair_page(tmp_path):
    data_root = tmp_path / "store"
    data_root.mkdir()
    version = _activate_version(data_root)
    with (version / "pairings_history.csv").open("a", encoding="utf-8", newline="") as file:
        csv.writer(file).writerow(
            ["2026-10-10", "1", "plr_abcde | plr_fghjk | plr_mnpqr | plr_stuvw", "2026-2027", ""]
        )
    before = _snapshot(data_root)

    state = _import_app(data_root)

    assert state["safe_mode"] is True
    page = state["html"]
    assert "Onderhoud nodig" in page
    assert "pairings_history.csv, rij 3: hetzelfde tafelnummer staat twee keer" in page
    assert "Er is niets gewijzigd." in page
    assert "python repair_data.py --toepassen" in page
    assert "Console" in page and "docker cp" not in page
    assert "Duplicate table in pairing row 3" in page  # under "Technische melding"
    assert _snapshot(data_root) == before


def test_unrepairable_problem_points_to_diagnosis_instead_of_repair(tmp_path):
    data_root = tmp_path / "store"
    data_root.mkdir()
    _activate_version(data_root)
    (data_root / "active-version.json").write_text("{kapot", encoding="utf-8")

    state = _import_app(data_root)

    assert state["safe_mode"] is True
    assert "active-version.json is onleesbaar" in state["html"]
    assert "diagnose_data.py" in state["html"]
    assert "repair_data.py --toepassen" not in state["html"]


def test_valid_data_starts_the_normal_app(tmp_path):
    data_root = tmp_path / "store"
    data_root.mkdir()
    _activate_version(data_root)

    state = _import_app(data_root)

    assert state == {"safe_mode": False, "adapter": False, "html": ""}
