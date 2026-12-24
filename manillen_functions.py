import csv
import itertools as it
import re
import shutil
from collections import defaultdict
from copy import copy
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Color, PatternFill
from openpyxl.utils import range_boundaries
from openpyxl.worksheet.properties import PageSetupProperties

from data_paths import DATA_DIR
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.data_helpers import load_pairing_records
from manillen_core.season_helpers import DEFAULT_SEASON, migrate_pairing_history
from manillen_core.playday_admin import (
    HISTORY_FIELDS,
    PlaydayExistsError,
    _iso_date as _playday_iso_date,
    describe_existing_playday,
    playday_summary,
    save_playday,
)
from manillen_core.safe_write import read_csv_rows, replace_csv_files
from manillen_core.table_allocation import (
    TABLE_SIZE,
    allocate_tables,
    reserve_load_from_history,
)

RESERVE_FILL = PatternFill(fill_type='solid', fgColor='FFF0CF')
RESERVE_TEXT_COLOR = '806B1D'


def load_all_players(csv_filename=str(DATA_DIR / 'AllPlayers.csv')):
    """
    Load all players from a CSV file with one column (no header).
    Returns a list of player names.
    """
    path = Path(csv_filename)
    if path.name == "players.csv":
        return ReferenceAdapter.for_data_file(path).player_pool()

    players = []
    try:
        with open(csv_filename, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if row and row[0].strip():  # Skip empty rows
                    players.append(row[0].strip())
    except FileNotFoundError:
        print(f"Warning: File '{csv_filename}' not found. Using empty player list.")
    
    return players

def create_player_pool(active_players):
    """
    Create player pool with reserve players if needed to fill tables of 4.
    Returns: (active_pool, number_of_tables, reserve_players_added)
    """
    number_of_active_players = len(active_players)
    number_of_tables = number_of_active_players // 4
    reserve_players = 0
    active_pool = active_players[:]
    
    # Add reserve players if needed
    if number_of_active_players % 4 != 0:
        number_of_tables += 1
        reserve_players = number_of_tables * 4 - number_of_active_players
        for reserve_player in range(reserve_players):
            active_pool.append(f"Reserve {reserve_player + 1}")
    
    print(f'Aantal tafels: {number_of_tables}')
    print(f'Aangevuld met {reserve_players} reservespelers')
    
    return active_pool, number_of_tables, reserve_players

def load_pair_counts(csv_filename=str(DATA_DIR / 'pairings.csv')):
    """Load existing pair counts from CSV."""
    pair_counts = defaultdict(int)
    adapter = ReferenceAdapter.for_data_file(csv_filename)
    try:
        with open(csv_filename, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader, None)  # Skip header
            for row in reader:
                if row:
                    pair = tuple(sorted([
                        adapter.player_name(row[0]),
                        adapter.player_name(row[1]),
                    ]))
                    pair_counts[pair] = int(row[2])
    except FileNotFoundError:
        pass
    return pair_counts


def save_pairings_history(
    config,
    play_date=None,
    history_filename=str(DATA_DIR / 'pairings_history.csv'),
    season=DEFAULT_SEASON,
    location="",
    reference_adapter=None,
):
    """Save a table pairing configuration to a history CSV file.

    Refuses a date that already has a playday and never falls back to today's
    date. Use ``update_pairs_in_csv`` to also raise the partner counts.
    """
    iso = _playday_iso_date(play_date)
    history_path = Path(history_filename)
    adapter = reference_adapter or ReferenceAdapter.for_data_file(history_path)
    if history_path.exists() and not adapter.is_versioned:
        migrate_pairing_history(history_path)
    location_token = adapter.location_id(location)
    tables = [[adapter.player_id(player) for player in group] for group in config]
    summary = playday_summary(iso, history_path)
    if summary["tables"]:
        raise PlaydayExistsError(describe_existing_playday(summary))
    fields, rows = read_csv_rows(history_path)
    fields = fields or list(HISTORY_FIELDS)
    rows = list(rows) + [
        {
            'Date': iso,
            'Table': str(table_number),
            'Players': ' | '.join(tokens),
            'Season': season,
            'Location': location_token,
        }
        for table_number, tokens in enumerate(tables, start=1)
    ]
    replace_csv_files({history_path: (fields, rows)})


SCOREBLAD_DATE_CELLS = ('C2', 'I2', 'O2', 'U2')
# Each name block is laid out as two vertical team columns:
# left-team-top, left-team-bottom, right-team-top, right-team-bottom
SCOREBLAD_NAME_BLOCKS = [
    ('B10', 'B19', 'E10', 'E19'),
    ('H10', 'H19', 'K10', 'K19'),
    ('N10', 'N19', 'Q10', 'Q19'),
    ('T10', 'T19', 'W10', 'W19'),
]
# Print layout of every table sheet: one A4 portrait page with the four games
# side by side over the full width (the empty spacer column X is left out).
SCOREBLAD_PRINT_AREA = 'A1:W28'
SCOREBLAD_PAPER_A4 = 9
SCOREBLAD_SIDE_MARGIN = 1 / 2.54  # inch (1 cm)
SCOREBLAD_TOP_MARGIN = 1.5 / 2.54  # inch (1.5 cm)
SCOREBLAD_HEADER_MARGIN = 0.3 / 2.54  # inch
_A4_PORTRAIT_PT = (595.3, 841.9)
_DEFAULT_COLUMN_WIDTH = 8.43
_DEFAULT_ROW_HEIGHT = 15.0


# Minimum font sizes (pt) of the small texts, so they read well on paper; the
# cells are wide and high enough for these sizes. Larger sizes are kept.
SCOREBLAD_FONT_SIZES = {
    'A1': 16,  # TAFEL n
    **{cell: 14 for cell in ('A2', 'G2', 'M2', 'S2')},  # 'datum:'
    **{cell: 14 for cell in SCOREBLAD_DATE_CELLS},
    **{cell: 12 for cell in ('C3', 'D3', 'I3', 'J3', 'O3', 'P3', 'U3', 'V3')},  # 'Punten:'
    **{f'{column}{row}': 12 for column in 'AGMS' for row in range(4, 29)},  # ronde 1-25
}
SCOREBLAD_DATE_ROW_HEIGHT = 20  # pt, room for the 14 pt date


def _enlarge_scoreblad_fonts(sheet):
    """Raise the small texts of ``sheet`` to ``SCOREBLAD_FONT_SIZES``."""
    for coordinate, size in SCOREBLAD_FONT_SIZES.items():
        cell = sheet[coordinate]
        if (cell.font.sz or 0) < size:
            font = copy(cell.font)
            font.sz = size
            cell.font = font
    row = sheet.row_dimensions[2]
    if (row.height or 0) < SCOREBLAD_DATE_ROW_HEIGHT:
        row.height = SCOREBLAD_DATE_ROW_HEIGHT


def _column_width(sheet, index):
    for dimension in sheet.column_dimensions.values():
        if dimension.min and dimension.max and dimension.min <= index <= dimension.max:
            if dimension.width:
                return dimension.width
    return sheet.sheet_format.defaultColWidth or _DEFAULT_COLUMN_WIDTH


def _print_scale(sheet, last_column, last_row, usable_width, usable_height):
    """Scale (percent) at which the print area fills the page width.

    Only a fallback for programs that ignore "fit to one page"; Excel and
    LibreOffice compute the scale themselves.
    """
    # Calibri 11: about 7 px per character plus 5 px padding; 0.75 pt per px.
    width = sum(int(_column_width(sheet, i) * 7 + 5) for i in range(1, last_column + 1)) * 0.75
    height = sum(
        sheet.row_dimensions[row].height or sheet.sheet_format.defaultRowHeight or _DEFAULT_ROW_HEIGHT
        for row in range(1, last_row + 1)
    )
    return max(10, min(100, int(min(usable_width / width, usable_height / height) * 100)))


def _apply_scoreblad_print_layout(sheet):
    """Print ``sheet`` on one A4 portrait page, the four games over the full width."""
    sheet.print_area = SCOREBLAD_PRINT_AREA
    sheet.page_setup.paperSize = SCOREBLAD_PAPER_A4
    sheet.page_setup.orientation = 'portrait'
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 1
    sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    margins = sheet.page_margins
    margins.left = margins.right = SCOREBLAD_SIDE_MARGIN
    margins.top = margins.bottom = SCOREBLAD_TOP_MARGIN
    margins.header = margins.footer = SCOREBLAD_HEADER_MARGIN
    sheet.print_options.horizontalCentered = True
    page_width, page_height = _A4_PORTRAIT_PT
    last_column, last_row = range_boundaries(SCOREBLAD_PRINT_AREA)[2:]
    sheet.page_setup.scale = _print_scale(
        sheet,
        last_column,
        last_row,
        page_width - 2 * SCOREBLAD_SIDE_MARGIN * 72,
        page_height - 2 * SCOREBLAD_TOP_MARGIN * 72,
    )


def _normalize_play_date(play_date):
    if play_date is None:
        return date.today()
    if isinstance(play_date, date):
        return play_date
    if isinstance(play_date, str):
        try:
            return date.fromisoformat(play_date)
        except ValueError:
            pass
        if len(play_date) == 8 and play_date.isdigit():
            return date.fromisoformat(
                f"{play_date[:4]}-{play_date[4:6]}-{play_date[6:]}"
            )
    raise ValueError('play_date must be a date or string in YYYY-MM-DD / YYYYMMDD format')


def _clear_scoreblad_sheet(ws):
    for cell in SCOREBLAD_DATE_CELLS:
        ws[cell].value = None
    for block in SCOREBLAD_NAME_BLOCKS:
        for cell in block:
            ws[cell].value = None


def _load_pairings_history(play_date=None, history_filename=str(DATA_DIR / 'pairings_history.csv')):
    """Load pairings for a given date from pairings_history.csv."""
    play_date = _normalize_play_date(play_date).isoformat()
    adapter = ReferenceAdapter.for_data_file(history_filename)
    pairings_by_table = {}

    try:
        with open(history_filename, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader, None)
            for row in reader:
                if len(row) < 3:
                    continue
                row_date = row[0].strip()
                if row_date != play_date:
                    continue
                try:
                    table_number = int(row[1])
                except ValueError:
                    continue
                if table_number < 1:
                    raise ValueError(f'Tafelnummer {table_number} op {play_date} is ongeldig.')
                if table_number in pairings_by_table:
                    raise ValueError(f'Tafel {table_number} staat twee keer in de indeling van {play_date}.')
                players = [
                    adapter.player_name(p)
                    for p in row[2].split('|')
                    if p.strip()
                ]
                if len(players) != 4:
                    raise ValueError(
                        f'Tafel {table_number} op {play_date} heeft {len(players)} spelers in plaats van 4.'
                    )
                pairings_by_table[table_number] = players
    except FileNotFoundError:
        raise FileNotFoundError(f'De speeldagen ontbreken: {history_filename}')

    if not pairings_by_table:
        raise ValueError(f'Er is geen indeling bewaard op {play_date}.')

    return [pairings_by_table[key] for key in sorted(pairings_by_table)]


def scoreblad_file_for_date(play_date, output_dir, generated=None):
    """The scorebladen file of ``play_date``, or None (review R-10).

    ``generated`` is the ``(date, path)`` of the last sheet made in this
    session; it only counts for that same date. Otherwise an earlier sheet of
    the chosen date in ``output_dir`` is used.
    """
    if not play_date:
        return None
    if generated and generated[0] == play_date and Path(generated[1]).exists():
        return str(generated[1])
    path = Path(output_dir) / f"scorebladen{str(play_date).replace('-', '')}.xlsx"
    return str(path) if path.exists() else None


# Title colours for tables beyond the template: the theme accents (4-9) at
# the template's tint first, then lighter; colours already used are skipped.
_TITLE_TINTS = (0.3999755851924192, 0.7999816888943144, 0.5999938962981048)


def _title_colour_key(colour):
    if colour.type == 'theme':
        return ('theme', colour.theme, round(colour.tint or 0, 3))
    return (colour.type, colour.rgb if colour.type == 'rgb' else colour.indexed, 0)


def _title_cells(sheet):
    """The cells of the title (the merged range containing A1, else A1)."""
    for merged in sheet.merged_cells.ranges:
        if 'A1' in merged:
            return [sheet.cell(row, column) for row, column in merged.cells]
    return [sheet['A1']]


def _number_title(workbook, sheet, number):
    """Give the copied title row its own table number and colour (R-04)."""
    title = sheet['A1'].value
    if isinstance(title, str) and re.search(r'\d+', title):
        sheet['A1'].value = re.sub(r'\d+', str(number), title, count=1)
    fill = sheet['A1'].fill
    if fill.fill_type != 'solid':
        return
    used = {
        _title_colour_key(other['A1'].fill.fgColor)
        for other in workbook.worksheets
        if other is not sheet and other['A1'].fill.fill_type == 'solid'
    }
    candidates = [Color(theme=theme, tint=tint) for tint in _TITLE_TINTS for theme in range(4, 10)]
    free = [colour for colour in candidates if _title_colour_key(colour) not in used]
    colour = free[0] if free else candidates[number % len(candidates)]
    new_fill = PatternFill(fill_type='solid', fgColor=colour, bgColor=copy(fill.bgColor))
    for cell in _title_cells(sheet):
        if cell.fill.fill_type == 'solid':
            cell.fill = copy(new_fill)


def _add_table_sheet(workbook, number):
    """Copy the template sheet 'Tafel 1' for table ``number`` (review R-04).

    ``copy_worksheet`` copies cells, styles, merged cells, sizes, margins and
    page setup; the print area, header/footer, view and conditional formats
    are copied here as well.
    """
    source = workbook['Tafel 1']
    sheet = workbook.copy_worksheet(source)
    sheet.title = f'Tafel {number}'
    if source.print_area:
        sheet.print_area = [area.split('!')[-1] for area in source.print_area.split(',')]
    if source.print_title_rows:
        sheet.print_title_rows = source.print_title_rows
    if source.print_title_cols:
        sheet.print_title_cols = source.print_title_cols
    sheet.HeaderFooter = copy(source.HeaderFooter)
    sheet.sheet_view.zoomScale = source.sheet_view.zoomScale
    sheet.sheet_view.showGridLines = source.sheet_view.showGridLines
    sheet.sheet_view.view = source.sheet_view.view
    for formatting in source.conditional_formatting:
        for rule in formatting.rules:
            sheet.conditional_formatting.add(str(formatting.sqref), copy(rule))
    for validation in source.data_validations.dataValidation:
        sheet.add_data_validation(copy(validation))
    _number_title(workbook, sheet, number)
    return sheet


def _get_reserve_substitutions(reserve1=None, reserve2=None, reserve3=None):
    return {
        'Reserve 1': reserve1.strip() if isinstance(reserve1, str) and reserve1.strip() else None,
        'Reserve 2': reserve2.strip() if isinstance(reserve2, str) and reserve2.strip() else None,
        'Reserve 3': reserve3.strip() if isinstance(reserve3, str) and reserve3.strip() else None,
    }


def fill_scorebladen_from_history(
    play_date=None,
    history_filename=str(DATA_DIR / 'pairings_history.csv'),
    template_filename=str(DATA_DIR / 'Scorebladen.xlsx'),
    output_dir=None,
    reserve1=None,
    reserve2=None,
    reserve3=None,
):
    """Fill scorebladen from a past pairing history date."""
    pairings = _load_pairings_history(play_date, history_filename)
    return fill_scorebladen(
        pairings,
        play_date=play_date,
        template_filename=template_filename,
        output_dir=output_dir,
        reserve1=reserve1,
        reserve2=reserve2,
        reserve3=reserve3,
    )


def fill_scorebladen(
    pairings,
    play_date=None,
    template_filename=str(DATA_DIR / 'Scorebladen.xlsx'),
    output_dir=None,
    reserve1=None,
    reserve2=None,
    reserve3=None,
):
    """Fill the Excel scorebladen template based on the given table pairings.

    pairings: list of 4-player groups, one group per table.
    play_date: date or string; written into the date cells of each used sheet.
    template_filename: Excel template to read.
    output_dir: optional directory where the filled copy is saved.
    reserve1/reserve2/reserve3: optional substitute names for placeholders Reserve 1/2/3.

    Returns the output file path as a string.
    """
    play_date = _normalize_play_date(play_date)
    template_path = Path(template_filename)
    if not template_path.exists():
        raise FileNotFoundError(
            f"Het sjabloon voor de scorebladen ontbreekt: {template_path.name}"
        )

    if not isinstance(pairings, (list, tuple)):
        raise ValueError('pairings must be a list or tuple of table groups')

    table_count = len(pairings)
    if table_count < 1:
        raise ValueError('Er zijn geen tafels om scorebladen voor te maken.')

    reserve_substitutions = _get_reserve_substitutions(reserve1, reserve2, reserve3)

    default_output_dir = template_path.parent / 'Scorebladen'
    output_dir = Path(output_dir) if output_dir else default_output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    output_filename = f"scorebladen{play_date.strftime('%Y%m%d')}.xlsx"
    output_path = output_dir / output_filename
    shutil.copy(template_path, output_path)

    wb = load_workbook(output_path)
    if 'Tafel 1' not in wb.sheetnames:
        raise ValueError("Het sjabloon voor de scorebladen heeft geen blad 'Tafel 1'.")
    # Copy the still empty template sheet for every table it lacks (R-04).
    for table_number in range(2, table_count + 1):
        if f'Tafel {table_number}' not in wb.sheetnames:
            _add_table_sheet(wb, table_number)
    # Only one sheet per table: template sheets beyond the table count go.
    number = table_count + 1
    while f'Tafel {number}' in wb.sheetnames:
        del wb[f'Tafel {number}']
        number += 1
    wb.active = 0
    for sheet in wb.worksheets:
        sheet.sheet_view.tabSelected = sheet is wb.active

    for table_index in range(table_count):
        ws = wb[f'Tafel {table_index + 1}']
        _clear_scoreblad_sheet(ws)
        _enlarge_scoreblad_fonts(ws)
        _apply_scoreblad_print_layout(ws)

        group = pairings[table_index]
        if not isinstance(group, (list, tuple)) or len(group) != 4:
            raise ValueError('Each table grouping must be a list or tuple of 4 player names')
        players = [str(player) for player in group]

        for cell in SCOREBLAD_DATE_CELLS:
            ws[cell].value = play_date

        # Write the three unique 2v2 matchups
        matchups = [
            (players[0], players[1], players[2], players[3]),
            (players[0], players[2], players[1], players[3]),
            (players[0], players[3], players[1], players[2]),
        ]

        for block, matchup in zip(SCOREBLAD_NAME_BLOCKS, matchups):
            for cell, player in zip(block, matchup):
                cell_value = reserve_substitutions.get(player, player)
                ws[cell].value = cell_value
                if player.casefold().startswith('reserve '):
                    ws[cell].fill = copy(RESERVE_FILL)
                    font = copy(ws[cell].font)
                    font.color = RESERVE_TEXT_COLOR
                    ws[cell].font = font

    wb.save(output_path)

    print(f"Saved filled scorebladen to {output_path}")
    return str(output_path)


def make_groups_greedy(pool, group_size, csv_filename, max_configs=20, history_filename=None,
                       exclude_date=None):
    """Propose table divisions for ``pool`` (players plus reserve labels).

    Uses the local search in ``manillen_core.table_allocation`` on the partner
    counts in ``csv_filename``; with ``history_filename`` the reserve tables
    rotate fairly. Returns ``[(score, tables), ...]`` best first, where
    ``score`` is the highest number of earlier games together of any two
    table-mates. The saved tables of ``exclude_date`` do not count: they are the
    ones being replaced. (The name is kept for compatibility; the search is no longer
    greedy.)
    """
    if group_size != TABLE_SIZE:
        raise ValueError("Alleen tafels van 4 worden ondersteund.")
    if len(pool) % group_size != 0:
        raise ValueError("Aantal deelnemers is niet deelbaar door de groep grootte")
    pair_counts = dict(load_pair_counts(csv_filename))
    reserve_load = {}
    if history_filename:
        adapter = ReferenceAdapter.for_data_file(history_filename)
        records = load_pairing_records(history_filename, adapter)
        if exclude_date:
            for record in records:
                if record["Date"] != exclude_date:
                    continue
                for pair in it.combinations(sorted(record["Players"]), 2):
                    if pair_counts.get(pair):
                        pair_counts[pair] -= 1
            records = [record for record in records if record["Date"] != exclude_date]
        reserve_load = reserve_load_from_history(records)
    results = allocate_tables(pool, pair_counts, reserve_load, max_configs=max_configs)
    return [(goal[0], [tuple(table) for table in tables]) for goal, tables in results]


def update_pairs_in_csv(
    config,
    csv_filename,
    history_filename=None,
    play_date=None,
    season=DEFAULT_SEASON,
    location="",
    replace=False,
    keep_reserve_names=False,
):
    """Save a playday: its tables and the raised partner counts, together.

    Each group of 4 players adds 6 pairs; pairs with a reserve are skipped.
    A date that already has a playday is refused (``PlaydayExistsError``)
    unless ``replace`` is true and that playday has no scores yet. Nothing is
    written when a name, location, or the resulting data is invalid.
    """
    if history_filename is None:
        history_filename = Path(csv_filename).resolve().parent / 'pairings_history.csv'
    return save_playday(
        config,
        play_date,
        csv_filename,
        history_filename,
        season=season,
        location=location,
        replace=replace,
        keep_reserve_names=keep_reserve_names,
    )


def set_playday_location(play_date, location, history_filename=str(DATA_DIR / 'pairings_history.csv')):
    """Set the location of every table of one saved playday.

    The location is resolved before anything is written (a LocationID in an
    ID version); the history file is replaced atomically and other rows keep
    their exact values. Returns the number of updated rows.
    """
    history_path = Path(history_filename)
    adapter = ReferenceAdapter.for_data_file(history_path)
    stored_location = adapter.location_id(location)
    with history_path.open('r', encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    if 'Location' not in fieldnames:
        raise ValueError("Deze speeldaggeschiedenis heeft geen locatiekolom.")
    updated = 0
    for row in rows:
        if row['Date'] == play_date:
            row['Location'] = stored_location
            updated += 1
    if not updated:
        raise ValueError(f"Geen speeldag gevonden op {play_date}.")
    replace_csv_files({history_path: (fieldnames, rows)})
    return updated
