"""Fase 2 of the review: the playing evening keeps going (R-03, R-04, R-07, R-10)."""
import ast
import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from manillen_core.registry_admin import add_player
from manillen_core.safe_write import DataWriteError
from manillen_functions import (
    fill_scorebladen_from_history,
    scoreblad_file_for_date,
    update_pairs_in_csv,
)
from reserve_assignments import get_reserve_assignments, save_reserve_assignments
from tests.test_reference_adapter import _activate_version

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "data" / "Scorebladen.xlsx"
DAY = "2026-12-24"


def _legacy_history(directory, tables):
    lines = ["Date,Table,Players,Season,Location"]
    for number, players in enumerate(tables, start=1):
        lines.append(f"{DAY},{number},{' | '.join(players)},2026-2027,Gent")
    path = directory / "pairings_history.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _tables(count):
    tables = [[f"Speler{t}{p}" for p in "ABCD"] for t in range(1, count + 1)]
    tables[-1][3] = "Reserve 1"
    return tables


def _title_colour(sheet):
    assert sheet["A1"].fill.fill_type == "solid"
    colour = sheet["A1"].fill.fgColor
    return (colour.type, colour.rgb if colour.type == "rgb" else colour.theme, round(colour.tint, 3))


@pytest.mark.parametrize("count", [5, 6, 8])
def test_scorebladen_for_more_than_four_tables(tmp_path, count):
    """R-04: the template has four sheets; extra tables get a copy of Tafel 1."""
    template = tmp_path / "Scorebladen.xlsx"
    shutil.copy(TEMPLATE, template)
    history = _legacy_history(tmp_path, _tables(count))

    output = fill_scorebladen_from_history(
        play_date=DAY,
        history_filename=str(history),
        template_filename=str(template),
        output_dir=str(tmp_path / "out"),
        reserve1="Gast",
    )

    workbook = load_workbook(output)
    assert workbook.sheetnames == [f"Tafel {n}" for n in range(1, count + 1)]
    original = workbook["Tafel 1"]
    # The merged title A1:W1 shows the table number and has its own colour
    # (Excel shows a merged range with the format of A1).
    colours = [_title_colour(workbook[f"Tafel {n}"]) for n in range(1, count + 1)]
    assert len(set(colours)) == count
    for number in range(1, count + 1):
        sheet = workbook[f"Tafel {number}"]
        assert sheet["A1"].value == f"TAFEL {number}"
    for number in range(1, count + 1):
        sheet = workbook[f"Tafel {number}"]
        names = [sheet[cell].value for cell in ("B10", "B19", "E10", "E19")]
        expected = [f"Speler{number}{p}" for p in "ABCD"]
        if number == count:
            expected[3] = "Gast"
        assert names == expected
        assert sheet["C2"].value is not None
        # The copies keep the print layout of the template.
        assert sheet.print_area == original.print_area.replace("Tafel 1", f"Tafel {number}")
        assert sheet.page_setup.orientation == original.page_setup.orientation
        assert sheet.sheet_properties.pageSetUpPr.fitToPage == original.sheet_properties.pageSetUpPr.fitToPage
        assert len(sheet.merged_cells.ranges) == len(original.merged_cells.ranges)
        assert sheet.page_margins.left == original.page_margins.left
    # The template itself is not changed.
    assert load_workbook(template).sheetnames == ["Tafel 1", "Tafel 2", "Tafel 3", "Tafel 4"]


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_scorebladen_have_one_sheet_per_table(tmp_path, count):
    """Fewer tables than the template: the extra template sheets are left out."""
    template = tmp_path / "Scorebladen.xlsx"
    shutil.copy(TEMPLATE, template)
    history = _legacy_history(tmp_path, _tables(count))

    output = fill_scorebladen_from_history(
        play_date=DAY,
        history_filename=str(history),
        template_filename=str(template),
        output_dir=str(tmp_path / "out"),
    )

    workbook = load_workbook(output)
    assert workbook.sheetnames == [f"Tafel {n}" for n in range(1, count + 1)]
    assert workbook.active.title == "Tafel 1"
    assert [sheet.sheet_view.tabSelected for sheet in workbook.worksheets] == (
        [True] + [False] * (count - 1)
    )
    for number in range(1, count + 1):
        sheet = workbook[f"Tafel {number}"]
        assert sheet["B10"].value == f"Speler{number}A"
        assert sheet.print_area
    assert load_workbook(template).sheetnames == ["Tafel 1", "Tafel 2", "Tafel 3", "Tafel 4"]


@pytest.mark.parametrize("count", [2, 5])
def test_scorebladen_print_on_one_a4_over_the_full_width(tmp_path, count):
    """Each table prints on one A4 portrait page, the four games over its width."""
    template = tmp_path / "Scorebladen.xlsx"
    shutil.copy(TEMPLATE, template)
    history = _legacy_history(tmp_path, _tables(count))

    output = fill_scorebladen_from_history(
        play_date=DAY,
        history_filename=str(history),
        template_filename=str(template),
        output_dir=str(tmp_path / "out"),
    )

    for sheet in load_workbook(output).worksheets:
        # Up to the last name column W; the empty spacer column X is left out.
        assert sheet.print_area == f"'{sheet.title}'!$A$1:$W$28"
        assert sheet.page_setup.paperSize == 9
        assert sheet.page_setup.orientation == "portrait"
        assert sheet.sheet_properties.pageSetUpPr.fitToPage
        assert sheet.page_setup.fitToWidth == 1
        assert sheet.page_setup.fitToHeight == 1
        assert sheet.print_options.horizontalCentered
        assert sheet.page_margins.left == pytest.approx(1 / 2.54)
        assert sheet.page_margins.right == pytest.approx(1 / 2.54)
        assert 60 <= sheet.page_setup.scale <= 70
        # The small texts are larger: title, dates, 'Punten:' and round numbers.
        assert sheet["A1"].font.sz == 16
        assert sheet["A2"].font.sz == sheet["C2"].font.sz == sheet["U2"].font.sz == 14
        assert sheet["C3"].font.sz == sheet["V3"].font.sz == 12
        assert sheet["A4"].font.sz == sheet["S28"].font.sz == 12
        assert sheet["B10"].font.sz == 14


def test_scorebladen_problems_are_reported_in_dutch(tmp_path):
    history = _legacy_history(tmp_path, _tables(2))
    with pytest.raises(ValueError, match="Er is geen indeling bewaard op 2026-12-25"):
        fill_scorebladen_from_history(
            play_date="2026-12-25",
            history_filename=str(history),
            template_filename=str(TEMPLATE),
            output_dir=str(tmp_path / "out"),
        )
    with pytest.raises(FileNotFoundError, match="Het sjabloon voor de scorebladen ontbreekt"):
        fill_scorebladen_from_history(
            play_date=DAY,
            history_filename=str(history),
            template_filename=str(tmp_path / "ontbreekt.xlsx"),
            output_dir=str(tmp_path / "out"),
        )


@pytest.fixture
def id_store(tmp_path):
    root = tmp_path / "store"
    root.mkdir()
    version = _activate_version(root)
    update_pairs_in_csv(
        [("An", "Bruno", "José", "Reserve 1")],
        str(version / "pairings.csv"),
        history_filename=str(version / "pairings_history.csv"),
        play_date=DAY,
        season="2026-2027",
    )
    return root, version


def test_an_unknown_guest_gets_a_dutch_explanation_and_nothing_is_saved(id_store):
    """R-07 / B4: register the guest first, then save again."""
    root, version = id_store
    path = version / "reserve_assignments.csv"
    before = path.read_bytes()

    with pytest.raises(DataWriteError) as caught:
        save_reserve_assignments(DAY, {"Reserve 1": "Onbekende Gast"}, path)

    message = str(caught.value)
    assert "'Onbekende Gast' (Reserve 1) is geen geregistreerde speler" in message
    assert "Beheer > Spelers" in message and "niet in de pool" in message
    assert "Unknown" not in message
    assert path.read_bytes() == before

    add_player("Onbekende Gast", pool_member=False, data_root=root)
    save_reserve_assignments(DAY, {"Reserve 1": "Onbekende Gast"}, path)
    assert get_reserve_assignments(DAY, path) == {"Reserve 1": "Onbekende Gast"}


def _function(name):
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    raise AssertionError(f"{name} not found in app.py")


def _called_names(node):
    return {
        call.func.id if isinstance(call.func, ast.Name) else getattr(call.func, "attr", "")
        for call in ast.walk(node)
        if isinstance(call, ast.Call)
    }


def test_publishing_never_saves_reserve_names():
    """R-03 / B3: only the Scorebladen tab saves reserve names."""
    for name in ("run_publication", "save_and_publish_handler", "admin_action"):
        calls = _called_names(_function(name))
        assert "save_reserve_assignments" not in calls, name
        assert "rendered_reserve_assignments" not in calls, name


def test_the_scoreblad_download_belongs_to_the_chosen_date(tmp_path):
    """R-10: a sheet made for date A is not offered for date B."""
    made_a = tmp_path / "scorebladen20261210.xlsx"
    made_a.write_bytes(b"a")
    generated = ("2026-12-10", str(made_a))

    assert scoreblad_file_for_date("2026-12-10", tmp_path, generated) == str(made_a)
    assert scoreblad_file_for_date("2026-12-17", tmp_path, generated) is None
    assert scoreblad_file_for_date(None, tmp_path, generated) is None

    made_b = tmp_path / "scorebladen20261217.xlsx"
    made_b.write_bytes(b"b")
    assert scoreblad_file_for_date("2026-12-17", tmp_path, generated) == str(made_b)
    # A sheet made earlier for the chosen date is found without a generation.
    assert scoreblad_file_for_date("2026-12-10", tmp_path) == str(made_a)


def test_the_app_uses_the_date_bound_scoreblad():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert 'startswith("ERROR:")' not in source
    assert "scoreblad_file_for_date(" in source
