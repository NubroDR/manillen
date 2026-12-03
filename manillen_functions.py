import csv
import itertools as it
import shutil
from collections import defaultdict
from copy import copy
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import PatternFill

from data_paths import DATA_DIR
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.reference_helpers import is_reserve_reference
from manillen_core.data_helpers import load_pairing_records
from manillen_core.season_helpers import DEFAULT_SEASON, migrate_pairing_history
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
    """Save a table pairing configuration to a history CSV file."""
    if play_date is None:
        play_date = date.today().isoformat()
    elif isinstance(play_date, date):
        play_date = play_date.isoformat()

    history_path = Path(history_filename)
    adapter = reference_adapter or ReferenceAdapter.for_data_file(history_path)
    if history_path.exists() and not adapter.is_versioned:
        migrate_pairing_history(history_path)
    file_exists = history_path.exists()

    fieldnames = ['Date', 'Table', 'Players', 'Season', 'Location']
    if file_exists:
        with history_path.open('r', encoding='utf-8', newline='') as existing:
            fieldnames = list(csv.DictReader(existing).fieldnames or fieldnames)
    with history_path.open('a', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(fieldnames)
        for table_number, group in enumerate(config, start=1):
            values = {
                'Date': play_date,
                'Table': table_number,
                'Players': ' | '.join(adapter.player_id(player) for player in group),
                'Season': season,
                'Location': adapter.location_id(location),
            }
            writer.writerow([values.get(field, '') for field in fieldnames])

    print(f"Saved pairing history to {history_filename} for date {play_date}")


SCOREBLAD_DATE_CELLS = ('C2', 'I2', 'O2', 'U2')
# Each name block is laid out as two vertical team columns:
# left-team-top, left-team-bottom, right-team-top, right-team-bottom
SCOREBLAD_NAME_BLOCKS = [
    ('B10', 'B19', 'E10', 'E19'),
    ('H10', 'H19', 'K10', 'K19'),
    ('N10', 'N19', 'Q10', 'Q19'),
    ('T10', 'T19', 'W10', 'W19'),
]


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
                if table_number < 1 or table_number > 4:
                    raise ValueError(f'Invalid table number {table_number} in history')
                if table_number in pairings_by_table:
                    raise ValueError(f'Duplicate table entry for table {table_number} on {play_date}')
                players = [
                    adapter.player_name(p)
                    for p in row[2].split('|')
                    if p.strip()
                ]
                if len(players) != 4:
                    raise ValueError(
                        f'Expected 4 players for table {table_number} on {play_date}, got {len(players)}'
                    )
                pairings_by_table[table_number] = players
    except FileNotFoundError:
        raise FileNotFoundError(f'History file not found: {history_filename}')

    if not pairings_by_table:
        raise ValueError(f'No pairings found for date {play_date} in {history_filename}')

    return [pairings_by_table[key] for key in sorted(pairings_by_table)]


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
        raise FileNotFoundError(f"Template file not found: {template_path}")

    if not isinstance(pairings, (list, tuple)):
        raise ValueError('pairings must be a list or tuple of table groups')

    table_count = len(pairings)
    if table_count < 1 or table_count > 4:
        raise ValueError('pairings must contain between 1 and 4 tables')

    reserve_substitutions = _get_reserve_substitutions(reserve1, reserve2, reserve3)

    default_output_dir = template_path.parent / 'Scorebladen'
    output_dir = Path(output_dir) if output_dir else default_output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    output_filename = f"scorebladen{play_date.strftime('%Y%m%d')}.xlsx"
    output_path = output_dir / output_filename
    shutil.copy(template_path, output_path)

    wb = load_workbook(output_path)

    for table_index in range(4):
        sheet_name = f'Tafel {table_index + 1}'
        if sheet_name not in wb.sheetnames:
            raise ValueError(f"Expected sheet '{sheet_name}' in template")
        ws = wb[sheet_name]
        _clear_scoreblad_sheet(ws)

        if table_index >= table_count:
            continue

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


def make_groups_greedy(pool, group_size, csv_filename, max_configs=20, history_filename=None):
    """Propose table divisions for ``pool`` (players plus reserve labels).

    Uses the local search in ``manillen_core.table_allocation`` on the partner
    counts in ``csv_filename``; with ``history_filename`` the reserve tables
    rotate fairly. Returns ``[(score, tables), ...]`` best first, where
    ``score`` is the highest number of earlier games together of any two
    table-mates. (The name is kept for compatibility; the search is no longer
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
        reserve_load = reserve_load_from_history(
            load_pairing_records(history_filename, adapter)
        )
    results = allocate_tables(pool, pair_counts, reserve_load, max_configs=max_configs)
    return [(goal[0], [tuple(table) for table in tables]) for goal, tables in results]


def update_pairs_in_csv(
    config,
    csv_filename,
    history_filename=None,
    play_date=None,
    season=DEFAULT_SEASON,
    location="",
):
    """
    Update CSV with pairs from the chosen configuration.
    Each group of 4 players generates 6 pairs.
    Skips pairs that include Reserve players.
    Optionally writes the chosen configuration to a history file.
    """
    # Load existing counts
    pair_counts = load_pair_counts(csv_filename)
    adapter = ReferenceAdapter.for_data_file(
        history_filename or csv_filename
    )
    
    # Resolve the location before anything is written: an unknown location
    # must not leave raised partner counts without a saved playday.
    adapter.location_id(location)

    # Add pairs from chosen configuration (excluding Reserve players)
    pairs_added = 0
    for group in config:
        for pair in it.combinations(sorted(group), 2):
            # Skip pairs with Reserve players
            if any(is_reserve_reference(player) for player in pair):
                continue

            pair_key = tuple(sorted(
                adapter.player_name(adapter.player_id(player))
                for player in pair
            ))
            pair_counts[pair_key] += 1
            pairs_added += 1
    
    # Write back to CSV
    stored_pair_counts = {
        tuple(sorted(adapter.player_id(player) for player in pair)): count
        for pair, count in pair_counts.items()
    }
    with open(csv_filename, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Player1', 'Player2', 'Count'])  # Header
        for (p1, p2), count in sorted(stored_pair_counts.items()):
            writer.writerow([p1, p2, count])

    if history_filename:
        save_pairings_history(
            config,
            play_date=play_date,
            history_filename=history_filename,
            season=season,
            location=location,
            reference_adapter=adapter,
        )

    print(f"Updated {csv_filename} with {pairs_added} pairs (Reserve pairs excluded)")


def delete_pairings_by_date(play_date, csv_filename=str(DATA_DIR / 'pairings.csv'), history_filename=str(DATA_DIR / 'pairings_history.csv')):
    """Delete pairings for a given play date from history and decrement counts."""
    adapter = ReferenceAdapter.for_data_file(history_filename)
    history_rows = []
    removed_rows = []

    try:
        with open(history_filename, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                print(f"No history found in {history_filename}.")
                return []
            for row in reader:
                if len(row) < 3:
                    continue
                row_date = row[0].strip()
                if row_date == play_date:
                    removed_rows.append([row_date, row[1].strip(), row[2].strip()])
                else:
                    history_rows.append(row)
    except FileNotFoundError:
        print(f"Warning: History file '{history_filename}' not found.")
        return []

    if not removed_rows:
        print(f"No pairings found for date {play_date} in {history_filename}.")
        return []

    # Load current pair counts and decrement for removed tables
    pair_counts = load_pair_counts(csv_filename)
    for _, _, players in removed_rows:
        participants = [
            adapter.player_name(p.strip())
            for p in players.split('|')
            if p.strip()
        ]
        for pair in it.combinations(participants, 2):
            # Skip pairs with Reserve players, same as when adding pairs
            if any(is_reserve_reference(player) for player in pair):
                continue
            pair_key = tuple(sorted(pair))
            current_count = pair_counts.get(pair_key, 0)
            pair_counts[pair_key] = max(0, current_count - 1)

    # Write updated pair counts back to CSV using the active storage references.
    stored_pair_counts = {
        tuple(sorted(adapter.player_id(player) for player in pair)): count
        for pair, count in pair_counts.items()
    }
    with open(csv_filename, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Player1', 'Player2', 'Count'])
        for (p1, p2), count in sorted(stored_pair_counts.items()):
            writer.writerow([p1, p2, count])

    # Write updated history file without removed date entries
    with open(history_filename, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(history_rows)

    print(f"Deleted pairings for date {play_date} from {history_filename} and updated {csv_filename}.")
    return removed_rows

def set_playday_location(play_date, location, history_filename=str(DATA_DIR / 'pairings_history.csv')):
    """Set the location of every table of one saved playday.

    The location is resolved before anything is written (a LocationID in an
    ID version); the history file is replaced atomically and other rows keep
    their exact values. Returns the number of updated rows.
    """
    import os
    import tempfile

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
    handle, temp_name = tempfile.mkstemp(prefix='.pairings_history.', suffix='.tmp', dir=history_path.parent)
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp_name, history_path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return updated
