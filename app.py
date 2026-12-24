import html
import json
import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pathlib import Path

from shiny import App, Inputs, Outputs, Session, reactive, render, ui

from data_paths import DATA_DIR, active_data_dir, data_path
from manillen_core.data_problems import REPAIRABLE, dutch_error, explain_data_problem
from manillen_core.playday_admin import (
    carry_over_reserves,
    delete_playday,
    describe_existing_playday,
    playday_summary,
)
from manillen_functions import (
    create_player_pool,
    set_playday_location,
    fill_scorebladen_from_history,
    load_pair_counts,
    make_groups_greedy,
    scoreblad_file_for_date,
    update_pairs_in_csv,
)
from score_functions import (
    compute_standings,
    get_matchups_for_table,
    load_scores,
    save_game_scores,
)
from manillen_core.admin_helpers import (
    fetch_live_build_id,
    focus_playday,
    long_date_label,
    public_site_url,
    publication_state,
    publication_text,
    configuration_label,
    script_json,
)
from manillen_core.data_helpers import (
    load_pairing_history,
    load_pairing_locations,
    load_pairing_records,
    load_reserve_assignments,
)
from manillen_core import registry_admin
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.reference_helpers import is_reserve_reference
from manillen_core.reserve_placement import PlacementError, load_placement
from manillen_core.safe_write import DataWriteError
from manillen_core.season_helpers import (
    append_season_and_close_current,
    compute_tool_awards,
    ensure_season_data,
    get_active_season,
    load_legacy_seasons,
    load_seasons,
    next_season_values,
    reopen_season,
    SeasonError,
)
from reserve_assignments import (
    get_reserve_assignments,
    required_reserve_count,
    reserve_name_matches_pool,
    resolve_reserve_name,
    save_reserve_assignments,
)
from generate_static_snapshot import snapshot_build_id
from github_publish import GitHubPublishError, trigger_mirror_workflow


BASE_DIR = Path(__file__).resolve().parent
SCOREBLAD_TEMPLATE = DATA_DIR / "Scorebladen.xlsx"
SCOREBLAD_OUTPUT_DIR = DATA_DIR / "Scorebladen"
LEGACY_SEASONS_FILE = DATA_DIR / "seasons_history.csv"
LEGACY_PLAYDAYS_FILE = DATA_DIR / "seasons_playdays_legacy.csv"
# Safe mode (review R-08): invalid data must not stop the container. The app
# then serves only a Dutch maintenance page and offers no write actions.
STARTUP_PROBLEM = None
try:
    ACTIVE_DATA_DIR = active_data_dir(DATA_DIR)
    REFERENCE_ADAPTER = ReferenceAdapter(DATA_DIR)
    CSV_PAIRINGS = data_path("pairings.csv", DATA_DIR)
    HISTORY_FILE = data_path("pairings_history.csv", DATA_DIR)
    SCORES_FILE = data_path("scores_history.csv", DATA_DIR)
    SEASONS_FILE = data_path("seasons.csv", DATA_DIR)
    RESERVE_ASSIGNMENTS_FILE = data_path("reserve_assignments.csv", DATA_DIR)
    if ACTIVE_DATA_DIR == DATA_DIR:
        ensure_season_data(DATA_DIR)
except (RuntimeError, OSError, ValueError) as error:
    STARTUP_PROBLEM = error
    ACTIVE_DATA_DIR = REFERENCE_ADAPTER = None
    CSV_PAIRINGS = HISTORY_FILE = SCORES_FILE = SEASONS_FILE = RESERVE_ASSIGNMENTS_FILE = None
APP_CSS = (BASE_DIR / "www" / "manillen.css").read_text(encoding="utf-8")
SCORE_ENTRY_JS = (BASE_DIR / "www" / "score_entry.js").read_text(encoding="utf-8")
ADMIN_SHELL_JS = (BASE_DIR / "www" / "admin_shell.js").read_text(encoding="utf-8")
# Runs in <head> before the first paint (the public site has the same script in
# site/index.html), so a stored dark theme does not flash light first.
# Bootstrap follows via data-bs-theme.
THEME_BOOT_JS = (
    "try{if(localStorage.getItem('manillen-theme')==='dark'){"
    "document.documentElement.dataset.theme='dark';"
    "document.documentElement.setAttribute('data-bs-theme','dark');}}catch(e){}"
)
PUBLIC_SITE_URL = public_site_url()

# Tab values: stable ids for navigation, independent of the visible labels.
TAB_TODAY = "vandaag"
TAB_DAY = "speeldag"
TAB_SHEETS = "scorebladen"
TAB_SCORES = "scores"
TAB_ADMIN = "beheer"
TABS = (TAB_TODAY, TAB_DAY, TAB_SHEETS, TAB_SCORES, TAB_ADMIN)


def _today():
    """Today's date in Belgium; the NAS container may run in UTC."""
    try:
        return datetime.now(ZoneInfo("Europe/Brussels")).date()
    except ZoneInfoNotFoundError:
        return date.today()


def _history_dates(season=None):
    return sorted(
        {
            row["Date"]
            for row in load_pairing_records(HISTORY_FILE, REFERENCE_ADAPTER)
            if season is None or row["Season"] == season
        },
        reverse=True,
    )


def _location_choices():
    if REFERENCE_ADAPTER.is_versioned:
        # With an ID version the registry is the source: active locations only.
        names = [row["name"] for row in registry_admin.list_locations(DATA_DIR) if row["active"]]
        return {name: name for name in names}
    locations = {
        row["Location"]
        for row in load_pairing_records(HISTORY_FILE, REFERENCE_ADAPTER)
        if row["Location"]
    }
    for season in load_legacy_seasons(
        LEGACY_SEASONS_FILE, LEGACY_PLAYDAYS_FILE
    ):
        locations.update(
            location
            for row in season["Playdays"]
            if (location := row.get("Location", "").strip())
        )
    return {location: location for location in sorted(locations, key=str.casefold)}


def _read_history():
    return {
        play_date: [(str(table), players) for table, players in tables]
        for play_date, tables in load_pairing_history(
            HISTORY_FILE, REFERENCE_ADAPTER
        ).items()
    }


def _history_for_season(season=None):
    grouped = {}
    for row in load_pairing_records(HISTORY_FILE, REFERENCE_ADAPTER):
        if season is not None and row["Season"] != season:
            continue
        grouped.setdefault(row["Date"], []).append(
            (str(row["Table"]), row["Players"])
        )
    return {
        play_date: sorted(tables, key=lambda item: int(item[0]))
        for play_date, tables in grouped.items()
    }


def _date_choices(dates=None):
    """Select choices for playdays: ISO date as value, with the location."""
    dates = _history_dates() if dates is None else dates
    locations = load_pairing_locations(HISTORY_FILE, REFERENCE_ADAPTER)
    return {
        play_date: (
            f"{play_date} · {locations[play_date]}"
            if locations.get(play_date) else play_date
        )
        for play_date in dates
    }


def _season_choices(rows=None):
    rows = load_seasons(SEASONS_FILE) if rows is None else rows
    return {
        row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
        for row in rows
    }


def _closed_season_choices(rows=None):
    rows = load_seasons(SEASONS_FILE) if rows is None else rows
    return {
        row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
        for row in rows
        if row["Status"] == "afgesloten"
    } or {"": "Geen afgesloten seizoenen"}


def _score_progress(play_date, tables=None):
    """(complete tables, all tables) of a playday, from the saved scores."""
    tables = _read_history().get(play_date, []) if tables is None else tables
    saved = {
        (row["Table"], row["Game"])
        for row in load_scores(str(SCORES_FILE), play_date)
        if row.get("Team1Score") is not None and row.get("Team2Score") is not None
    }
    complete = sum(
        all(
            (int(table), game) in saved
            for game in range(1, len(get_matchups_for_table(table_players)) + 1)
        )
        for table, table_players in tables
    )
    return complete, len(tables)


def _scored_dates():
    """Dates with at least one saved game: their tables can no longer change."""
    return {row["Date"] for row in load_scores(str(SCORES_FILE))}


def _playday_players(play_date):
    """The players at the tables of a saved playday, without the reserve slots."""
    return sorted(
        (
            player
            for _, table in _read_history().get(play_date, [])
            for player in table
            if not is_reserve_reference(player)
        ),
        key=str.casefold,
    )


def _change_players_button(play_date, label="Spelers"):
    return ui.tags.button(
        label,
        type="button",
        class_="btn secondary-button",
        aria_label=f"{label}: speeldag {play_date} wijzigen",
        onclick=_js_input("change_playday", play_date),
    )


def _js_input(name, value):
    """onclick code that sends ``value`` to the Shiny input ``name`` as an event.

    Plain buttons keep working when an output re-renders them, unlike action
    buttons whose click count would reset. The value is JSON-encoded and
    htmltools escapes the attribute, so a stored name is passed safely.
    """
    return (
        f"window.Shiny && window.Shiny.setInputValue("
        f"{json.dumps(name)}, {json.dumps(value)}, {{priority: 'event'}})"
    )


def _goto_button(label, tab, play_date=None, class_="secondary-button"):
    return ui.tags.button(
        label,
        type="button",
        class_=f"btn {class_}",
        onclick=_js_input("goto", {"tab": tab, "date": play_date or ""}),
    )


def _location_options():
    """Selectize options for a location field: choose or type, in Dutch.

    Review R-11: a clear button empties the field so a new location can be
    typed; selectize blocks typing while a location is chosen.
    """
    return {
        "placeholder": "Kies of typ een locatie...",
        "create": True,
        "allowEmptyOption": True,
        # The Dutch "Nieuwe locatie: ..." line is set in www/admin_shell.js.
        "plugins": {"clear_button": {"title": "Locatie wissen"}},
    }


def _dutch_date_input(input_id, label, **kwargs):
    """A date field with a Dutch calendar, Monday first and a Dutch tooltip."""
    field = ui.input_date(input_id, label, language="nl", weekstart=1, **kwargs)

    def retitle(tag):
        for child in getattr(tag, "children", []):
            if getattr(child, "name", None) == "input":
                child.attrs["title"] = "Datum als jjjj-mm-dd"
            retitle(child)

    retitle(field)
    return field


def _publication_view(state):
    text, live = publication_text(state)
    return ui.div(
        ui.p(text, class_="publication-text" + (" is-live" if live else "")),
        ui.div(
            ui.tags.button(
                "Publiceren",
                type="button",
                class_="btn btn-primary",
                onclick=_js_input("admin_action", "publish"),
            ),
            ui.tags.button(
                "Opnieuw controleren",
                type="button",
                class_="btn secondary-button",
                onclick=_js_input("admin_action", "check"),
            ),
            ui.tags.a(
                "Publieke site ↗",
                href=PUBLIC_SITE_URL,
                target="_blank",
                rel="noopener",
                class_="public-site-link",
            ) if PUBLIC_SITE_URL else None,
            class_="action-row",
        ),
        class_="publication-status",
        aria_live="polite",
    )


def _today_step(number, title, detail, done, actions=None):
    return ui.tags.li(
        ui.span("✓" if done else str(number), class_="today-step-marker", aria_hidden="true"),
        ui.div(
            ui.h2(title),
            ui.p(detail, class_="today-step-detail"),
            ui.span("Klaar" if done else "Nog te doen", class_="visually-hidden"),
            actions,
            class_="today-step-body",
        ),
        class_="today-step" + (" is-done" if done else ""),
    )


def _today_view(today, publication):
    """Start screen: the steps of today's (or the nearest) playday."""
    dates = _history_dates()
    focus, kind = focus_playday(dates, today)
    if focus is None:
        return ui.div(
            ui.h1("Vandaag"),
            ui.p("Nog geen speeldagen.", class_="empty-state"),
            _goto_button("Speeldag opmaken", TAB_DAY, class_="btn-primary"),
            class_="today-view",
        )
    location = load_pairing_locations(HISTORY_FILE, REFERENCE_ADAPTER).get(focus, "")
    tables = _read_history().get(focus, [])
    sheet = _scoreblad_file_for_date(focus)
    reserves_needed = required_reserve_count(focus, str(HISTORY_FILE))
    reserves_named = sum(
        1 for name in get_reserve_assignments(focus, RESERVE_ASSIGNMENTS_FILE).values()
        if str(name).strip()
    )
    complete, total = _score_progress(focus, tables)
    sheet_detail = f"Gemaakt: {sheet.name}." if sheet else "Nog niet gemaakt."
    if reserves_needed:
        sheet_detail += (
            f" Reservenamen: {min(reserves_named, reserves_needed)} van "
            f"{reserves_needed} ingevuld."
        )
    publication_detail, published = publication_text(publication)
    table_label = "tafel" if len(tables) == 1 else "tafels"
    steps = [
        _today_step(
            1, "Indeling bewaard",
            f"{len(tables)} {table_label}" + (f" · {location}" if location else ""),
            True,
            None if focus in _scored_dates() else ui.div(
                _change_players_button(focus, "Spelers wijzigen"), class_="action-row",
            ),
        ),
        _today_step(
            2, "Scorebladen", sheet_detail, sheet is not None,
            ui.div(_goto_button("Naar scorebladen", TAB_SHEETS, focus), class_="action-row"),
        ),
        _today_step(
            3, "Scores", f"{complete} van {total} {table_label} volledig ingevuld.",
            total > 0 and complete == total,
            ui.div(_goto_button("Scores invoeren", TAB_SCORES, focus, "btn-primary"), class_="action-row"),
        ),
        _today_step(
            4, "Gepubliceerd", publication_detail, published,
            None if published else ui.div(
                ui.tags.button(
                    "Publiceren", type="button", class_="btn btn-primary",
                    onclick=_js_input("admin_action", "publish"),
                ),
                ui.tags.button(
                    "Opnieuw controleren", type="button", class_="btn secondary-button",
                    onclick=_js_input("admin_action", "check"),
                ),
                class_="action-row",
            ),
        ),
    ]
    heading = {
        "today": "Vandaag",
        "next": "Volgende speeldag",
        "last": "Laatste speeldag",
    }[kind]
    notice = None
    if kind != "today":
        notice = ui.div(
            ui.p("Er is vandaag geen speeldag gepland."),
            _goto_button("Speeldag opmaken", TAB_DAY),
            class_="today-notice",
        )
    return ui.div(
        notice,
        ui.div(
            ui.p(heading, class_="eyebrow"),
            ui.h1(long_date_label(focus)),
            class_="today-heading",
        ),
        ui.tags.ol(*steps, class_="today-steps"),
        class_="today-view",
    )


def _admin_playdays(season=None):
    """Compact playday list for Beheer: scores shortcut and delete."""
    history = _history_for_season(season)
    if not history:
        return ui.div("Geen speeldagen in dit seizoen.", class_="empty-state")
    locations = load_pairing_locations(HISTORY_FILE, REFERENCE_ADAPTER)
    today = _today().isoformat()
    scored = _scored_dates()
    rows = []
    for play_date in sorted(history, reverse=True):
        tables = history[play_date]
        complete, total = _score_progress(play_date, tables)
        location = locations.get(play_date, "")
        details = [f"{total} {'tafel' if total == 1 else 'tafels'}", f"scores {complete}/{total}"]
        if play_date > today:
            details.insert(0, "gepland")
        rows.append(ui.tags.li(
            ui.div(
                ui.strong(play_date),
                ui.span(location, class_="playday-location") if location else None,
                ui.span(" · ".join(details), class_="playday-meta"),
                class_="playday-info",
            ),
            ui.div(
                _goto_button("Scores", TAB_SCORES, play_date),
                None if play_date in scored else _change_players_button(play_date),
                ui.tags.button(
                    "Locatie",
                    type="button",
                    class_="btn secondary-button",
                    aria_label=f"Locatie van speeldag {play_date} wijzigen",
                    onclick=_js_input("edit_playday_location", play_date),
                ),
                ui.tags.button(
                    "Verwijder",
                    type="button",
                    class_="btn danger-button",
                    aria_label=f"Verwijder speeldag {play_date}",
                    onclick=_js_input("delete_playday", play_date),
                ),
                class_="playday-actions",
            ),
            class_="playday-row",
        ))
    return ui.tags.ul(*rows, class_="admin-list")


def _admin_seasons():
    rows = load_seasons(SEASONS_FILE)
    if not rows:
        return ui.div("Nog geen seizoenen.", class_="empty-state")

    def number(row):
        try:
            return int(row["SeasonNumber"])
        except (TypeError, ValueError):
            return 0

    items = []
    for row in sorted(rows, key=number, reverse=True):
        count = len(_history_dates(row["Season"]))
        active = row["Status"] != "afgesloten"
        items.append(ui.tags.li(
            ui.div(
                ui.strong(f"S{row['SeasonNumber']} · {row['Season']}"),
                ui.span(
                    f"{count} {'speeldag' if count == 1 else 'speeldagen'}",
                    class_="playday-meta",
                ),
                class_="playday-info",
            ),
            ui.span(
                "actief" if active else "afgesloten",
                class_="season-badge" + (" is-active" if active else ""),
            ),
            class_="season-row",
        ))
    return ui.tags.ul(*items, class_="admin-list")


def _score_input_id(table, game, team):
    return f"score_t{table}_g{game}_{team}"


def _scoreblad_file_for_date(play_date, generated=None):
    """The sheet of ``play_date``; ``generated`` is the ``(date, path)`` made now."""
    found = scoreblad_file_for_date(play_date, SCOREBLAD_OUTPUT_DIR, generated)
    return Path(found) if found else None


def _score_entry_tables(play_date):
    history = _read_history().get(play_date, [])
    reserve_names = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
    existing = {
        (row["Table"], row["Game"]): row
        for row in load_scores(str(SCORES_FILE), play_date)
    }
    if not history:
        return ui.div("Geen tafels gevonden voor deze speeldag.", class_="empty-state")

    sections = []
    chips = []
    complete_tables = 0
    for table_text, table_players in history:
        table = int(table_text)
        games = []
        saved_games = 0
        for game, (team1, team2) in enumerate(get_matchups_for_table(table_players), start=1):
            row = existing.get((table, game), {})
            if row.get("Team1Score") is not None and row.get("Team2Score") is not None:
                saved_games += 1
            sides = []
            for team_key, team in (("team1", team1), ("team2", team2)):
                names = " + ".join(resolve_reserve_name(player, reserve_names) for player in team)
                sides.append(_score_input(
                    _score_input_id(table, game, team_key), names, row.get(f"{team_key.title()}Score")
                ))
            games.append(
                ui.div(
                    ui.div(f"Spel {game}", class_="score-game-title"),
                    *sides,
                    ui.div(class_="score-game-message", aria_live="polite"),
                    class_="score-game",
                    data_game=str(game),
                )
            )
        is_complete = saved_games == len(games)
        complete_tables += is_complete
        status = f"{saved_games}/{len(games)}"
        chips.append(ui.tags.a(
            f"Tafel {table} · {status}",
            href=f"#score-table-{table}",
            class_="score-table-chip" + (" is-complete" if is_complete else ""),
            data_table=str(table),
        ))
        sections.append(ui.div(
            ui.div(
                ui.h2(f"Tafel {table}"),
                ui.span(f"Opgeslagen {status}", class_="score-table-status" + (" is-complete" if is_complete else "")),
                ui.span("Niet opgeslagen", class_="score-table-dirty", hidden=True),
                class_="score-table-header",
            ),
            ui.div(*games, class_="score-games"),
            class_="score-table-card",
            id=f"score-table-{table}",
            data_table=str(table),
        ))
    summary = ui.div(
        ui.p(
            f"{complete_tables} van {len(sections)} tafels volledig opgeslagen.",
            class_="score-progress",
        ),
        ui.tags.nav(*chips, class_="score-table-chips", aria_label="Tafels"),
        ui.p(
            "Niet-opgeslagen scores van dit toestel zijn teruggezet. Vergeet niet op te slaan.",
            class_="status score-draft-notice",
            hidden=True,
        ),
        # Review R-09: a draft whose saved value changed meanwhile is not put
        # back silently; www/score_entry.js fills this and offers the choice.
        ui.div(
            ui.p(class_="score-draft-conflict-text"),
            ui.tags.ul(class_="score-draft-conflict-list"),
            ui.div(
                ui.tags.button(
                    "Opgeslagen scores houden", type="button",
                    class_="btn btn-primary", data_draft_choice="saved",
                ),
                ui.tags.button(
                    "Mijn waarden terugzetten", type="button",
                    class_="btn secondary-button", data_draft_choice="mine",
                ),
                class_="action-row",
            ),
            class_="status score-warning score-draft-conflict",
            role="alert",
            hidden=True,
        ),
        class_="score-summary",
    )
    return ui.div(summary, ui.div(*sections, class_="score-tables"), class_="score-entry")


def _score_input(input_id, names, value):
    """A large numeric score field with the team names as its label.

    A plain ``input[type=number]`` is bound by Shiny's number input binding;
    ``inputmode`` gives phones the numeric keypad.
    """
    attributes = {
        "id": input_id,
        "type": "number",
        "class_": "form-control score-input",
        "inputmode": "numeric",
        "pattern": "[0-9]*",
        "min": "0",
        "step": "1",
        "enterkeyhint": "next",
        "autocomplete": "off",
    }
    if value is not None:
        attributes["value"] = str(value)
    return ui.div(
        ui.tags.label(names, for_=input_id, class_="score-team"),
        ui.tags.input(**attributes),
        class_="score-side",
    )


def _player_name(name, reserve=False):
    safe_name = html.escape(str(name))
    reserve_class = " reserve" if reserve or is_reserve_reference(name) else ""
    return ui.HTML(f'<div class="player-chip{reserve_class}">{safe_name}</div>')


def player_selector(player_names, selected=None):
        """Render the client-side typeahead selector for the new-day workflow."""
        selected = selected if selected is not None else []
        # Escaped JSON: a stored name cannot end this script (review R-14).
        player_data = script_json(list(player_names))
        selected_data = script_json(list(selected))
        script = f"""
        (() => {{
            const allPlayers = {player_data};
            const initialSelected = {selected_data};
            const init = () => {{
                const root = document.getElementById('player-selector');
                if (!root || root.dataset.ready === 'true') return;
                root.dataset.ready = 'true';
                const search = root.querySelector('#player-search');
                const suggestions = root.querySelector('#player-suggestions');
                const chips = root.querySelector('#selected-player-chips');
                const count = root.querySelector('#selected-player-count');
                const selected = new Set(initialSelected);
                const publish = () => window.Shiny.setInputValue('selected_players', [...selected], {{priority:'event'}});
                const showSuggestions = () => {{ suggestions.hidden = false; }};
                const hideSuggestions = () => {{ suggestions.hidden = true; }};
                const add = (name) => {{ selected.add(name); search.value = ''; render(); publish(); search.focus(); showSuggestions(); }};
                const render = () => {{
                    const query = search.value.trim().toLocaleLowerCase();
                    const matches = allPlayers.filter((name) => !selected.has(name) && name.toLocaleLowerCase().includes(query));
                    suggestions.innerHTML = '';
                    if (matches.length === 0) {{
                        suggestions.innerHTML = `<div class="suggestion-empty">${{query ? 'Geen speler gevonden' : 'Alle spelers zijn toegevoegd'}}</div>`;
                    }} else {{
                        matches.forEach((name) => {{
                            const option = document.createElement('button'); option.type = 'button'; option.className = 'player-suggestion'; option.textContent = name;
                            option.addEventListener('click', () => add(name)); suggestions.appendChild(option);
                        }});
                    }}
                    chips.innerHTML = '';
                    [...selected].forEach((name) => {{
                        const chip = document.createElement('span'); chip.className = 'selection-chip';
                        const label = document.createElement('span'); label.textContent = name;
                        const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = '×'; remove.setAttribute('aria-label', `Verwijder ${{name}}`);
                        remove.addEventListener('click', () => {{ selected.delete(name); render(); publish(); search.focus(); showSuggestions(); }});
                        chip.append(label, remove); chips.appendChild(chip);
                    }});
                    const amount = selected.size; const remainder = amount % 4;
                    count.textContent = `${{amount}} speler${{amount === 1 ? '' : 's'}} geselecteerd` + (remainder ? ` · ${{4 - remainder}} ${{4 - remainder === 1 ? 'reserve' : 'reserves'}} nodig` : ' · deelbaar door 4');
                }};
                search.addEventListener('input', () => {{ showSuggestions(); render(); }});
                search.addEventListener('focus', () => {{ showSuggestions(); render(); }});
                search.addEventListener('blur', () => window.setTimeout(hideSuggestions, 150));
                suggestions.addEventListener('mousedown', (event) => event.preventDefault());
                search.addEventListener('keydown', (event) => {{
                    if (event.key !== 'Enter') return; event.preventDefault();
                    const query = search.value.trim().toLocaleLowerCase();
                    const matches = allPlayers.filter((name) => !selected.has(name) && name.toLocaleLowerCase().includes(query));
                    const exact = matches.find((name) => name.toLocaleLowerCase() === query);
                    if (exact || matches.length === 1) add(exact || matches[0]);
                }});
                root.querySelector('#clear-players').addEventListener('click', () => {{ selected.clear(); render(); publish(); search.focus(); showSuggestions(); }});
                render(); publish(); hideSuggestions();
            }};
            const start = () => {{
                if (!window.Shiny || typeof window.Shiny.setInputValue !== 'function') {{
                    window.setTimeout(start, 50);
                    return;
                }}
                init();
            }};
            if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
        }})();
        """
        return ui.div(
                ui.tags.label("Spelers", for_="player-search"),
                ui.tags.input(id="player-search", type="text", placeholder="Speler toevoegen…", autocomplete="off"),
                ui.div(id="player-suggestions", class_="player-suggestions", role="listbox", hidden=True),
                ui.div(id="selected-player-chips", class_="selected-player-chips"),
                ui.div(
                        ui.span(id="selected-player-count"),
                        ui.tags.button("Alles wissen", id="clear-players", type="button", class_="clear-players"),
                        class_="selector-footer",
                ),
                ui.tags.script(script), id="player-selector", class_="player-selector"
        )


def _join_names(names):
    names = list(names)
    return " en ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _placement_list(reserves):
    """Per reserve the table, the table-mates and who they already sat with."""
    return ui.tags.ul(*[
        ui.tags.li(
            ui.strong(row["name"]),
            f" aan tafel {row['table']} met {_join_names(row['mates'])}",
            ui.span(
                "Eerder samen: "
                + ", ".join(f"{name} ({count}×)" for name, count in row["met"].items())
                if row["met"] else "Zat nog met niemand van hen samen",
                class_="placement-met" + (" has-met" if row["met"] else ""),
            ),
        )
        for row in reserves
    ], class_="placement-list")


def _swap_text(moves):
    return " ".join(
        f"{move['name']} gaat van tafel {move['from']} naar tafel {move['to']}."
        for move in moves
    )


def _table_cards(config, score=None, title="Indeling"):
    cards = []
    for number, table in enumerate(config, start=1):
        cards.append(
            ui.div(
                ui.div(f"Tafel {number}", class_="table-title"),
                ui.div(*[_player_name(player) for player in table], class_="player-grid"),
                class_="table-card",
            )
        )
    heading = ui.div(f"Score {score}" if score is not None else title, class_="score-label")
    return ui.div(heading, ui.div(*cards, class_="tables-grid"), class_="configuration")


players = sorted(REFERENCE_ADAPTER.player_pool(), key=str.casefold) if REFERENCE_ADAPTER else []


def _error_message(error):
    """Dutch text for an error; registry errors are already written for people."""
    if isinstance(error, (registry_admin.RegistryError, SeasonError)):
        return str(error)
    return dutch_error(error)


def _refresh_references():
    """Reload names after a player or location change in Beheer."""
    global REFERENCE_ADAPTER, players
    REFERENCE_ADAPTER = ReferenceAdapter(DATA_DIR)
    players = sorted(REFERENCE_ADAPTER.player_pool(), key=str.casefold)


def _selectable_players():
    """Pool players for the Speeldag selector, all preselected.

    Active players outside the pool are reserves: they are offered in the
    reserve fields of Scorebladen, not here.
    """
    return list(players), players


def _reserve_candidates():
    """Active players outside the pool: the choices of a reserve field."""
    if not REFERENCE_ADAPTER:
        return []
    pool = {name.casefold() for name in players}
    return sorted(
        (name for name in REFERENCE_ADAPTER.active_players() if name.casefold() not in pool),
        key=str.casefold,
    )


def _reserve_options():
    """Selectize options for a reserve field: choose a reserve or type a name."""
    return {
        "placeholder": "Optioneel: kies of typ een naam...",
        "create": True,
        "plugins": {"clear_button": {"title": "Naam wissen"}},
    }


def _reserve_choices(current=""):
    """Choices for a reserve field; a saved name outside the list stays shown."""
    names = _reserve_candidates()
    current = (current or "").strip()
    if current and current not in names:
        names = [current, *names]
    return {"": "", **{name: name for name in names}}


PLAYER_STATUS_LABELS = {
    "pool": "In de pool",
    "active": "Actief, niet in de pool",
    "inactive": "Inactief",
}


def _player_status(row):
    if not row["active"]:
        return "inactive"
    return "pool" if row["pool"] else "active"


def _edit_button(input_name, reference_id, name):
    return ui.tags.button(
        "Wijzig",
        type="button",
        class_="btn secondary-button",
        aria_label=f"Wijzig {name}",
        onclick=_js_input(input_name, reference_id),
    )


def _admin_players():
    if not registry_admin.is_available(DATA_DIR):
        return ui.div(
            "Spelersbeheer werkt pas met een actieve ID-versie van de gegevens.",
            class_="empty-state",
        )
    rows = registry_admin.list_players(DATA_DIR)
    order = {"pool": 0, "active": 1, "inactive": 2}
    items = []
    for row in sorted(rows, key=lambda row: (order[_player_status(row)], row["name"].casefold())):
        status = _player_status(row)
        items.append(ui.tags.li(
            ui.div(
                ui.strong(row["name"]),
                ui.span(PLAYER_STATUS_LABELS[status], class_="playday-meta"),
                class_="playday-info",
            ),
            _edit_button("edit_player", row["id"], row["name"]),
            class_="registry-row" + (" is-inactive" if status == "inactive" else ""),
        ))
    pool = sum(1 for row in rows if row["pool"] and row["active"])
    return ui.div(
        ui.p(f"{pool} spelers in de pool, {len(rows)} in totaal.", class_="playday-meta"),
        ui.tags.ul(*items, class_="admin-list"),
    )


ALIAS_SOURCE_LABELS = {
    "beheer": "toegevoegd in Beheer",
    "rename": "vroegere naam",
}


def _alias_list(player_id):
    """The other spellings of a player, inside the player dialog (Fase 3)."""
    aliases = registry_admin.list_player_aliases(DATA_DIR).get(player_id, [])
    if not aliases:
        return ui.p("Nog geen andere schrijfwijzen.", class_="playday-meta")
    items = []
    for item in aliases:
        actions = []
        if item["removable"]:
            actions.append(ui.tags.button(
                "Verwijder",
                type="button",
                class_="btn danger-button",
                aria_label=f"Verwijder {item['alias']}",
                onclick=_js_input("remove_alias", item["alias"]),
            ))
        items.append(ui.tags.li(
            ui.div(
                ui.strong(item["alias"]),
                ui.span(
                    ALIAS_SOURCE_LABELS.get(item["source"], "uit de oude gegevens"),
                    class_="playday-meta",
                ),
                class_="playday-info",
            ),
            *actions,
            class_="registry-row",
        ))
    return ui.tags.ul(*items, class_="alias-list")


def _admin_locations():
    if not registry_admin.is_available(DATA_DIR):
        return ui.div(
            "Locatiebeheer werkt pas met een actieve ID-versie van de gegevens.",
            class_="empty-state",
        )
    rows = registry_admin.list_locations(DATA_DIR)
    items = [
        ui.tags.li(
            ui.div(
                ui.strong(row["name"]),
                ui.span("Actief" if row["active"] else "Inactief (niet kiesbaar)", class_="playday-meta"),
                class_="playday-info",
            ),
            _edit_button("edit_location", row["id"], row["name"]),
            class_="registry-row" + ("" if row["active"] else " is-inactive"),
        )
        for row in sorted(rows, key=lambda row: (not row["active"], row["name"].casefold()))
    ]
    return ui.tags.ul(*items, class_="admin-list") if items else ui.div("Nog geen locaties.", class_="empty-state")


def app_ui(request):
    """The page, built per visit so playdays and seasons are always current."""
    seasons = load_seasons(SEASONS_FILE)
    active_season = get_active_season(SEASONS_FILE)
    season_choices = _season_choices(seasons)
    dates = _history_dates()
    date_choices = _date_choices(dates) or {"": "Nog geen speeldagen"}
    focus, _ = focus_playday(dates, _today().isoformat())
    return ui.page_fluid(
        ui.tags.head(
            ui.tags.meta(name="viewport", content="width=device-width, initial-scale=1, viewport-fit=cover"),
            ui.tags.meta(name="theme-color", content="#f4f1ea"),
            ui.tags.title("Manillen | Beheer"),
            ui.tags.link(rel="icon", href="favicon.ico", type="image/x-icon"),
            ui.tags.script(THEME_BOOT_JS),
            ui.tags.style(APP_CSS)
        ),
        ui.tags.header(
            ui.tags.a(
                ui.span("M", class_="brand-mark", aria_hidden="true"),
                ui.span("MANILLEN"),
                ui.span("BEHEER", class_="brand-tag"),
                ui.span(", startscherm", class_="visually-hidden"),
                href="#",
                class_="brand",
            ),
            ui.tags.button(
                ui.span("🌙", class_="theme-icon", aria_hidden="true"),
                ui.span("Donker", class_="theme-label"),
                id="theme-toggle",
                type="button",
                class_="theme-toggle",
                aria_pressed="false",
                aria_label="Schakel naar donker thema",
            ),
            ui.tags.button(
                ui.span(aria_hidden="true"),
                ui.span(aria_hidden="true"),
                ui.span(aria_hidden="true"),
                id="navigation-toggle",
                type="button",
                class_="menu-toggle",
                aria_expanded="false",
                aria_controls="admin-navigation",
                aria_label="Open navigatie",
            ),
            ui.tags.nav(
                ui.tags.a(
                    "Publieke site ↗",
                    href=PUBLIC_SITE_URL,
                    target="_blank",
                    rel="noopener",
                    class_="nav-external",
                ) if PUBLIC_SITE_URL else None,
                id="admin-navigation",
                class_="primary-navigation",
                aria_label="Hoofdnavigatie",
            ),
            class_="admin-header",
        ),
        # Review R-27: one main landmark; each tab has its own h1.
        ui.tags.main(
            ui.navset_tab(
                ui.nav_panel(
                    "Vandaag",
                    ui.div(ui.output_ui("today_overview"), class_="panel"),
                    value=TAB_TODAY,
                ),
                ui.nav_panel(
                    "Speeldag",
                    ui.div(
                        ui.h1("Speeldag opmaken"),
                        ui.div(
                            ui.div(
                                ui.output_ui("change_banner"),
                                # Hidden (CSS) while the players of a saved
                                # playday change: that day keeps all three.
                                ui.div(
                                    _dutch_date_input("play_date", "Speeldatum", value=_today()),
                                    ui.input_selectize(
                                        "play_location",
                                        "Locatie",
                                        {
                                            "": "Kies een bestaande locatie of typ een nieuwe",
                                            **_location_choices(),
                                        },
                                        selected="",
                                        options=_location_options(),
                                    ),
                                    ui.input_select(
                                        "play_season",
                                        "Seizoen",
                                        season_choices,
                                        selected=active_season["Season"],
                                    ),
                                    class_="new-playday-fields",
                                ),
                                ui.output_ui("player_selector_ui"),
                                ui.input_action_button("generate", "Genereer indeling", class_="btn-primary"),
                                ui.output_ui("generation_status"),
                                class_="playday-form",
                            ),
                            ui.div(
                                ui.input_select(
                                    "configuration_choice",
                                    "Indeling bekijken en bewaren",
                                    {"0": "Beste indeling"},
                                    selected="0",
                                ),
                                ui.output_ui("configurations"),
                                ui.output_ui("confirmation_controls"),
                                ui.output_ui("saved_day_actions"),
                                class_="playday-result",
                            ),
                            class_="playday-layout",
                        ),
                        class_="panel",
                    ),
                    value=TAB_DAY,
                ),
                ui.nav_panel(
                    "Scorebladen",
                    ui.div(
                        ui.h1("Scorebladen"),
                        ui.p("Vul de reservenamen in en maak de scorebladen voor een speeldag."),
                        ui.input_select("score_date", "Speeldag", date_choices, selected=focus or ""),
                        ui.layout_columns(
                            ui.output_ui("reserve_fields"),
                        ),
                        ui.output_ui("reserve_warning"),
                        ui.output_ui("reserve_advice"),
                        ui.output_ui("reserve_controls"),
                        ui.output_ui("scoreblad_actions"),
                        ui.output_ui("scoreblad_status"),
                        class_="panel",
                    ),
                    value=TAB_SHEETS,
                ),
                ui.nav_panel(
                    "Scores invoeren",
                    ui.div(
                        ui.h1("Scores invoeren"),
                        ui.input_select("score_entry_date", "Speeldag", date_choices, selected=focus or ""),
                        ui.output_ui("score_entry_tables"),
                        ui.div(
                            ui.p("", class_="score-unsaved-summary", aria_live="polite"),
                            ui.output_ui("score_entry_status"),
                            ui.output_ui("score_publish_status"),
                            # Review R-23: games without 101 are confirmed once
                            # before saving (www/score_entry.js).
                            ui.div(
                                ui.p(class_="score-confirm-text"),
                                ui.div(
                                    ui.tags.button(
                                        "Ja, toch opslaan", type="button",
                                        class_="btn btn-success", data_score_confirm="yes",
                                    ),
                                    ui.tags.button(
                                        "Nee, verbeteren", type="button",
                                        class_="btn secondary-button", data_score_confirm="no",
                                    ),
                                    class_="action-row",
                                ),
                                class_="status score-warning score-confirm",
                                role="alert",
                                hidden=True,
                            ),
                            ui.div(
                                ui.input_action_button(
                                    "save_scores",
                                    "Opslaan",
                                    class_="btn-success score-save-button",
                                ),
                                ui.input_action_button(
                                    "save_and_publish",
                                    "Opslaan en publiceren",
                                    class_="btn-primary score-save-button",
                                ),
                                class_="score-action-buttons",
                            ),
                            class_="score-actions",
                        ),
                        ui.tags.script(SCORE_ENTRY_JS),
                        class_="panel score-panel",
                    ),
                    value=TAB_SCORES,
                ),
                ui.nav_panel(
                    "Beheer",
                    ui.div(
                        ui.h1("Beheer"),
                        ui.tags.section(
                            ui.h2("Publiceren"),
                            ui.output_ui("admin_publication"),
                            class_="admin-section",
                        ),
                        ui.tags.section(
                            ui.h2("Speeldagen"),
                            ui.input_select(
                                "admin_season",
                                "Seizoen",
                                {"": "Alle seizoenen", **season_choices},
                                selected=active_season["Season"],
                            ),
                            ui.output_ui("admin_playdays"),
                            class_="admin-section",
                        ),
                        ui.tags.section(
                            ui.h2("Spelers"),
                            ui.output_ui("registry_status"),
                            ui.div(
                                ui.input_text("new_player_name", "Nieuwe speler", placeholder="Naam"),
                                ui.input_checkbox("new_player_pool", "In de pool", value=True),
                                ui.input_action_button("add_player", "Speler toevoegen", class_="btn-primary"),
                                class_="registry-add",
                            ),
                            ui.output_ui("admin_players"),
                            class_="admin-section",
                        ),
                        ui.tags.section(
                            ui.h2("Locaties"),
                            ui.div(
                                ui.input_text("new_location_name", "Nieuwe locatie", placeholder="Naam"),
                                ui.input_action_button("add_location", "Locatie toevoegen", class_="btn-primary"),
                                class_="registry-add",
                            ),
                            ui.output_ui("admin_locations"),
                            class_="admin-section",
                        ),
                        ui.tags.section(
                            ui.h2("Seizoenen"),
                            ui.output_ui("admin_seasons"),
                            ui.div(
                                ui.input_action_button("new_season", "Nieuw seizoen starten", class_="btn-primary"),
                                class_="action-row",
                            ),
                            ui.div(
                                ui.input_select(
                                    "reopen_season",
                                    "Afgesloten seizoen heropenen",
                                    _closed_season_choices(seasons),
                                ),
                                ui.input_action_button("reopen_season_action", "Heropen seizoen"),
                                ui.p(
                                    "Kan alleen voor het laatst afgesloten seizoen, zolang het "
                                    "nieuwe seizoen nog geen speeldagen heeft. Dat lege seizoen "
                                    "verdwijnt dan.",
                                    class_="playday-meta",
                                ),
                                class_="reopen-season",
                            ),
                            ui.output_ui("season_status"),
                            class_="admin-section",
                        ),
                        class_="panel",
                    ),
                    value=TAB_ADMIN,
                ),
                id="tabs",
                selected=TAB_TODAY,
            ),
            id="main-content",
        ),
        ui.tags.script(ADMIN_SHELL_JS),
        class_="app-shell",
        lang="nl",
    )


def server(input: Inputs, output: Outputs, session: Session):
    configuration_state = reactive.Value[list[tuple[int, list[tuple[str, ...]]]]]([])
    selected_config = reactive.Value[int | None](None)
    # The players the shown proposals were made for.
    generated_for = reactive.Value[frozenset](frozenset())
    # The saved playday whose players are being changed; None for a new one.
    changing = reactive.Value[str | None](None)
    layout_refresh = reactive.Value(0)
    generation_message = reactive.Value[tuple[str, str] | None](None)
    # The sheet made in this session and its error belong to one date (R-10).
    scoreblad_made = reactive.Value[tuple[str, str] | None](None)
    scoreblad_error = reactive.Value[tuple[str, str] | None](None)
    history_refresh = reactive.Value(0)
    score_refresh = reactive.Value(0)
    score_message = reactive.Value[tuple[str, str] | None](None)
    publish_message = reactive.Value[tuple[str, str] | None](None)
    publish_running = reactive.Value(False)
    reserve_message = reactive.Value[tuple[str, str] | None](None)
    season_message = reactive.Value[tuple[str, str] | None](None)
    pending_swap = reactive.Value[dict | None](None)
    pending_delete = reactive.Value[str | None](None)
    saved_date = reactive.Value[str | None](None)
    playday_message = reactive.Value[tuple[str, str] | None](None)
    preferred_date = reactive.Value[str | None](None)
    publication_started = reactive.Value(False)
    publication_requests = reactive.Value(0)
    registry_refresh = reactive.Value(0)
    registry_message = reactive.Value[tuple[str, str] | None](None)
    editing = reactive.Value[tuple[str, str] | None](None)
    pending_location = reactive.Value[str | None](None)
    alias_message = reactive.Value[tuple[str, str] | None](None)

    @reactive.extended_task
    async def publication_check(site_url, data_dir):
        """Compare the current data with the live public site, off the UI."""
        if not site_url:
            return {"status": "unconfigured"}
        try:
            local = await asyncio.to_thread(snapshot_build_id, data_dir)
        except Exception as error:
            # The local data cannot be turned into a site (review R-18).
            return {"status": "local_error", "detail": _error_message(error)}
        try:
            live = await asyncio.to_thread(fetch_live_build_id, site_url)
        except Exception:
            return {"status": "error"}
        return {"status": publication_state(local, live), "local": local, "live": live}

    @reactive.effect
    def start_publication_check():
        history_refresh()
        score_refresh()
        publication_requests()
        publication_check.invoke(PUBLIC_SITE_URL, DATA_DIR)

    def current_publication():
        status = publication_check.status()
        if status == "success":
            state = dict(publication_check.result())
        elif status == "error":
            state = {"status": "error"}
        else:
            state = {"status": "checking"}
        if state["status"] == "outdated" and publication_started():
            state["started"] = True
        return state

    @reactive.effect
    def forget_started_publication():
        if publication_check.status() == "success" and publication_check.result().get("status") == "live":
            with reactive.isolate():
                publication_started.set(False)

    @reactive.effect
    def refresh_date_choices():
        """Keep the playday selects current after a save or delete."""
        history_refresh()
        with reactive.isolate():
            preferred = preferred_date()
            current = {
                name: input[name]() if name in input else None
                for name in ("score_date", "score_entry_date")
            }
            preferred_date.set(None)
        dates = _history_dates()
        choices = _date_choices(dates) or {"": "Nog geen speeldagen"}
        focus, _ = focus_playday(dates, _today().isoformat())
        for name, value in current.items():
            if preferred in dates:
                selected = preferred
            elif value in dates:
                selected = value
            else:
                selected = focus or ""
            ui.update_select(name, choices=choices, selected=selected)

    @reactive.effect
    @reactive.event(input.goto)
    def goto():
        target = input.goto() or {}
        tab = target.get("tab")
        play_date = target.get("date") or ""
        if tab == TAB_DAY and changing():
            stop_changing()
        if play_date and play_date in _history_dates():
            if tab == TAB_SHEETS:
                ui.update_select("score_date", selected=play_date)
            elif tab == TAB_SCORES:
                ui.update_select("score_entry_date", selected=play_date)
        if tab in TABS:
            ui.update_navset("tabs", selected=tab)

    @render.ui
    def today_overview():
        history_refresh()
        score_refresh()
        scoreblad_made()
        return _today_view(_today().isoformat(), current_publication())

    @render.ui
    def admin_publication():
        message = publish_message()
        status = None
        if message and message[0] == "error":
            status = ui.div(message[1], class_="status error-status")
        return ui.div(status, _publication_view(current_publication()))

    @render.ui
    def admin_playdays():
        history_refresh()
        score_refresh()
        message = playday_message()
        status = None
        if message:
            css = "error-status" if message[0] == "error" else "success-status"
            status = ui.div(message[1], class_=f"status {css}", role="status")
        return ui.div(status, _admin_playdays(input.admin_season() or None))

    @render.ui
    def player_selector_ui():
        registry_refresh()
        selectable, pool = _selectable_players()
        play_date = changing()
        if not play_date:
            return player_selector(selectable, selected=pool)
        # Someone who left the pool since then can still play this day.
        present = _playday_players(play_date)
        return player_selector(
            sorted({*selectable, *present}, key=str.casefold), selected=present,
        )

    def stop_changing():
        changing.set(None)
        configuration_state.set([])
        selected_config.set(None)
        generation_message.set(None)

    @reactive.effect
    @reactive.event(input.change_playday)
    def change_playday():
        play_date = input.change_playday()
        if play_date not in _history_dates():
            return
        stop_changing()
        saved_date.set(None)
        changing.set(play_date)
        ui.update_navset("tabs", selected=TAB_DAY)

    @reactive.effect
    @reactive.event(input.stop_change)
    def cancel_change():
        stop_changing()

    @reactive.effect
    def forget_deleted_change():
        history_refresh()
        play_date = changing()
        if play_date and play_date not in _history_dates():
            stop_changing()

    @render.ui
    def change_banner():
        play_date = changing()
        if not play_date:
            return ui.HTML("")
        return ui.div(
            ui.h2(f"Spelers van {play_date} wijzigen"),
            ui.p(
                "Haal afzeggers weg met × of voeg spelers toe, en genereer daarna een "
                "nieuwe indeling. Tekorten worden aangevuld met reserves. De bewaarde "
                "indeling blijft gelden tot je bevestigt."
            ),
            ui.tags.button(
                "Stoppen met wijzigen",
                type="button",
                class_="btn secondary-button",
                onclick=_js_input("stop_change", True),
            ),
            class_="change-banner",
        )

    @reactive.effect
    @reactive.event(input.selected_players)
    def forget_outdated_proposals():
        """Proposals made for other players can no longer be saved."""
        if configuration_state() and frozenset(input.selected_players() or []) != generated_for():
            configuration_state.set([])
            selected_config.set(None)
            generation_message.set((
                "info", "De spelers zijn gewijzigd. Genereer de indeling opnieuw.",
            ))

    @render.ui
    def registry_status():
        message = registry_message()
        if not message:
            return None
        kind, text = message
        css = "error-status" if kind == "error" else "success-status"
        return ui.div(text, class_=f"status {css}", role="status")

    @render.ui
    def admin_players():
        registry_refresh()
        return _admin_players()

    @render.ui
    def admin_locations():
        registry_refresh()
        return _admin_locations()

    def registry_changed(message):
        _refresh_references()
        registry_message.set(("success", message))
        registry_refresh.set(registry_refresh() + 1)
        history_refresh.set(history_refresh() + 1)
        with reactive.isolate():
            current_location = input.play_location() or ""
        ui.update_selectize(
            "play_location",
            choices={"": "Kies een bestaande locatie of typ een nieuwe", **_location_choices()},
            selected=current_location,
        )
        # Reserve fields keep what is typed, with the new list of reserves.
        for slot_number in range(1, 4):
            if f"reserve{slot_number}" not in input:
                continue
            with reactive.isolate():
                current = input[f"reserve{slot_number}"]() or ""
            ui.update_selectize(
                f"reserve{slot_number}",
                choices=_reserve_choices(current),
                selected=current,
            )

    @reactive.effect
    @reactive.event(input.add_player)
    def add_player():
        name = " ".join((input.new_player_name() or "").split())
        try:
            registry_admin.add_player(name, bool(input.new_player_pool()), DATA_DIR)
        except (registry_admin.RegistryError, ValueError, OSError) as error:
            registry_message.set(("error", f"Toevoegen mislukt: {_error_message(error)}"))
            return
        ui.update_text("new_player_name", value="")
        registry_changed(f"{name} is toegevoegd.")

    @reactive.effect
    @reactive.event(input.add_location)
    def add_location():
        name = " ".join((input.new_location_name() or "").split())
        try:
            registry_admin.add_location(name, DATA_DIR)
        except (registry_admin.RegistryError, ValueError, OSError) as error:
            registry_message.set(("error", f"Toevoegen mislukt: {_error_message(error)}"))
            return
        ui.update_text("new_location_name", value="")
        registry_changed(f"Locatie {name} is toegevoegd.")

    def edit_buttons():
        return ui.div(
            ui.input_action_button("save_edit", "Bewaren", class_="btn-primary"),
            ui.input_action_button("cancel_edit", "Annuleren"),
            class_="d-flex gap-2",
        )

    @reactive.effect
    @reactive.event(input.edit_player)
    def edit_player():
        player_id = input.edit_player()
        row = next((r for r in registry_admin.list_players(DATA_DIR) if r["id"] == player_id), None)
        if row is None:
            return
        editing.set(("player", player_id))
        alias_message.set(None)
        ui.modal_show(ui.modal(
            ui.h4(f"Speler {row['name']}"),
            ui.input_text("edit_name", "Naam", value=row["name"]),
            ui.input_radio_buttons(
                "edit_player_status", "Status", PLAYER_STATUS_LABELS, selected=_player_status(row),
            ),
            ui.p(
                "Een nieuwe naam geldt ook voor alle vroegere speeldagen en scores; "
                "de oude naam blijft werken als verwijzing en in oude profiellinks.",
                class_="playday-meta",
            ),
            ui.div(
                ui.h5("Andere schrijfwijzen"),
                ui.p(
                    "Een andere schrijfwijze, bijvoorbeeld een oude naam in de prijzenlijst, "
                    "wordt herkend als deze speler. Toevoegen en verwijderen wordt meteen bewaard.",
                    class_="playday-meta",
                ),
                ui.output_ui("alias_list"),
                ui.div(
                    ui.input_text("new_alias", "Schrijfwijze toevoegen", placeholder="Andere schrijfwijze"),
                    ui.input_action_button("add_alias", "Toevoegen", class_="secondary-button"),
                    class_="alias-add",
                ),
                ui.output_ui("alias_status"),
                class_="alias-section",
            ),
            edit_buttons(),
            easy_close=False,
            footer=None,
        ))

    @render.ui
    def alias_list():
        registry_refresh()
        target = editing()
        if not target or target[0] != "player":
            return ui.HTML("")
        return _alias_list(target[1])

    @render.ui
    def alias_status():
        message = alias_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(
            text, class_=f"status {'error-status' if kind == 'error' else ''}", role="status",
        )

    def alias_changed(message):
        alias_message.set(("success", message))
        _refresh_references()
        registry_refresh.set(registry_refresh() + 1)
        history_refresh.set(history_refresh() + 1)

    @reactive.effect
    @reactive.event(input.add_alias)
    def add_alias():
        target = editing()
        if not target or target[0] != "player":
            return
        try:
            alias = registry_admin.add_player_alias(target[1], input.new_alias(), DATA_DIR)
        except (registry_admin.RegistryError, ValueError, OSError) as error:
            alias_message.set(("error", f"Niet toegevoegd: {_error_message(error)}"))
            return
        ui.update_text("new_alias", value="")
        alias_changed(f"'{alias}' is toegevoegd.")

    @reactive.effect
    @reactive.event(input.remove_alias)
    def remove_alias():
        target = editing()
        alias = input.remove_alias()
        if not target or target[0] != "player" or not alias:
            return
        try:
            registry_admin.remove_player_alias(target[1], alias, DATA_DIR)
        except (registry_admin.RegistryError, ValueError, OSError) as error:
            alias_message.set(("error", f"Niet verwijderd: {_error_message(error)}"))
            return
        alias_changed(f"'{alias}' is verwijderd.")

    @reactive.effect
    @reactive.event(input.edit_location)
    def edit_location():
        location_id = input.edit_location()
        row = next((r for r in registry_admin.list_locations(DATA_DIR) if r["id"] == location_id), None)
        if row is None:
            return
        editing.set(("location", location_id))
        ui.modal_show(ui.modal(
            ui.h4(f"Locatie {row['name']}"),
            ui.input_text("edit_name", "Naam", value=row["name"]),
            ui.input_checkbox(
                "edit_location_active", "Actief (kiesbaar bij een nieuwe speeldag)", value=row["active"],
            ),
            edit_buttons(),
            easy_close=False,
            footer=None,
        ))

    @reactive.effect
    @reactive.event(input.cancel_edit)
    def cancel_edit():
        editing.set(None)
        ui.modal_remove()

    @reactive.effect
    @reactive.event(input.save_edit)
    def save_edit():
        target = editing()
        if not target:
            return
        kind, reference_id = target
        new_name = " ".join((input.edit_name() or "").split())
        try:
            if kind == "player":
                rows = registry_admin.list_players(DATA_DIR)
                current = next(r for r in rows if r["id"] == reference_id)
                if new_name != current["name"]:
                    registry_admin.rename_player(reference_id, new_name, DATA_DIR)
                status = input.edit_player_status()
                registry_admin.set_player_status(
                    reference_id, status == "pool", status != "inactive", DATA_DIR,
                )
            else:
                rows = registry_admin.list_locations(DATA_DIR)
                current = next(r for r in rows if r["id"] == reference_id)
                if new_name != current["name"]:
                    registry_admin.rename_location(reference_id, new_name, DATA_DIR)
                registry_admin.set_location_active(
                    reference_id, bool(input.edit_location_active()), DATA_DIR,
                )
        except (registry_admin.RegistryError, ValueError, OSError, StopIteration) as error:
            registry_message.set(("error", f"Bewaren mislukt: {_error_message(error)}"))
            editing.set(None)
            ui.modal_remove()
            _refresh_references()
            registry_refresh.set(registry_refresh() + 1)
            return
        editing.set(None)
        ui.modal_remove()
        registry_changed(f"{new_name or current['name']} is bijgewerkt.")

    @render.ui
    def admin_seasons():
        history_refresh()
        return _admin_seasons()

    @render.ui
    def saved_day_actions():
        play_date = saved_date()
        if not play_date:
            return ui.HTML("")
        return ui.div(
            ui.p(f"Volgende stap voor {play_date}:"),
            ui.div(
                _goto_button("Scorebladen maken", TAB_SHEETS, play_date, "btn-primary"),
                _goto_button("Scores invoeren", TAB_SCORES, play_date),
                class_="action-row",
            ),
            class_="next-steps",
        )

    @reactive.effect
    @reactive.event(input.generate)
    def generate_config():
        selected = list(input.selected_players() or [])
        try:
            if not selected:
                raise ValueError("Selecteer minstens één speler.")
            pool, _, _ = create_player_pool(selected)
            results = make_groups_greedy(
                pool, 4, str(CSV_PAIRINGS), max_configs=5, history_filename=str(HISTORY_FILE),
                # The tables being replaced are no earlier games together.
                exclude_date=changing() or _chosen_play_date(),
            )
            if not results:
                raise ValueError("Er kon geen geldige indeling worden gevonden.")
            generated_for.set(frozenset(selected))
            configuration_state.set(results)
            selected_config.set(0)
            saved_date.set(None)
            ui.update_select(
                "configuration_choice",
                choices={
                    str(index): configuration_label(index, score)
                    for index, (score, _) in enumerate(results)
                },
                selected="0",
            )
            generation_message.set(("success", f"{len(results)} indelingen gevonden. De beste staat bovenaan."))
        except Exception as error:
            configuration_state.set([])
            selected_config.set(None)
            generation_message.set(("error", str(error)))

    @render.ui
    def generation_status():
        message = generation_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(text, class_=f"status {'error-status' if kind == 'error' else ''}")

    @render.ui
    def confirmation_controls():
        if not configuration_state():
            return ui.HTML("")
        return ui.div(
            ui.input_action_button("confirm", "Bevestig en bewaar", class_="btn-success"),
            class_="action-row",
        )

    @render.ui
    def configurations():
        results = configuration_state()
        if not results:
            play_date = changing()
            if not play_date:
                return ui.HTML("")
            history_refresh()
            tables = [table for _, table in _read_history().get(play_date, [])]
            return _table_cards(tables, title="Huidige indeling")
        index = selected_config() or 0
        index = index if index < len(results) else 0
        score, config = results[index]
        return _table_cards(config, score)

    @reactive.effect
    @reactive.event(input.configuration_choice)
    def choose_configuration():
        value = input.configuration_choice()
        if value is not None and configuration_state():
            selected_config.set(int(value))

    def _chosen_play_date():
        value = input.play_date()
        return value.isoformat() if value else None

    @reactive.effect
    @reactive.event(input.confirm)
    def request_confirmation():
        results = configuration_state()
        if not results:
            generation_message.set(("error", "Genereer eerst een indeling."))
            return
        if changing():
            confirm_change(changing(), results[selected_config() or 0][1])
            return
        play_date = _chosen_play_date()
        if not play_date:
            generation_message.set(("error", "Kies eerst een datum voor de speeldag."))
            return
        location = (input.play_location() or "").strip()
        existing = playday_summary(play_date, HISTORY_FILE)
        if not existing["tables"]:
            title = "Speeldag bewaren?"
            body = [ui.p(
                f"De indeling wordt opgeslagen voor {play_date}"
                f"{f' - {location}' if location else ''} "
                "en de paartellingen worden bijgewerkt."
            )]
            buttons = [
                ui.input_action_button("confirm_save", "Ja, bewaar", class_="btn-success"),
                ui.input_action_button("cancel_save", "Annuleren"),
            ]
        elif existing["scored_games"]:
            # Review B2: a playday with scores is never replaced.
            title = "Er is al een speeldag op deze datum"
            body = [
                ui.p(describe_existing_playday(existing)),
                ui.p(
                    "Vervangen kan niet zolang er scores zijn. Kies een andere datum, "
                    "of verwijder eerst die speeldag in Beheer > Speeldagen."
                ),
            ]
            buttons = [ui.input_action_button("cancel_save", "Terug", class_="btn-success")]
        else:
            title = "Er is al een speeldag op deze datum"
            body = [
                ui.p(describe_existing_playday(existing)),
                ui.p(
                    "Vervangen verwijdert de oude tafels en reservenamen van die dag en past "
                    "de paartellingen aan. Een kopie van de oude indeling komt in de map "
                    "verwijderd/ op de NAS."
                ),
            ]
            buttons = [
                ui.input_action_button("confirm_replace", "Vervangen", class_="danger-button"),
                ui.input_action_button("cancel_save", "Annuleren"),
            ]
        ui.modal_show(
            ui.modal(
                ui.h4(title),
                *body,
                ui.div(*buttons, class_="d-flex gap-2 flex-wrap"),
                easy_close=False,
                footer=None,
            )
        )

    def confirm_change(play_date, config):
        """Ask before the new tables of a changed playday replace the old ones."""
        old = set(_playday_players(play_date))
        new = {player for table in config for player in table if not is_reserve_reference(player)}
        reserves = sum(1 for table in config for player in table if is_reserve_reference(player))
        _, dropped = carry_over_reserves(
            get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE), config,
        )
        lines = [
            f"{label}: {', '.join(sorted(names, key=str.casefold))}"
            for label, names in (("Weg", old - new), ("Erbij", new - old)) if names
        ] or ["Dezelfde spelers, met een nieuwe indeling."]
        lines.append(
            f"{_count_label(len(config), 'tafel', 'tafels')}, "
            f"{_count_label(reserves, 'reserve', 'reserves')} nodig."
        )
        if dropped:
            lines.append(f"Niet meer nodig als reserve: {', '.join(dropped)}.")
        ui.modal_show(ui.modal(
            ui.h4(f"Indeling van {play_date} vervangen?"),
            ui.tags.ul(*[ui.tags.li(line) for line in lines]),
            ui.p(
                "Locatie en seizoen blijven gelijk. Een kopie van de oude indeling komt "
                "in de map verwijderd/ op de NAS."
            ),
            ui.div(
                ui.input_action_button("confirm_change", "Ja, vervang", class_="btn-success"),
                ui.input_action_button("cancel_save", "Annuleren"),
                class_="d-flex gap-2 flex-wrap",
            ),
            easy_close=False,
            footer=None,
        ))

    def _replace_saved_tables(play_date, config):
        """Save new tables for a playday; return the message kind and text."""
        record = next(
            (row for row in load_pairing_records(HISTORY_FILE, REFERENCE_ADAPTER)
             if row["Date"] == play_date),
            None,
        )
        if record is None:
            raise ValueError(f"Speeldag {play_date} bestaat niet meer.")
        update_pairs_in_csv(
            config,
            str(CSV_PAIRINGS),
            history_filename=str(HISTORY_FILE),
            play_date=play_date,
            season=record["Season"],
            location=record["Location"],
            replace=True,
            keep_reserve_names=True,
        )
        text = f"De indeling van {play_date} is vervangen."
        # A sheet made earlier still has the old tables.
        if _scoreblad_file_for_date(play_date):
            try:
                scoreblad_made.set((play_date, make_sheet(play_date)))
                text += " De scorebladen zijn opnieuw gemaakt; druk ze opnieuw af."
            except Exception as error:
                return "error", (
                    f"{text} De scorebladen zijn NIET bijgewerkt en tonen nog de oude "
                    f"indeling: {_error_message(error)}"
                )
        return "success", text

    @reactive.effect
    @reactive.event(input.confirm_change)
    def save_change():
        play_date = changing()
        if not play_date or not configuration_state():
            return
        try:
            _, config = configuration_state()[selected_config() or 0]
            kind, text = _replace_saved_tables(play_date, config)
        except Exception as error:
            generation_message.set(("error", f"Opslaan mislukt: {_error_message(error)}"))
            return
        finally:
            ui.modal_remove()
        stop_changing()
        generation_message.set((kind, f"{text} Publiceer om ook de publieke site bij te werken."))
        saved_date.set(play_date)
        preferred_date.set(play_date)
        layout_refresh.set(layout_refresh() + 1)
        history_refresh.set(history_refresh() + 1)

    @reactive.effect
    @reactive.event(input.cancel_save)
    def cancel_save():
        ui.modal_remove()

    @reactive.effect
    @reactive.event(input.confirm_save)
    def save_config():
        _save_playday(replace=False)

    @reactive.effect
    @reactive.event(input.confirm_replace)
    def replace_config():
        _save_playday(replace=True)

    def _save_playday(replace):
        try:
            _, config = configuration_state()[selected_config() or 0]
            play_date = _chosen_play_date()
            location = input.play_location() or ""
            if location and registry_admin.is_available(DATA_DIR):
                # A typed new location is registered first, so the save below
                # can resolve it to a LocationID.
                registry_admin.ensure_location(location, DATA_DIR)
                _refresh_references()
            update_pairs_in_csv(
                config,
                str(CSV_PAIRINGS),
                history_filename=str(HISTORY_FILE),
                play_date=play_date,
                season=input.play_season(),
                location=location,
                replace=replace,
            )
            verb = "vervangen" if replace else "bewaard"
            generation_message.set(("success", f"Speeldag {play_date} is {verb}."))
            # Review R-11: the next playday starts without the old location.
            ui.update_selectize("play_location", selected="")
            configuration_state.set([])
            saved_date.set(play_date)
            preferred_date.set(play_date)
            layout_refresh.set(layout_refresh() + 1)
            history_refresh.set(history_refresh() + 1)
        except Exception as error:
            generation_message.set(("error", f"Opslaan mislukt: {_error_message(error)}"))
        finally:
            ui.modal_remove()

    @render.ui
    def season_status():
        message = season_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(
            text,
            class_=f"status {'error-status' if kind == 'error' else ''}",
        )

    @reactive.effect
    @reactive.event(input.new_season)
    def request_new_season():
        try:
            active = get_active_season(SEASONS_FILE)
            preview_rows = compute_standings(
                str(SCORES_FILE),
                season=active["Season"],
                history_filename=str(HISTORY_FILE),
                reserve_assignments_filename=str(RESERVE_ASSIGNMENTS_FILE),
            )
            preview = (
                ui.div(
                    ui.tags.table(
                        ui.tags.thead(ui.tags.tr(
                            ui.tags.th("#"),
                            ui.tags.th("Speler"),
                            ui.tags.th("Gewonnen"),
                            ui.tags.th("Gespeeld"),
                            ui.tags.th("Saldo"),
                        )),
                        ui.tags.tbody(*[
                            ui.tags.tr(
                                ui.tags.td(str(index + 1)),
                                ui.tags.td(row["player"]),
                                ui.tags.td(str(row["wins"])),
                                ui.tags.td(str(row["games_played"])),
                                ui.tags.td(str(row["point_diff"])),
                            )
                            for index, row in enumerate(preview_rows)
                        ]),
                        class_="data-table",
                    ),
                    class_="table-scroll",
                )
                if preview_rows
                else ui.p("Nog geen scores voor dit seizoen.")
            )
            suggested = next_season_values(SEASONS_FILE)
            # The same rule as at closing: pool players with enough games,
            # without reserve games (review R-06, decision B5).
            awards = compute_tool_awards(
                compute_standings(
                    str(SCORES_FILE), season=active["Season"], history_filename=str(HISTORY_FILE),
                ),
                REFERENCE_ADAPTER.player_pool(),
            )
            award_labels = (("Gold", "goud"), ("Silver", "zilver"), ("Bronze", "brons"),
                            ("RedLantern", "rode lantaarn"))
            award_text = ", ".join(
                f"{label}: {awards[field]}" for field, label in award_labels if awards.get(field)
            )
            ui.modal_show(ui.modal(
                ui.h4(f"Seizoen {active['Season']} afsluiten?"),
                ui.p("Controleer de eindstand. Na bevestiging wordt het volgende seizoen actief."),
                preview,
                ui.p(
                    (
                        f"Deze prijzen worden vastgelegd en veranderen daarna niet meer: {award_text}."
                        if registry_admin.is_available(DATA_DIR) else
                        f"Prijzen volgens de huidige pool: {award_text}."
                    )
                    if award_text else
                    "Er zijn geen prijzen: nog geen poolspeler heeft genoeg spellen.",
                    class_="season-awards-preview",
                ),
                ui.input_text(
                    "new_season_label",
                    "Naam van het nieuwe seizoen",
                    value=suggested["Season"],
                ),
                ui.input_action_button(
                    "confirm_new_season",
                    "Bevestig en start nieuw seizoen",
                    class_="btn-success",
                ),
                ui.input_action_button("cancel_new_season", "Annuleren"),
                easy_close=False,
                footer=None,
            ))
        except Exception as error:
            season_message.set(("error", f"Nieuw seizoen starten mislukt: {_error_message(error)}"))

    @reactive.effect
    @reactive.event(input.cancel_new_season)
    def cancel_new_season():
        ui.modal_remove()

    @reactive.effect
    @reactive.event(input.confirm_new_season)
    def confirm_new_season():
        try:
            append_season_and_close_current(
                SEASONS_FILE,
                input.new_season_label(),
            )
            updated = load_seasons(SEASONS_FILE)
            choices = {
                row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
                for row in updated
            }
            new_active = get_active_season(SEASONS_FILE)
            ui.update_select("play_season", choices=choices, selected=new_active["Season"])
            ui.update_select("admin_season", choices={"": "Alle seizoenen", **choices}, selected=new_active["Season"])
            ui.update_select("reopen_season", choices=_closed_season_choices(updated))
            season_message.set(("success", f"Seizoen {new_active['Season']} is gestart."))
            ui.modal_remove()
            history_refresh.set(history_refresh() + 1)
        except Exception as error:
            season_message.set(("error", f"Seizoen afsluiten mislukt: {_error_message(error)}"))

    @reactive.effect
    @reactive.event(input.reopen_season_action)
    def reopen_selected_season():
        label = input.reopen_season()
        if not label:
            return
        try:
            removed = reopen_season(SEASONS_FILE, label)
            updated = load_seasons(SEASONS_FILE)
            choices = {
                row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
                for row in updated
            }
            active = get_active_season(SEASONS_FILE)
            ui.update_select("play_season", choices=choices, selected=active["Season"])
            ui.update_select("admin_season", choices={"": "Alle seizoenen", **choices}, selected=active["Season"])
            ui.update_select("reopen_season", choices=_closed_season_choices(updated))
            season_message.set((
                "success",
                f"Seizoen {label} is heropend."
                + (f" Het lege seizoen {removed} is verwijderd." if removed else ""),
            ))
            history_refresh.set(history_refresh() + 1)
        except Exception as error:
            season_message.set(("error", f"Seizoen heropenen mislukt: {_error_message(error)}"))

    async def run_publication():
        """Start the GitHub publication; return True when it was started."""
        if publish_running():
            return False
        publish_running.set(True)
        publish_message.set(("running", "Publiceren..."))
        ui.update_action_button("save_and_publish", disabled=True)
        try:
            # Publishing never saves reserve names (review R-03, decision B3):
            # the Scorebladen fields can still hold another date's names. Only
            # the Scorebladen tab saves them.
            await asyncio.to_thread(trigger_mirror_workflow, DATA_DIR)
            publish_message.set((
                "success",
                "Publicatie gestart. De publieke site is meestal binnen enkele minuten bijgewerkt.",
            ))
            publication_started.set(True)
            publication_requests.set(publication_requests() + 1)
            return True
        except GitHubPublishError as error:
            publish_message.set(("error", str(error)))
        except Exception as error:
            # Not a GitHub error: the local data could not be turned into
            # the site, so nothing was sent (review R-18).
            publish_message.set((
                "error",
                "Niet gepubliceerd: de lokale gegevens kloppen niet, er is niets "
                f"verstuurd. {_error_message(error)}",
            ))
        finally:
            publish_running.set(False)
            ui.update_action_button("save_and_publish", disabled=False)
        return False

    @reactive.effect
    @reactive.event(input.admin_action)
    async def admin_action():
        if input.admin_action() == "publish":
            await run_publication()
        else:
            publication_requests.set(publication_requests() + 1)

    @render.ui
    def score_publish_status():
        message = publish_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(text, class_=f"status {'error-status' if kind == 'error' else ''}")

    @render.ui
    def score_entry_tables():
        history_refresh()
        score_refresh()
        return _score_entry_tables(input.score_entry_date())

    def save_entered_scores():
        """Save every complete game of the chosen playday; return True on success.

        The same rules as before apply: games with an empty side are skipped,
        scores must be non-negative whole numbers and may not be equal. The
        browser shows these rules per game while typing (www/score_entry.js).
        """
        history_refresh()
        play_date = input.score_entry_date()
        if not play_date:
            score_message.set(("warning", "Selecteer eerst een speeldag."))
            return False
        complete_games = []
        incomplete_games = 0
        for table_text, table_players in _read_history().get(play_date, []):
            table = int(table_text)
            for game, (team1, team2) in enumerate(
                get_matchups_for_table(table_players), start=1
            ):
                team1_score = getattr(input, _score_input_id(table, game, "team1"))()
                team2_score = getattr(input, _score_input_id(table, game, "team2"))()
                if team1_score is None or team2_score is None:
                    incomplete_games += 1
                    continue
                if (
                    team1_score < 0
                    or team2_score < 0
                    or int(team1_score) != team1_score
                    or int(team2_score) != team2_score
                ):
                    score_message.set((
                        "error",
                        f"Tafel {table}, spel {game}: scores moeten niet-negatieve gehele getallen zijn.",
                    ))
                    return False
                if team1_score == team2_score:
                    score_message.set((
                        "error",
                        f"Tafel {table}, spel {game}: gelijke scores zijn niet toegestaan.",
                    ))
                    return False
                complete_games.append({
                    "table": table,
                    "game": game,
                    "team1": team1,
                    "team2": team2,
                    "team1_score": int(team1_score),
                    "team2_score": int(team2_score),
                })

        if not complete_games:
            score_message.set((
                "warning",
                "Er zijn geen volledige spellen om op te slaan. Vul beide scores per spel in.",
            ))
            return False
        try:
            save_game_scores(play_date, complete_games, str(SCORES_FILE))
        except (OSError, ValueError) as error:
            score_message.set(("error", f"Scores opslaan mislukt: {_error_message(error)}"))
            return False
        score_refresh.set(score_refresh() + 1)
        if incomplete_games:
            saved_label = "spel" if len(complete_games) == 1 else "spellen"
            skipped_label = "spel" if incomplete_games == 1 else "spellen"
            score_message.set((
                "warning",
                f"{len(complete_games)} {saved_label} opgeslagen; "
                f"{incomplete_games} onvolledige {skipped_label} overgeslagen.",
            ))
        else:
            score_message.set(("success", "Alle scores zijn opgeslagen."))
        return True

    @reactive.effect
    @reactive.event(input.save_scores)
    def save_scores_handler():
        save_entered_scores()

    @reactive.effect
    @reactive.event(input.save_and_publish)
    async def save_and_publish_handler():
        # Publishing only starts after a successful save; a failed publication
        # leaves the saved scores in place.
        if save_entered_scores():
            await run_publication()

    @render.ui
    def score_entry_status():
        message = score_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        status_class = {
            "error": "status error-status",
            "warning": "status score-warning",
        }.get(kind, "status")
        return ui.div(text, class_=status_class)

    @reactive.effect
    @reactive.event(input.delete_playday)
    def request_delete():
        play_date = input.delete_playday()
        if play_date not in _history_dates():
            return
        pending_delete.set(play_date)
        summary = playday_summary(play_date, HISTORY_FILE)
        parts = [
            _count_label(summary["tables"], "tafel", "tafels"),
            _count_label(summary["scored_games"], "spel met scores", "spellen met scores"),
            _count_label(summary["reserve_names"], "reservenaam", "reservenamen"),
        ]
        ui.modal_show(
            ui.modal(
                ui.h4("Speeldag verwijderen?"),
                ui.p(
                    f"Dit verwijdert speeldag {play_date}: {parts[0]}, {parts[1]} en "
                    f"{parts[2]}. De paartellingen worden verlaagd."
                ),
                ui.p(
                    "Een kopie van de verwijderde gegevens komt in de map verwijderd/ "
                    "op de NAS, zodat ze hersteld kunnen worden."
                ),
                ui.div(
                    ui.input_action_button("confirm_delete", "Ja, verwijder", class_="danger-button"),
                    ui.input_action_button("cancel_delete", "Annuleren"),
                    class_="d-flex gap-2",
                ),
                easy_close=False,
                footer=None,
            )
        )

    @reactive.effect
    @reactive.event(input.edit_playday_location)
    def edit_playday_location():
        play_date = input.edit_playday_location()
        if play_date not in _history_dates():
            return
        current = load_pairing_locations(HISTORY_FILE, REFERENCE_ADAPTER).get(play_date, "")
        choices = {"": "Geen locatie", **_location_choices()}
        if current and current not in choices:
            choices[current] = current
        pending_location.set(play_date)
        ui.modal_show(
            ui.modal(
                ui.h4(f"Locatie van {play_date}"),
                ui.input_selectize(
                    "playday_location_choice",
                    "Locatie",
                    choices,
                    selected=current,
                    options=_location_options(),
                ),
                ui.p(
                    "Geldt voor alle tafels van deze speeldag. Publiceer daarna om "
                    "de locatie ook op de publieke site te tonen.",
                    class_="playday-meta",
                ),
                ui.div(
                    ui.input_action_button("save_playday_location", "Bewaren", class_="btn-primary"),
                    ui.input_action_button("cancel_playday_location", "Annuleren"),
                    class_="d-flex gap-2",
                ),
                easy_close=False,
                footer=None,
            )
        )

    @reactive.effect
    @reactive.event(input.cancel_playday_location)
    def cancel_playday_location():
        pending_location.set(None)
        ui.modal_remove()

    @reactive.effect
    @reactive.event(input.save_playday_location)
    def save_playday_location():
        play_date = pending_location()
        if not play_date:
            return
        location = " ".join((input.playday_location_choice() or "").split())
        try:
            if location and registry_admin.is_available(DATA_DIR):
                registry_admin.ensure_location(location, DATA_DIR)
                _refresh_references()
            set_playday_location(play_date, location, str(HISTORY_FILE))
            # Review R-25: confirm the change.
            playday_message.set((
                "success",
                f"Locatie van {play_date} bewaard: {location}." if location
                else f"Locatie van {play_date} gewist.",
            ))
            registry_refresh.set(registry_refresh() + 1)
            history_refresh.set(history_refresh() + 1)
        except Exception as error:
            playday_message.set(("error", f"Locatie bewaren mislukt: {_error_message(error)}"))
        finally:
            pending_location.set(None)
            ui.modal_remove()

    @reactive.effect
    @reactive.event(input.cancel_delete)
    def cancel_delete():
        pending_delete.set(None)
        ui.modal_remove()

    @reactive.effect
    @reactive.event(input.confirm_delete)
    def confirm_delete():
        play_date = pending_delete()
        if not play_date:
            return
        try:
            result = delete_playday(play_date, CSV_PAIRINGS, HISTORY_FILE)
            if saved_date() == play_date:
                saved_date.set(None)
            history_refresh.set(history_refresh() + 1)
            playday_message.set((
                "success",
                f"Speeldag {play_date} is verwijderd "
                f"({_count_label(result['tables'], 'tafel', 'tafels')}, "
                f"{_count_label(result['scored_games'], 'spel met scores', 'spellen met scores')}, "
                f"{_count_label(result['reserve_names'], 'reservenaam', 'reservenamen')}).",
            ))
        except Exception as error:
            playday_message.set(("error", f"Verwijderen mislukt: {_error_message(error)}"))
        finally:
            pending_delete.set(None)
            ui.modal_remove()

    def current_reserve_assignments(play_date):
        count = required_reserve_count(play_date, str(HISTORY_FILE))
        assignments = {}
        for slot_number in range(1, count + 1):
            reader = getattr(input, f"reserve{slot_number}", None)
            value = reader() if reader else None
            if value and value.strip():
                assignments[f"Reserve {slot_number}"] = value.strip()
        return assignments

    def rendered_reserve_assignments(play_date):
        """Reserve names from the Scorebladen inputs, or None when not rendered."""
        count = required_reserve_count(play_date, str(HISTORY_FILE))
        if any(f"reserve{slot}" not in input for slot in range(1, count + 1)):
            return None
        return current_reserve_assignments(play_date)

    def reserve_count_for_date(play_date):
        return required_reserve_count(play_date, str(HISTORY_FILE)) if play_date else 0

    def show_saved_reserves(play_date):
        """Put the saved names (an alias becomes the player's name) in the fields."""
        saved = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
        for slot_number in range(1, reserve_count_for_date(play_date) + 1):
            name = saved.get(f"Reserve {slot_number}", "")
            ui.update_selectize(
                f"reserve{slot_number}",
                choices=_reserve_choices(name),
                selected=name,
            )

    @reactive.effect
    @reactive.event(input.score_date)
    def forget_sheet_messages():
        reserve_message.set(None)
        scoreblad_error.set(None)

    @render.ui
    def reserve_fields():
        layout_refresh()
        play_date = input.score_date()
        count = reserve_count_for_date(play_date)
        if count == 0:
            return ui.HTML("")
        existing = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
        fields = [
            ui.input_selectize(
                f"reserve{slot_number}",
                f"Reserve {slot_number} vervangen door",
                _reserve_choices(existing.get(f"Reserve {slot_number}", "")),
                selected=existing.get(f"Reserve {slot_number}", ""),
                options=_reserve_options(),
            )
            for slot_number in range(1, count + 1)
        ]
        return ui.div(*fields, class_="reserve-fields")

    @render.ui
    def reserve_warning():
        play_date = input.score_date()
        if not play_date:
            return ui.HTML("")
        count = reserve_count_for_date(play_date)
        warnings = []
        for slot_number in range(1, count + 1):
            value = getattr(input, f"reserve{slot_number}", None)
            name = value() if value else None
            if name and reserve_name_matches_pool(name, players):
                warnings.append(
                    f"{name.strip()} staat in de spelerspool; controleer of dit een reservespeler is."
                )
        if not warnings:
            return ui.HTML("")
        return ui.div(*warnings, class_="score-warning")

    @reactive.calc
    def reserve_placement():
        """Where the entered reserves sit best; None when there is nothing to place."""
        history_refresh()
        score_refresh()
        play_date = input.score_date()
        assigned = rendered_reserve_assignments(play_date) if play_date else None
        # A playday with scores is played: its reserves no longer move.
        if not assigned or play_date in _scored_dates():
            return None
        records = load_pairing_records(HISTORY_FILE, REFERENCE_ADAPTER)
        tables = [table for _, table in _read_history().get(play_date, [])]
        return {
            "date": play_date,
            "assigned": assigned,
            "saved_tables": tables,
            **load_placement(
                play_date, tables, assigned, load_pair_counts(str(CSV_PAIRINGS)), records,
                load_reserve_assignments(RESERVE_ASSIGNMENTS_FILE), REFERENCE_ADAPTER,
            ),
        }

    @render.ui
    def reserve_advice():
        try:
            placement = reserve_placement()
        except PlacementError as error:
            return ui.div(str(error), class_="score-warning", role="status")
        if placement is None:
            return ui.HTML("")
        best, swap = placement["best"], placement["swap"]
        cards = [ui.div(
            ui.h3("Nu ingevuld"),
            _placement_list(placement["current"]),
            None if best else ui.p("Dit is de beste plaatsing met deze tafels."),
            class_="placement-card",
        )]
        if best:
            cards.append(ui.div(
                ui.h3("Beter, met dezelfde tafels"),
                _placement_list(best["reserves"]),
                ui.tags.button(
                    "Neem plaatsing over", type="button", class_="btn secondary-button",
                    onclick=_js_input("apply_placement", placement["date"]),
                ),
                class_="placement-card",
            ))
        if swap:
            cards.append(ui.div(
                ui.h3("Of met een wissel aan de tafels"),
                ui.p(_swap_text(swap["moves"])),
                _placement_list(swap["reserves"]),
                ui.tags.button(
                    "Kies deze wissel", type="button", class_="btn secondary-button",
                    onclick=_js_input("request_swap", placement["date"]),
                ),
                class_="placement-card",
            ))
        return ui.tags.section(
            ui.h2("Wie zit best waar?"),
            ui.div(*cards, class_="placement-cards"),
            class_="reserve-advice",
            aria_live="polite",
        )

    @reactive.effect
    @reactive.event(input.apply_placement)
    def apply_placement():
        """Put the better placement in the fields; saving stays a separate step."""
        placement = reserve_placement()
        if not placement or not placement["best"] or placement["date"] != input.apply_placement():
            return
        for slot_number in range(1, reserve_count_for_date(placement["date"]) + 1):
            name = placement["best"]["assigned"].get(f"Reserve {slot_number}", "")
            ui.update_selectize(
                f"reserve{slot_number}", choices=_reserve_choices(name), selected=name,
            )
        reserve_message.set(None)

    @reactive.effect
    @reactive.event(input.request_swap)
    def request_swap():
        placement = reserve_placement()
        if not placement or not placement["swap"] or placement["date"] != input.request_swap():
            return
        pending_swap.set(placement)
        ui.modal_show(ui.modal(
            ui.h4(f"Tafels van {placement['date']} wijzigen?"),
            ui.p(_swap_text(placement["swap"]["moves"])),
            _placement_list(placement["swap"]["reserves"]),
            ui.p(
                "De nieuwe tafels en de reservenamen worden meteen bewaard. Een kopie van de "
                "oude indeling komt in de map verwijderd/ op de NAS."
            ),
            ui.div(
                ui.input_action_button("confirm_swap", "Ja, wissel", class_="btn-success"),
                ui.input_action_button("cancel_save", "Annuleren"),
                class_="d-flex gap-2 flex-wrap",
            ),
            easy_close=False,
            footer=None,
        ))

    @reactive.effect
    @reactive.event(input.confirm_swap)
    def save_swap():
        placement = pending_swap()
        if not placement:
            return
        play_date = placement["date"]
        try:
            if play_date in _scored_dates():
                raise DataWriteError(
                    f"Speeldag {play_date} heeft al scores; de tafels blijven zoals ze zijn."
                )
            tables = [table for _, table in _read_history().get(play_date, [])]
            if tables != placement["saved_tables"]:
                raise DataWriteError(
                    "De tafels zijn intussen gewijzigd. Bekijk het nieuwe voorstel."
                )
            # The new tables carry the reserve labels, so each name keeps its slot.
            save_reserve_assignments(play_date, placement["assigned"], RESERVE_ASSIGNMENTS_FILE)
            kind, text = _replace_saved_tables(play_date, placement["swap"]["tables"])
            reserve_message.set((kind, f"{text} Publiceer om ook de publieke site bij te werken."))
        except Exception as error:
            reserve_message.set(("error", f"Wisselen mislukt: {_error_message(error)}"))
        finally:
            pending_swap.set(None)
            ui.modal_remove()
        layout_refresh.set(layout_refresh() + 1)
        history_refresh.set(history_refresh() + 1)

    @render.ui
    def reserve_controls():
        layout_refresh()
        play_date = input.score_date()
        if reserve_count_for_date(play_date) == 0:
            return ui.HTML("")
        return ui.div(
            ui.input_action_button("save_reserve_names", "Bewaar reservenamen"),
            ui.output_ui("reserve_unsaved"),
            ui.output_ui("reserve_status"),
        )

    @render.ui
    def reserve_unsaved():
        """Say when the fields differ from the saved names (decision B3)."""
        history_refresh()
        play_date = input.score_date()
        typed = rendered_reserve_assignments(play_date) if play_date else None
        if typed is None:
            return ui.HTML("")
        saved = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
        saved = {slot: str(name).strip() for slot, name in saved.items() if str(name).strip()}
        if typed == saved:
            return ui.HTML("")
        return ui.div(
            "Niet bewaard: de reservenamen hierboven wijken af van wat bewaard is. "
            "Klik op Bewaar reservenamen of Genereer scorebladen.",
            class_="status score-warning",
            role="status",
        )

    @render.ui
    def scoreblad_actions():
        play_date = input.score_date()
        if not play_date:
            return ui.HTML("")
        download_path = _scoreblad_file_for_date(play_date, scoreblad_made())
        actions = [ui.input_action_button("make_scorebladen", "Genereer scorebladen", class_="btn-primary")]
        if download_path:
            actions.append(ui.download_button("download_scorebladen", "Download scorebladen"))
        return ui.div(*actions, class_="action-row")

    @reactive.effect
    @reactive.event(input.save_reserve_names)
    def save_reserve_names():
        play_date = input.score_date()
        try:
            if not play_date:
                raise ValueError("Kies eerst een speeldag.")
            save_reserve_assignments(
                play_date,
                current_reserve_assignments(play_date),
                RESERVE_ASSIGNMENTS_FILE,
            )
            show_saved_reserves(play_date)
            history_refresh.set(history_refresh() + 1)
            reserve_message.set(("success", f"Reservenamen voor {play_date} zijn opgeslagen."))
        except Exception as error:
            reserve_message.set(("error", _error_message(error)))

    @render.ui
    def reserve_status():
        message = reserve_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(text, class_=f"status {'error-status' if kind == 'error' else ''}")

    def make_sheet(play_date):
        """Make the sheet from the saved tables and reserve names; return its path."""
        reserves = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
        return fill_scorebladen_from_history(
            play_date=play_date,
            history_filename=str(HISTORY_FILE),
            template_filename=str(SCOREBLAD_TEMPLATE),
            output_dir=str(SCOREBLAD_OUTPUT_DIR),
            reserve1=reserves.get("Reserve 1"),
            reserve2=reserves.get("Reserve 2"),
            reserve3=reserves.get("Reserve 3"),
        )

    @reactive.effect
    @reactive.event(input.make_scorebladen)
    def create_scorebladen():
        play_date = input.score_date()
        if not play_date:
            return
        scoreblad_error.set(None)
        # The typed reserve names are saved first; an unknown name stops here
        # with the same Dutch message as Bewaar reservenamen (R-07).
        try:
            save_reserve_assignments(
                play_date,
                current_reserve_assignments(play_date),
                RESERVE_ASSIGNMENTS_FILE,
            )
        except Exception as error:
            scoreblad_error.set((
                play_date, f"Scorebladen niet gemaakt. {_error_message(error)}"
            ))
            return
        show_saved_reserves(play_date)
        history_refresh.set(history_refresh() + 1)
        try:
            path = make_sheet(play_date)
        except (OSError, ValueError) as error:
            scoreblad_error.set((play_date, f"Scorebladen maken mislukt: {error}"))
            return
        scoreblad_made.set((play_date, path))

    @render.ui
    def scoreblad_status():
        play_date = input.score_date()
        error = scoreblad_error()
        if error and error[0] == play_date:
            return ui.div(error[1], class_="status error-status", role="status")
        made = scoreblad_made()
        if made and made[0] == play_date:
            return ui.div(f"Gemaakt: {Path(made[1]).name}", class_="status", role="status")
        return ui.HTML("")

    @render.download(
        filename=lambda: (
            _scoreblad_file_for_date(input.score_date(), scoreblad_made())
            or Path("scorebladen.xlsx")
        ).name
    )
    async def download_scorebladen():
        path = _scoreblad_file_for_date(input.score_date(), scoreblad_made())
        if path:
            yield path.read_bytes()


def _count_label(count, singular, plural):
    return f"{count} {singular if count == 1 else plural}"


def maintenance_ui(request):
    """The only page in safe mode: what is wrong, that nothing changed, what to do."""
    problem = explain_data_problem(STARTUP_PROBLEM)
    console = "Open in Portainer Containers > manillen > Console, kies /bin/sh en Connect."
    if problem["kind"] == REPAIRABLE:
        steps = [
            "Wijzig niets meer aan de gegevens op de NAS.",
            console,
            ui.span("Bekijk wat het herstel zou doen (wijzigt niets): ",
                    ui.tags.code("python repair_data.py")),
            ui.span("Voer het herstel uit: ", ui.tags.code("python repair_data.py --toepassen"),
                    ". Het bewaart eerst een kopie van de gegevens in de map herstel-backups/ "
                    "en de verwijderde rijen in verwijderd/, allebei in de datamap op de NAS."),
            "Herstart de container in Portainer. De app start dan weer normaal.",
        ]
    else:
        steps = [
            "Wijzig niets meer aan de gegevens op de NAS.",
            console,
            ui.span("Dit probleem herstelt repair_data.py niet automatisch. Meer details: ",
                    ui.tags.code("python diagnose_data.py")),
            "Laat het bestand en de rij hierboven nakijken, of zet de vorige gegevensversie "
            "terug met data_versions.py rollback (dat verliest de wijzigingen sinds de activering).",
            "Herstart daarna de container in Portainer.",
        ]
    return ui.page_fluid(
        ui.tags.head(
            ui.tags.meta(name="viewport", content="width=device-width, initial-scale=1, viewport-fit=cover"),
            ui.tags.title("Manillen | Onderhoud"),
            ui.tags.script(THEME_BOOT_JS),
            ui.tags.style(APP_CSS),
        ),
        ui.tags.header(
            ui.span(
                ui.span("M", class_="brand-mark", aria_hidden="true"),
                ui.span("MANILLEN"),
                ui.span("BEHEER", class_="brand-tag"),
                class_="brand",
            ),
            class_="admin-header",
        ),
        ui.tags.main(
            ui.div(
                ui.h1("Onderhoud nodig"),
                ui.p("De beheer-app staat in een veilige modus: de gegevens op de NAS zijn "
                     "ongeldig, dus de app toont niets en kan niets bewaren."),
                ui.div(problem["text"], class_="status error-status", role="alert"),
                ui.p(ui.tags.strong("Er is niets gewijzigd."),
                     " Zolang deze pagina verschijnt, schrijft de app niets weg."),
                ui.h2("Wat nu?"),
                ui.tags.ol(*[ui.tags.li(step) for step in steps], class_="maintenance-steps"),
                ui.tags.details(
                    ui.tags.summary("Technische melding"),
                    ui.tags.pre(problem["technical"], class_="maintenance-technical"),
                ),
                class_="panel maintenance-panel",
            ),
            id="main-content",
        ),
        lang="nl",
    )


def maintenance_server(input: Inputs, output: Outputs, session: Session):
    """Safe mode has no inputs and never writes."""


app = App(app_ui, server) if STARTUP_PROBLEM is None else App(maintenance_ui, maintenance_server)