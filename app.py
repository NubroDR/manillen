import html
import json
import asyncio
from datetime import date
from pathlib import Path

from shiny import App, Inputs, Outputs, Session, reactive, render, ui

from data_paths import DATA_DIR, active_data_dir, data_path
from manillen_functions import (
    create_player_pool,
    delete_pairings_by_date,
    fill_scorebladen_from_history,
    load_pair_counts,
    make_groups_greedy,
    update_pairs_in_csv,
)
from score_functions import (
    compute_standings,
    get_matchups_for_table,
    load_scores,
    save_game_scores,
)
from manillen_core.data_helpers import (
    load_pairing_counts,
    load_pairing_history,
    load_pairing_locations,
    load_pairing_records,
)
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.season_helpers import (
    DEFAULT_SEASON,
    MIN_GAMES_FOR_AWARD,
    append_season_and_close_current,
    compute_hall_of_fame,
    compute_closed_season_awards,
    ensure_season_data,
    get_active_season,
    load_legacy_seasons,
    load_seasons,
    load_season_playdays,
    next_season_values,
    reopen_season,
    sort_season_rows_newest_first,
)
from reserve_assignments import (
    get_reserve_assignments,
    required_reserve_count,
    reserve_name_matches_pool,
    resolve_reserve_name,
    save_reserve_assignments,
)
from github_publish import GitHubPublishError, trigger_mirror_workflow


BASE_DIR = Path(__file__).resolve().parent
ACTIVE_DATA_DIR = active_data_dir(DATA_DIR)
REFERENCE_ADAPTER = ReferenceAdapter(DATA_DIR)
CSV_PAIRINGS = data_path("pairings.csv", DATA_DIR)
HISTORY_FILE = data_path("pairings_history.csv", DATA_DIR)
SCOREBLAD_TEMPLATE = DATA_DIR / "Scorebladen.xlsx"
SCOREBLAD_OUTPUT_DIR = DATA_DIR / "Scorebladen"
SCORES_FILE = data_path("scores_history.csv", DATA_DIR)
SEASONS_FILE = data_path("seasons.csv", DATA_DIR)
LEGACY_SEASONS_FILE = DATA_DIR / "seasons_history.csv"
LEGACY_PLAYDAYS_FILE = DATA_DIR / "seasons_playdays_legacy.csv"
RESERVE_ASSIGNMENTS_FILE = data_path("reserve_assignments.csv", DATA_DIR)
if ACTIVE_DATA_DIR == DATA_DIR:
    ensure_season_data(DATA_DIR)
APP_CSS = (BASE_DIR / "www" / "manillen.css").read_text(encoding="utf-8")
SCORE_ENTRY_JS = (BASE_DIR / "www" / "score_entry.js").read_text(encoding="utf-8")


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


def _pairings_table(selected_player=None):
    rows = [
        row for row in load_pairing_counts(CSV_PAIRINGS, REFERENCE_ADAPTER)
        if row[2] > 0
    ]

    if not rows:
        return ui.div("Nog geen paringen gevonden.", class_="empty-state")

    if selected_player:
        rows = [
            row for row in rows
            if selected_player in (row[0], row[1])
        ]

    if not rows:
        return ui.div(f"Geen paringen gevonden voor {selected_player}.", class_="empty-state")

    rows.sort(key=lambda row: (-row[2], row[0].casefold(), row[1].casefold()))
    table_rows = [
        ui.tags.tr(
            ui.tags.td(html.escape(player1)),
            ui.tags.td(html.escape(player2)),
            ui.tags.td(str(count), class_="pair-count"),
        )
        for player1, player2, count in rows
    ]
    return ui.tags.table(
        ui.tags.thead(
            ui.tags.tr(ui.tags.th("Speler 1"), ui.tags.th("Speler 2"), ui.tags.th("Aantal"))
        ),
        ui.tags.tbody(*table_rows),
        class_="pairings-table",
    )


def _closed_tool_awards():
    return compute_closed_season_awards(
        SEASONS_FILE,
        SCORES_FILE,
        HISTORY_FILE,
        players,
        MIN_GAMES_FOR_AWARD,
    )


def _seasons_overview():
    legacy = load_legacy_seasons(
        LEGACY_SEASONS_FILE, LEGACY_PLAYDAYS_FILE, players
    )
    rows = [
        (
            row["SeasonNumber"],
            row["Season"],
            str(row["Pool"]),
            row["Gold"],
            row["Silver"],
            row["Bronze"],
            row["RedLantern"],
            row["Playdays"],
        )
        for row in legacy
    ]
    awards_by_season = dict(_closed_tool_awards())
    for season in load_seasons(SEASONS_FILE):
        awards = awards_by_season.get(season["Season"], {})
        rows.append((
            season["SeasonNumber"],
            season["Season"],
            str(len(players)),
            awards.get("Gold", ""),
            awards.get("Silver", ""),
            awards.get("Bronze", ""),
            awards.get("RedLantern", ""),
            load_season_playdays(
                HISTORY_FILE, season["Season"], REFERENCE_ADAPTER
            ),
        ))
    if not rows:
        return ui.div("Nog geen seizoenen gevonden.", class_="empty-state")
    rows = sort_season_rows_newest_first(rows)
    table_rows = []
    for number, label, pool_size, gold, silver, bronze, lantern, playdays in rows:
        playday_lines = [
            " · ".join(
                part for part in (row.get("Date", ""), row.get("Location", "")) if part
            )
            for row in playdays
        ]
        attendee_counts = [
            str(row.get("PlayersPresent", ""))
            for row in playdays
        ]
        table_rows.append(ui.tags.tr(
            ui.tags.td(html.escape(f"S{number}")),
            ui.tags.td(html.escape(label)),
            ui.tags.td(html.escape(pool_size)),
            ui.tags.td(html.escape(gold)),
            ui.tags.td(html.escape(silver)),
            ui.tags.td(html.escape(bronze)),
            ui.tags.td(html.escape(lantern)),
            ui.tags.td(
                *[ui.div(html.escape(count)) for count in attendee_counts]
                if attendee_counts else ["—"]
            ),
            ui.tags.td(
                *[ui.div(html.escape(line)) for line in playday_lines]
                if playday_lines else ["—"]
            ),
        ))
    return ui.div(
        ui.tags.table(
            ui.tags.thead(ui.tags.tr(
                ui.tags.th("Seizoen"), ui.tags.th("Label"), ui.tags.th("Pool"),
                ui.tags.th("Goud"), ui.tags.th("Zilver"), ui.tags.th("Brons"),
                ui.tags.th("Rode lantaarn"), ui.tags.th("#Spelers"),
                ui.tags.th("Speeldagen"),
            )),
            ui.tags.tbody(*table_rows),
            class_="data-table",
        ),
        class_="table-scroll",
    )


def _hall_of_fame_table():
    rows = compute_hall_of_fame(
        players,
        LEGACY_SEASONS_FILE,
        _closed_tool_awards(),
    )
    if not rows:
        return ui.div("Nog geen Hall of Fame-resultaten.", class_="empty-state")
    table_rows = [
        ui.tags.tr(
            ui.tags.td(html.escape(row["Player"])),
            ui.tags.td(str(row["Gold"]), class_="numeric rank-gold"),
            ui.tags.td(str(row["Silver"]), class_="numeric rank-silver"),
            ui.tags.td(str(row["Bronze"]), class_="numeric rank-bronze"),
            ui.tags.td(str(row["RedLantern"]), class_="numeric rank-lantern"),
        )
        for row in rows
    ]
    return ui.div(
        ui.tags.table(
            ui.tags.thead(ui.tags.tr(
                ui.tags.th("Speler"),
                ui.tags.th("🥇 Goud", class_="rank-gold"),
                ui.tags.th("🥈 Zilver", class_="rank-silver"),
                ui.tags.th("🥉 Brons", class_="rank-bronze"),
                ui.tags.th("🏮 Rode lantaarn", class_="rank-lantern"),
            )),
            ui.tags.tbody(*table_rows),
            class_="data-table",
        ),
        class_="table-scroll",
    )


def _score_input_id(table, game, team):
    return f"score_t{table}_g{game}_{team}"


def _scoreblad_file_for_date(play_date):
    if not play_date:
        return None
    path = SCOREBLAD_OUTPUT_DIR / f"scorebladen{play_date.replace('-', '')}.xlsx"
    return path if path.exists() else None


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
                ui.h3(f"Tafel {table}"),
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


def _standings_table(play_date=None, season=None):
    rows = compute_standings(
        str(SCORES_FILE),
        play_date,
        season=season,
        history_filename=str(HISTORY_FILE),
        reserve_assignments_filename=str(RESERVE_ASSIGNMENTS_FILE),
    )
    if not rows:
        return ui.div("Nog geen scores ingevoerd.", class_="empty-state")

    medal_classes = {0: "rank-gold", 1: "rank-silver", 2: "rank-bronze"}
    medal_emojis = {0: "🥇", 1: "🥈", 2: "🥉"}
    active_indices = [i for i, row in enumerate(rows) if row["games_played"] > 0]
    last_active_index = active_indices[-1] if active_indices else None

    table_rows = []
    for index, row in enumerate(rows):
        row_classes = []
        emoji = ""
        if index in medal_classes:
            row_classes.append(medal_classes[index])
            emoji = medal_emojis[index]
        elif index == last_active_index:
            row_classes.append("rank-lantern")
            emoji = "🏮"

        player_display = f"{emoji} {row['player']}" if emoji else row["player"]
        tr_kwargs = {"class_": " ".join(row_classes)} if row_classes else {}

        table_rows.append(
            ui.tags.tr(
                ui.tags.td(str(index + 1)),
                ui.tags.td(html.escape(player_display)),
                ui.tags.td(str(row["wins"])),
                ui.tags.td(str(row["games_played"])),
                ui.tags.td(str(row["points_for"])),
                ui.tags.td(str(row["points_against"])),
                ui.tags.td(str(row["point_diff"]), class_="pair-count"),
                **tr_kwargs,
            )
        )

    return ui.div(
        ui.tags.table(
            ui.tags.thead(ui.tags.tr(
                ui.tags.th("#"), ui.tags.th("Speler"), ui.tags.th("Gewonnen"),
                ui.tags.th("Gespeeld"), ui.tags.th("Voor"), ui.tags.th("Tegen"), ui.tags.th("Saldo")
            )),
            ui.tags.tbody(*table_rows),
            class_="pairings-table standings-table",
        ),
        ui.p("* = reservespeler.", class_="reserve-footnote"),
    )


def _player_name(name, reserve=False):
    safe_name = html.escape(str(name))
    reserve_class = " reserve" if reserve or str(name).startswith("Reserve ") else ""
    return ui.HTML(f'<div class="player-chip{reserve_class}">{safe_name}</div>')


def _delete_input_id(play_date):
    return f"delete_{play_date.replace('-', '_')}"


def _scores_input_id(play_date):
    return f"scores_{play_date.replace('-', '_')}"


def player_selector(player_names, selected=None):
        """Render the client-side typeahead selector for the new-day workflow."""
        selected = selected if selected is not None else []
        player_data = json.dumps(list(player_names), ensure_ascii=False)
        selected_data = json.dumps(list(selected), ensure_ascii=False)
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
                    count.textContent = `${{amount}} speler${{amount === 1 ? '' : 's'}} geselecteerd` + (remainder ? ` · ${{4 - remainder}} reserve nodig` : ' · deelbaar door 4');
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


def _table_cards(config, score=None):
    cards = []
    for number, table in enumerate(config, start=1):
        cards.append(
            ui.div(
                ui.div(f"Tafel {number}", class_="table-title"),
                ui.div(*[_player_name(player) for player in table], class_="player-grid"),
                class_="table-card",
            )
        )
    heading = ui.div(f"Score {score}" if score is not None else "Indeling", class_="score-label")
    return ui.div(heading, ui.div(*cards, class_="tables-grid"), class_="configuration")


def _history_cards(season=None):
    history = _history_for_season(season)
    if not history:
        return ui.div("Nog geen speeldagen gevonden.", class_="empty-state")

    today = date.today().isoformat()
    future_dates = sorted(item for item in history if item > today)
    played_dates = sorted((item for item in history if item <= today), reverse=True)
    sections = []
    locations = load_pairing_locations(HISTORY_FILE, REFERENCE_ADAPTER)
    if future_dates:
        sections.append(ui.h2("Toekomstige speeldag", class_="history-section-title"))

    for play_date in future_dates + played_dates:
        reserve_names = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
        location = locations.get(play_date, "")
        tables = [
            ui.div(
                ui.div(f"Tafel {table}", class_="history-table-title"),
                ui.div(
                    *[_player_name(
                        reserve_names.get(player, player),
                        reserve=player.startswith("Reserve "),
                    ) for player in players],
                    class_="history-players",
                ),
                class_="history-table",
            )
            for table, players in history[play_date]
        ]
        sections.append(
            ui.div(
                ui.div(
                    ui.h3(
                        f"{play_date} - {html.escape(location)}"
                        if location else play_date
                    ),
                    ui.tags.button(
                        "Scores", type="button", class_="scores-button",
                        onclick=f"window.Shiny.setInputValue('score_navigation', '{play_date}', {{priority:'event'}})",
                    ),
                    ui.input_action_button(
                        _delete_input_id(play_date), "Verwijder speeldag", class_="danger-button"
                    ),
                    class_="history-header",
                ),
                ui.div(*tables, class_="history-tables"),
                class_="history-day",
            )
        )
        if played_dates and play_date == played_dates[0]:
            sections.insert(len(sections) - 1, ui.h2("Gespeelde dagen", class_="history-section-title"))
    return ui.div(*sections)


players = sorted(REFERENCE_ADAPTER.player_pool(), key=str.casefold)
history_choices = _history_dates()
seasons = load_seasons(SEASONS_FILE)
active_season = get_active_season(SEASONS_FILE)
season_choices = {
    row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
    for row in seasons
}

app_ui = ui.page_fluid(
    ui.tags.head(
        ui.tags.meta(name="viewport", content="width=device-width, initial-scale=1"),
        ui.tags.title("Manillen | Speeldagen"),
        ui.tags.link(rel="icon", href="favicon.ico", type="image/x-icon"),
        ui.tags.style(APP_CSS)
    ),
    ui.div(
        ui.div("MANILLEN / SPEELDAGEN", class_="eyebrow"),
        ui.h1("Maak ruimte voor nieuwe partners."),
        ui.p("Plan tafels, bewaar de speeldag en houd bij wie al met wie speelde."),
        class_="intro",
    ),
    ui.navset_tab(
        ui.nav_panel(
            "Nieuwe speeldag",
            ui.div(
                ui.input_date("play_date", "Speeldatum", value=date.today()),
                ui.input_selectize(
                    "play_location",
                    "Locatie",
                    {
                        "": "Kies een bestaande locatie of typ een nieuwe",
                        **_location_choices(),
                    },
                    selected="",
                    options={
                        "placeholder": "Kies of typ een locatie...",
                        "create": True,
                        "allowEmptyOption": True,
                    },
                ),
                ui.input_select(
                    "play_season",
                    "Seizoen",
                    season_choices,
                    selected=active_season["Season"],
                ),
                player_selector(players, selected=players),
                ui.input_action_button("generate", "Genereer indeling", class_="btn-primary"),
                ui.input_select(
                    "configuration_choice",
                    "Indeling bekijken en bewaren",
                    {"0": "Beste indeling"},
                    selected="0",
                ),
                ui.output_ui("generation_status"),
                ui.output_ui("configurations"),
                ui.output_ui("confirmation_controls"),
                class_="panel",
            ),
        ),
        ui.nav_panel(
            "Scorebladen",
            ui.div(
                ui.h2("Scorebladen"),
                ui.p("Maak scorebladen voor een bestaande of net opgeslagen speeldag."),
                ui.input_select("score_date", "Speeldag", history_choices or {"": "Geen historiek beschikbaar"}),
                ui.layout_columns(
                    ui.output_ui("reserve_fields"),
                ),
                ui.output_ui("reserve_warning"),
                ui.output_ui("reserve_controls"),
                ui.output_ui("scoreblad_actions"),
                ui.output_ui("scoreblad_status"),
                class_="panel",
            ),
        ),
        ui.nav_panel(
            "Scores invoeren",
            ui.div(
                ui.h2("Scores invoeren"),
                ui.input_select("score_entry_date", "Speeldag", history_choices or {"": "Geen historiek beschikbaar"}),
                ui.output_ui("score_entry_tables"),
                ui.div(
                    ui.p("", class_="score-unsaved-summary", aria_live="polite"),
                    ui.output_ui("score_entry_status"),
                    ui.output_ui("score_publish_status"),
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
        ),
        ui.nav_panel(
            "Tussenstand",
            ui.div(
                ui.h2("Tussenstand"),
                ui.input_select(
                    "standings_season",
                    "Seizoen",
                    {"": "Alle seizoenen", **season_choices},
                    selected=active_season["Season"],
                ),
                ui.input_select(
                    "standings_date",
                    "Speeldag",
                    {"": "Alle speeldagen", **{item: item for item in history_choices}},
                ),
                ui.output_ui("standings"),
                class_="panel",
            ),
        ),
        ui.nav_panel(
            "Speeldagen",
            ui.div(
                ui.h2("Speeldagen"),
                ui.input_select(
                    "history_season",
                    "Seizoen",
                    {"": "Alle seizoenen", **season_choices},
                    selected=active_season["Season"],
                ),
                ui.input_action_button("publish_mirror", "Publiceer data", class_="btn-primary"),
                ui.output_ui("publish_status"),
                ui.output_ui("history"),
                class_="panel",
            ),
        ),
        ui.nav_panel(
            "Seizoenen",
            ui.div(
                ui.h2("Seizoenen"),
                ui.input_action_button("new_season", "Nieuw seizoen", class_="btn-primary"),
                ui.input_select(
                    "reopen_season",
                    "Afgesloten seizoen heropenen",
                    {
                        row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
                        for row in seasons
                        if row["Status"] == "afgesloten"
                    } or {"": "Geen afgesloten seizoenen"},
                ),
                ui.input_action_button("reopen_season_action", "Heropen seizoen"),
                ui.output_ui("season_status"),
                ui.output_ui("seasons_overview"),
                class_="panel",
            ),
        ),
        ui.nav_panel(
            "Hall of Fame",
            ui.div(
                ui.h2("Hall of Fame"),
                ui.output_ui("hall_of_fame"),
                class_="panel",
            ),
        ),
        ui.nav_panel(
            "Paringen",
            ui.div(
                ui.h2("Paringen"),
                ui.p("Overzicht van hoe vaak elke combinatie al samen speelde."),
                ui.input_selectize(
                    "pairing_player",
                    "Filter op speler",
                    choices={"": "Alle spelers", **{player: player for player in players}},
                    selected="",
                    options={"placeholder": "Typ een naam...", "allowEmptyOption": True},
                ),
                ui.output_ui("pairings"),
                class_="panel",
            ),
        ),
        id="tabs",
    ),
    class_="app-shell",
)


def server(input: Inputs, output: Outputs, session: Session):
    configuration_state = reactive.Value[list[tuple[int, list[tuple[str, ...]]]]]([])
    selected_config = reactive.Value[int | None](None)
    generation_message = reactive.Value[tuple[str, str] | None](None)
    scoreblad_path = reactive.Value[str | None](None)
    history_refresh = reactive.Value(0)
    score_refresh = reactive.Value(0)
    score_message = reactive.Value[tuple[str, str] | None](None)
    publish_message = reactive.Value[tuple[str, str] | None](None)
    publish_running = reactive.Value(False)
    reserve_message = reactive.Value[tuple[str, str] | None](None)
    season_message = reactive.Value[tuple[str, str] | None](None)
    season_clicks = reactive.Value[dict[str, int]]({})
    delete_clicks = reactive.Value[dict[str, int]]({})
    pending_delete = reactive.Value[str | None](None)

    @reactive.effect
    @reactive.event(input.generate)
    def generate_config():
        selected = list(input.selected_players() or [])
        try:
            if not selected:
                raise ValueError("Selecteer minstens één speler.")
            pool, _, _ = create_player_pool(selected)
            results = make_groups_greedy(pool, 4, str(CSV_PAIRINGS), max_configs=5)
            if not results:
                raise ValueError("Er kon geen geldige indeling worden gevonden.")
            configuration_state.set(results)
            selected_config.set(0)
            ui.update_select(
                "configuration_choice",
                choices={
                    str(index): ("Beste indeling" if index == 0 else f"Alternatief {index}")
                    + f" (score {score})"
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
            return ui.HTML("")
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

    @reactive.effect
    @reactive.event(input.confirm)
    def request_confirmation():
        results = configuration_state()
        if not results:
            generation_message.set(("error", "Genereer eerst een indeling."))
            return
        location = (input.play_location() or "").strip()
        ui.modal_show(
            ui.modal(
                ui.h4("Speeldag bewaren?"),
                ui.p(
                    f"De indeling wordt opgeslagen voor {input.play_date()}"
                    f"{f' - {html.escape(location)}' if location else ''} "
                    "en de paartellingen worden bijgewerkt."
                ),
                ui.div(
                    ui.input_action_button("confirm_save", "Ja, bewaar", class_="btn-success"),
                    ui.input_action_button("cancel_save", "Annuleren"),
                    class_="d-flex gap-2",
                ),
                easy_close=False,
            )
        )

    @reactive.effect
    @reactive.event(input.cancel_save)
    def cancel_save():
        ui.modal_remove()

    @reactive.effect
    @reactive.event(input.confirm_save)
    def save_config():
        try:
            _, config = configuration_state()[selected_config() or 0]
            update_pairs_in_csv(
                config,
                str(CSV_PAIRINGS),
                history_filename=str(HISTORY_FILE),
                play_date=input.play_date(),
                season=input.play_season(),
                location=input.play_location() or "",
            )
            generation_message.set(("success", f"Speeldag {input.play_date()} is bewaard."))
            history_refresh.set(history_refresh() + 1)
            ui.modal_remove()
        except Exception as error:
            generation_message.set(("error", f"Opslaan mislukt: {error}"))

    @render.ui
    def history():
        history_refresh()
        return _history_cards(input.history_season() or None)

    @render.ui
    def seasons_overview():
        history_refresh()
        score_refresh()
        return _seasons_overview()

    @render.ui
    def hall_of_fame():
        score_refresh()
        return _hall_of_fame_table()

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
                                ui.tags.td(html.escape(row["player"])),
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
            ui.modal_show(ui.modal(
                ui.h4(f"Seizoen {active['Season']} afsluiten?"),
                ui.p("Controleer de eindstand. Na bevestiging wordt het volgende seizoen actief."),
                preview,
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
            ))
        except Exception as error:
            season_message.set(("error", f"Nieuw seizoen starten mislukt: {error}"))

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
            ui.update_select("standings_season", choices={"": "Alle seizoenen", **choices}, selected=new_active["Season"])
            ui.update_select("history_season", choices={"": "Alle seizoenen", **choices}, selected=new_active["Season"])
            ui.update_select(
                "reopen_season",
                choices={
                    row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
                    for row in updated if row["Status"] == "afgesloten"
                },
            )
            season_message.set(("success", f"Seizoen {new_active['Season']} is gestart."))
            ui.modal_remove()
            history_refresh.set(history_refresh() + 1)
        except Exception as error:
            season_message.set(("error", f"Seizoen afsluiten mislukt: {error}"))

    @reactive.effect
    @reactive.event(input.reopen_season_action)
    def reopen_selected_season():
        label = input.reopen_season()
        if not label:
            return
        try:
            reopen_season(SEASONS_FILE, label)
            updated = load_seasons(SEASONS_FILE)
            choices = {
                row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
                for row in updated
            }
            active = get_active_season(SEASONS_FILE)
            ui.update_select("play_season", choices=choices, selected=active["Season"])
            ui.update_select("standings_season", choices={"": "Alle seizoenen", **choices}, selected=active["Season"])
            ui.update_select("history_season", choices={"": "Alle seizoenen", **choices}, selected=active["Season"])
            ui.update_select(
                "reopen_season",
                choices={
                    row["Season"]: f"S{row['SeasonNumber']} · {row['Season']}"
                    for row in updated if row["Status"] == "afgesloten"
                },
            )
            season_message.set(("success", f"Seizoen {label} is heropend."))
        except Exception as error:
            season_message.set(("error", f"Seizoen heropenen mislukt: {error}"))

    @reactive.effect
    def update_standings_dates():
        selected_season = input.standings_season() or None
        choices = {
            item: item for item in _history_dates(selected_season)
        }
        ui.update_select(
            "standings_date",
            choices={"": "Alle speeldagen", **choices},
            selected="",
        )

    @reactive.effect
    @reactive.event(input.score_navigation)
    def scores_navigation():
        play_date = input.score_navigation()
        ui.update_select("score_entry_date", selected=play_date)
        ui.update_navset("tabs", selected="Scores invoeren")

    @render.ui
    def publish_status():
        message = publish_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(text, class_=f"status {'error-status' if kind == 'error' else ''}")

    async def run_publication():
        """Start the GitHub publication; return True when it was started."""
        if publish_running():
            return False
        publish_running.set(True)
        publish_message.set(("running", "Publiceren..."))
        ui.update_action_button("publish_mirror", label="Publiceren...", disabled=True)
        ui.update_action_button("save_and_publish", disabled=True)
        try:
            play_date = input.score_date()
            # Reserve names typed on the Scorebladen tab are saved first. Their
            # inputs only exist once that tab has rendered; without them the
            # stored names stay as they are (an empty dict would erase them).
            assignments = rendered_reserve_assignments(play_date) if play_date else None
            if assignments is not None:
                save_reserve_assignments(
                    play_date,
                    assignments,
                    RESERVE_ASSIGNMENTS_FILE,
                )
            await asyncio.to_thread(trigger_mirror_workflow, DATA_DIR)
            publish_message.set((
                "success",
                "Publicatie gestart. GitHub Actions verwerkt de update.",
            ))
            return True
        except GitHubPublishError as error:
            publish_message.set(("error", str(error)))
        except Exception:
            publish_message.set((
                "error",
                "GitHub-publicatie mislukt door een onverwachte fout.",
            ))
        finally:
            publish_running.set(False)
            ui.update_action_button("publish_mirror", label="Publiceer data", disabled=False)
            ui.update_action_button("save_and_publish", disabled=False)
        return False

    @reactive.effect
    @reactive.event(input.publish_mirror)
    async def publish_mirror():
        await run_publication()

    @render.ui
    def score_publish_status():
        message = publish_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(text, class_=f"status {'error-status' if kind == 'error' else ''}")

    @render.ui
    def pairings():
        history_refresh()
        return _pairings_table(input.pairing_player() or None)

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
            score_message.set(("error", f"Scores opslaan mislukt: {error}"))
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

    @render.ui
    def standings():
        score_refresh()
        selected_date = input.standings_date() or None
        selected_season = input.standings_season() or None
        return _standings_table(selected_date, selected_season)

    @reactive.effect
    def delete_handlers():
        history_refresh()
        clicks = delete_clicks()
        for play_date in _history_dates():
            button = getattr(input, _delete_input_id(play_date))
            current = button() or 0
            if current > clicks.get(play_date, 0):
                delete_clicks.set({**clicks, play_date: current})
                pending_delete.set(play_date)
                ui.modal_show(
                    ui.modal(
                        ui.h4("Speeldag verwijderen?"),
                        ui.p(
                            f"Weet je zeker dat je speeldag {play_date} wil verwijderen? "
                            "Dit decrementeert ook de paartellingen."
                        ),
                        ui.div(
                            ui.input_action_button("confirm_delete", "Ja, verwijder", class_="danger-button"),
                            ui.input_action_button("cancel_delete", "Annuleren"),
                            class_="d-flex gap-2",
                        ),
                        easy_close=False,
                    )
                )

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
            delete_pairings_by_date(
                play_date,
                csv_filename=str(CSV_PAIRINGS),
                history_filename=str(HISTORY_FILE),
            )
            history_refresh.set(history_refresh() + 1)
            ui.update_select("score_date", choices=_history_dates(), selected=None)
        except Exception as error:
            generation_message.set(("error", f"Verwijderen mislukt: {error}"))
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

    @render.ui
    def reserve_fields():
        play_date = input.score_date()
        count = reserve_count_for_date(play_date)
        if count == 0:
            return ui.HTML("")
        existing = get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE)
        fields = [
            ui.input_text(
                f"reserve{slot_number}",
                f"Reserve {slot_number} vervangen door",
                value=existing.get(f"Reserve {slot_number}", ""),
                placeholder="Optioneel",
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

    @render.ui
    def reserve_controls():
        play_date = input.score_date()
        if reserve_count_for_date(play_date) == 0:
            return ui.HTML("")
        return ui.div(
            ui.input_action_button("save_reserve_names", "Bewaar reservenamen"),
            ui.output_ui("reserve_status"),
        )

    @render.ui
    def scoreblad_actions():
        play_date = input.score_date()
        if not play_date:
            return ui.HTML("")
        generated_path = scoreblad_path()
        download_path = generated_path if generated_path and not generated_path.startswith("ERROR:") else _scoreblad_file_for_date(play_date)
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
            history_refresh.set(history_refresh() + 1)
            reserve_message.set(("success", f"Reservenamen voor {play_date} zijn opgeslagen."))
        except Exception as error:
            reserve_message.set(("error", str(error)))

    @render.ui
    def reserve_status():
        message = reserve_message()
        if not message:
            return ui.HTML("")
        kind, text = message
        return ui.div(text, class_=f"status {'error-status' if kind == 'error' else ''}")

    @reactive.effect
    @reactive.event(input.make_scorebladen)
    def create_scorebladen():
        try:
            if not input.score_date():
                raise ValueError("Kies eerst een speeldag.")
            play_date = input.score_date()
            save_reserve_assignments(
                play_date,
                current_reserve_assignments(play_date),
                RESERVE_ASSIGNMENTS_FILE,
            )
            history_refresh.set(history_refresh() + 1)
            scoreblad_path.set(
                fill_scorebladen_from_history(
                    play_date=play_date,
                    history_filename=str(HISTORY_FILE),
                    template_filename=str(SCOREBLAD_TEMPLATE),
                    output_dir=str(SCOREBLAD_OUTPUT_DIR),
                    reserve1=get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE).get("Reserve 1"),
                    reserve2=get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE).get("Reserve 2"),
                    reserve3=get_reserve_assignments(play_date, RESERVE_ASSIGNMENTS_FILE).get("Reserve 3"),
                )
            )
        except Exception as error:
            scoreblad_path.set(f"ERROR: {error}")

    @render.ui
    def scoreblad_status():
        path = scoreblad_path()
        if not path:
            return ui.HTML("")
        if path.startswith("ERROR:"):
            return ui.div(path, class_="status error-status")
        return ui.div(f"Gemaakt: {Path(path).name}", class_="status")

    @render.download(
        filename=lambda: Path(
            scoreblad_path()
            or _scoreblad_file_for_date(input.score_date())
            or "scorebladen.xlsx"
        ).name
    )
    async def download_scorebladen():
        path = scoreblad_path() or _scoreblad_file_for_date(input.score_date())
        if path and not (isinstance(path, str) and path.startswith("ERROR:")) and Path(path).exists():
            yield Path(path).read_bytes()


app = App(app_ui, server)