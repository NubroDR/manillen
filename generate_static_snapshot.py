"""Generate a versioned, derived JSON snapshot for the static public mirror.

Besides JSON the snapshot holds one kind of file: the Excel scorebladen of
playdays that have no scores yet (``scoresheets/<date>.xlsx``), so they can be
printed from the public site. Their SHA-256 is in the playday's JSON, so the
buildId covers them too.
"""

import argparse
import contextlib
import csv
import hashlib
import io
import json
import logging
import re
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from data_paths import DATA_DIR, data_path
from manillen_core.data_helpers import (
    load_pairing_counts,
    load_pairing_records,
    load_reserve_assignments,
)
from manillen_core.score_helpers import (
    compute_standings,
    is_valid_game_score,
    load_scores,
    table_ranking,
)
from manillen_core.profile_helpers import (
    cumulative_season_standings,
    partner_overview,
    perfect_tables,
    player_games,
    ranking_history,
    recent_form,
    standing_position,
)
from manillen_core.reference_adapter import ReferenceAdapter
from manillen_core.reference_helpers import is_reserve_reference, name_key
from manillen_core.season_helpers import (
    MIN_GAMES_FOR_AWARD,
    compute_closed_season_awards,
    is_award_eligible,
    load_fixed_season_awards,
    compute_hall_of_fame,
    load_legacy_seasons,
    load_seasons,
)


LOGGER = logging.getLogger(__name__)

SCORESHEET_TEMPLATE = "Scorebladen.xlsx"
SCORESHEET_DIR = "scoresheets"
# The only non-JSON files a snapshot may hold (checked by build_static_site).
SCORESHEET_PATH = re.compile(r"scoresheets/\d{4}-\d{2}-\d{2}\.xlsx")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
_CORE_DATE = re.compile(
    rb"(<dcterms:(created|modified)\b[^>]*>)[^<]*(</dcterms:\2>)"
)


def _normalized_workbook(content, play_date):
    """Rewrite an .xlsx with fixed times, so equal sheets give equal bytes.

    openpyxl stamps the save time in the zip entries and in
    ``docProps/core.xml``; without this every publication check would see a
    new buildId.
    """
    stamp = f"{play_date}T00:00:00Z".encode("ascii")
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(content)) as source, zipfile.ZipFile(
        buffer, "w", compression=zipfile.ZIP_DEFLATED
    ) as target:
        for entry in source.infolist():
            data = source.read(entry.filename)
            if entry.filename == "docProps/core.xml":
                data = _CORE_DATE.sub(
                    lambda match: match.group(1) + stamp + match.group(3), data
                )
            info = zipfile.ZipInfo(entry.filename, date_time=_FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            target.writestr(info, data)
    return buffer.getvalue()


def _scoresheets(data_dir, history_path, play_dates, assignments):
    """The filled scorebladen of ``play_dates`` as ``{date: xlsx bytes}``.

    Uses the same template and code as the Scorebladen tab, in a temporary
    directory: nothing is written into the datastore. Without a template (or
    openpyxl) there are no sheets; a playday whose sheets cannot be made is
    skipped with a warning, so publishing goes on.
    """
    template = Path(data_dir) / SCORESHEET_TEMPLATE
    play_dates = sorted(d for d in play_dates if _ISO_DATE.fullmatch(d))
    if not play_dates or not template.is_file():
        return {}
    try:
        from manillen_functions import fill_scorebladen_from_history
    except ImportError as error:
        LOGGER.warning("Scorebladen niet toegevoegd: %s", error)
        return {}
    sheets = {}
    with tempfile.TemporaryDirectory(prefix="manillen-scoresheets-") as temporary:
        for play_date in play_dates:
            reserves = assignments.get(play_date, {})
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    path = fill_scorebladen_from_history(
                        play_date=play_date,
                        history_filename=str(history_path),
                        template_filename=str(template),
                        output_dir=temporary,
                        reserve1=reserves.get("Reserve 1"),
                        reserve2=reserves.get("Reserve 2"),
                        reserve3=reserves.get("Reserve 3"),
                    )
            except (OSError, ValueError, KeyError) as error:
                LOGGER.warning("Scorebladen van %s niet toegevoegd: %s", play_date, error)
                continue
            sheets[play_date] = _normalized_workbook(Path(path).read_bytes(), play_date)
    return sheets


def _season_key(season):
    return quote(str(season), safe="-_.~")


def _player_slug(name):
    # The beheer-app refuses names whose key another player uses (R-12).
    return name_key(name) or "speler"


def _team_players(value):
    return [token.strip() for token in str(value).split("|") if token.strip()]


def _player_profile(
    name,
    season_by_date,
    hall_of_fame,
    scores,
    all_history,
    assignments,
    cumulative_standings,
):
    seasons = {}
    total = {
        "wins": 0,
        "losses": 0,
        "gamesPlayed": 0,
        "pointsFor": 0,
        "pointsAgainst": 0,
    }
    awards = []
    for row in hall_of_fame:
        if row.get("Player") == name:
            for award in ("Gold", "Silver", "Bronze", "RedLantern"):
                count = row.get(award, 0)
                if count:
                    awards.append({"award": award, "count": count})

    def season_entry(season):
        return seasons.setdefault(season, {
            "season": season,
            "gamesPlayed": 0,
            "wins": 0,
            "losses": 0,
            "pointsFor": 0,
            "pointsAgainst": 0,
            "playdays": {},
        })

    # Only playdays with scores count as attended: a playday that is already
    # divided into tables but not yet played must not raise the count.
    played_dates = {row["Date"] for row in scores}
    for row in all_history:
        play_date = row["Date"]
        if play_date not in played_dates:
            continue
        date_assignments = assignments.get(play_date, {})
        players_present = {
            date_assignments.get(player, player)
            for player in row["Players"]
        }
        if name not in players_present:
            continue
        entry = season_entry(season_by_date.get(play_date, "onbekend"))
        locations = entry["playdays"].setdefault(play_date, set())
        if row.get("Location"):
            locations.add(row["Location"])

    games = player_games(name, scores)
    for game in games:
        entry = season_entry(season_by_date.get(game["date"], "onbekend"))
        for target in (entry, total):
            target["gamesPlayed"] += 1
            target["wins" if game["won"] else "losses"] += 1
            target["pointsFor"] += game["pointsFor"]
            target["pointsAgainst"] += game["pointsAgainst"]

    season_rows = []
    attended_dates = set()
    for season, values in sorted(seasons.items(), key=lambda item: item[0]):
        games_played = values["gamesPlayed"]
        playdays = [
            {
                "date": play_date,
                "locations": sorted(locations, key=str.casefold),
            }
            for play_date, locations in sorted(values["playdays"].items())
        ]
        attended_dates.update(values["playdays"])
        season_row = {
            "season": season,
            "gamesPlayed": games_played,
            "wins": values["wins"],
            "losses": values["losses"],
            "pointsFor": values["pointsFor"],
            "pointsAgainst": values["pointsAgainst"],
            "pointDiff": values["pointsFor"] - values["pointsAgainst"],
            "winRate": round(values["wins"] / games_played, 3) if games_played else 0.0,
            "playdaysAttended": len(playdays),
            "playdays": playdays,
        }
        season_standings = cumulative_standings.get(season)
        if season_standings:
            final_standings = season_standings[-1][1]
            place = standing_position(final_standings, name)
            if place is not None:
                season_row["rank"] = place
                season_row["rankedPlayers"] = len(final_standings)
        season_rows.append(season_row)
    return {
        "name": name,
        "slug": _player_slug(name),
        "playdaysAttended": len(attended_dates),
        "gamesPlayed": total["gamesPlayed"],
        "wins": total["wins"],
        "losses": total["losses"],
        "pointsFor": total["pointsFor"],
        "pointsAgainst": total["pointsAgainst"],
        "pointDiff": total["pointsFor"] - total["pointsAgainst"],
        "winRate": round(total["wins"] / total["gamesPlayed"], 3) if total["gamesPlayed"] else 0.0,
        "perfectTables": perfect_tables(games),
        "awards": awards,
        "seasons": season_rows,
        "rankingHistory": ranking_history(name, cumulative_standings),
        "recentForm": recent_form(games),
        "partners": partner_overview(games, assignments),
    }


def _standings_rows(rows, pool_players):
    """Standings for the site; ``eligible`` marks who can get a medal (R-16)."""
    return [
        {
            "player": row["player"],
            "wins": row["wins"],
            "gamesPlayed": row["games_played"],
            "pointsFor": row["points_for"],
            "pointsAgainst": row["points_against"],
            "pointDiff": row["point_diff"],
            "eligible": is_award_eligible(row, pool_players, MIN_GAMES_FOR_AWARD),
        }
        for row in rows
    ]


def _resolved_team_players(value, assignments):
    names = [name.strip() for name in value.split("|") if name.strip()]
    return " | ".join(
        f"{assignments.get(name, name)}*"
        if is_reserve_reference(name)
        else name
        for name in names
    )


def _season_snapshot(
    season,
    season_number,
    status,
    pool_size,
    history_path,
    scores_path,
    assignments_path,
    all_history,
    all_scores,
    assignments,
    pool_players=(),
):
    season_history = (
        all_history
        if season is None
        else [row for row in all_history if row["Season"] == season]
    )
    season_dates = sorted({row["Date"] for row in season_history}, reverse=True)
    playdays = []
    for play_date in season_dates:
        table_records = sorted(
            (row for row in season_history if row["Date"] == play_date),
            key=lambda row: row["Table"],
        )
        date_assignments = assignments.get(play_date, {})
        tables = []
        for record in table_records:
            players = [
                f"{date_assignments.get(player, player)}*"
                if is_reserve_reference(player)
                else player
                for player in record["Players"]
            ]
            ranking = table_ranking(
                players,
                [
                    row for row in all_scores
                    if row["Date"] == play_date and row["Table"] == record["Table"]
                ],
                assignments,
            )
            tables.append({
                "table": record["Table"],
                "players": players,
                "location": record["Location"],
                **ranking,
            })
        location = next(
            (record["Location"] for record in table_records if record["Location"]),
            "",
        )
        day_standings = compute_standings(
            str(scores_path),
            play_date=play_date,
            season=season,
            history_filename=str(history_path),
            reserve_assignments_filename=str(assignments_path),
        )
        playdays.append({
            "date": play_date,
            # Lets the all-seasons view link a W-L result to the right season.
            "season": next(
                (record["Season"] for record in table_records if record["Season"]),
                season or "",
            ),
            "location": location,
            "playersPresent": len({
                player
                for record in table_records
                for player in record["Players"]
            }),
            "tables": tables,
            "standings": _standings_rows(day_standings, pool_players),
        })

    season_scores = [
        {
            "date": row["Date"],
            "table": row["Table"],
            "game": row["Game"],
            "team1Players": _resolved_team_players(
                row["Team1Players"],
                assignments.get(row["Date"], {}),
            ),
            "team2Players": _resolved_team_players(
                row["Team2Players"],
                assignments.get(row["Date"], {}),
            ),
            "team1Score": row["Team1Score"],
            "team2Score": row["Team2Score"],
            "validScore": is_valid_game_score(
                row["Team1Score"], row["Team2Score"],
            ),
        }
        for row in all_scores
        if row["Date"] in season_dates
    ]
    season_scores.sort(
        key=lambda row: (row["date"], -row["table"], -row["game"]),
        reverse=True,
    )

    return {
        "season": season or "all",
        "seasonNumber": season_number,
        "status": status,
        "poolSize": pool_size,
        "standings": _standings_rows(compute_standings(
            str(scores_path),
            season=season,
            history_filename=str(history_path),
            reserve_assignments_filename=str(assignments_path),
        ), pool_players),
        "playdays": playdays,
        "scores": season_scores,
        "legacyPlaydays": [],
        "awards": {
            field: "" for field in ("Gold", "Silver", "Bronze", "RedLantern")
        },
    }


def build_snapshot(data_dir):
    """Build deterministic JSON-serializable derived data from a CSV directory."""
    data_dir = Path(data_dir).resolve()
    adapter = ReferenceAdapter(data_dir)
    pairings_path = data_path("pairings.csv", data_dir)
    history_path = data_path("pairings_history.csv", data_dir)
    scores_path = data_path("scores_history.csv", data_dir)
    assignments_path = data_path("reserve_assignments.csv", data_dir)
    seasons_path = data_path("seasons.csv", data_dir)
    legacy_seasons_path = data_dir / "seasons_history.csv"
    legacy_playdays_path = data_dir / "seasons_playdays_legacy.csv"

    players = adapter.player_pool()
    seasons = load_seasons(seasons_path)
    active = [season for season in seasons if season["Status"] == "actief"]
    if len(active) != 1:
        raise ValueError("Er moet precies één actief seizoen zijn.")
    active_season = active[0]["Season"]
    legacy_seasons = load_legacy_seasons(
        legacy_seasons_path,
        legacy_playdays_path,
        adapter,
    )
    current_seasons = {
        row["Season"]: row for row in seasons
    }
    legacy_by_label = {
        row["Season"]: row for row in legacy_seasons
    }
    all_labels = set(current_seasons) | set(legacy_by_label)
    all_history = load_pairing_records(history_path)
    all_scores = load_scores(scores_path)
    season_by_date = {row["Date"]: row["Season"] for row in all_history}
    assignments = {}
    for row in all_history:
        assignments.setdefault(row["Date"], {})
    for play_date, values in load_reserve_assignments(assignments_path).items():
        assignments.setdefault(play_date, {}).update({
            adapter.player_name(slot): adapter.player_name(reference)
            for slot, reference in values.items()
        })

    tool_awards = dict(compute_closed_season_awards(
        seasons_path,
        scores_path,
        history_path,
        players,
        MIN_GAMES_FOR_AWARD,
    ))
    # Awards fixed when the season was closed win over a new computation with
    # today's pool (review R-06); only seasons without them are computed.
    for label, awards in load_fixed_season_awards(seasons_path, adapter).items():
        if label in tool_awards:
            tool_awards[label] = awards
    season_payloads = {}
    season_index = []
    for label in sorted(
        all_labels,
        key=lambda name: (
            current_seasons.get(name, {}).get(
                "SeasonNumber", legacy_by_label.get(name, {}).get("SeasonNumber", 0)
            ),
            name,
        ),
    ):
        current = current_seasons.get(label)
        legacy = legacy_by_label.get(label)
        season_number = (
            current["SeasonNumber"] if current else legacy["SeasonNumber"]
        )
        status = current["Status"] if current else "legacy"
        pool_size = len(players) if current else legacy["Pool"]
        payload = _season_snapshot(
            label,
            season_number,
            status,
            pool_size,
            history_path,
            scores_path,
            assignments_path,
            all_history,
            all_scores,
            assignments,
            players,
        )
        if legacy:
            payload["legacyPlaydays"] = [
                {
                    "date": row.get("Date", ""),
                    "location": row.get("Location", ""),
                    "playersPresent": row.get("PlayersPresent", ""),
                }
                for row in legacy["Playdays"]
            ]
            for field in ("Gold", "Silver", "Bronze", "RedLantern"):
                payload["awards"][field] = legacy[field]
        payload["awards"].update(tool_awards.get(label, {}))
        season_payloads[label] = payload
        season_index.append({
            "season": label,
            "seasonNumber": season_number,
            "status": status,
            "poolSize": pool_size,
            "hasIndividualData": bool(
                payload["playdays"] or payload["scores"]
            ),
        })

    partner_rows = []
    for player1, player2, count in load_pairing_counts(str(pairings_path)):
        player1, player2 = sorted(
            (player1, player2),
            key=str.casefold,
        )
        partner_rows.append({
            "player1": player1,
            "player2": player2,
            "count": count,
        })
    partner_rows.sort(
        key=lambda row: (
            -row["count"],
            row["player1"].casefold(),
            row["player2"].casefold(),
        )
    )
    hall_of_fame = compute_hall_of_fame(
        players,
        legacy_seasons_path,
        tuple(sorted(tool_awards.items())),
        adapter,
    )
    all_season_payload = _season_snapshot(
        None,
        0,
        "all",
        len(players),
        history_path,
        scores_path,
        assignments_path,
        all_history,
        all_scores,
        assignments,
        players,
    )
    all_season_payload["awards"] = {
        field: "" for field in ("Gold", "Silver", "Bronze", "RedLantern")
    }
    cumulative_standings = cumulative_season_standings(
        all_scores,
        season_by_date,
        set(current_seasons),
        assignments,
    )

    def build_profile(player_name):
        return _player_profile(
            player_name,
            season_by_date,
            hall_of_fame,
            all_scores,
            all_history,
            assignments,
            cumulative_standings,
        )

    profile_names = set(players)
    profile_names.update(row["Player"] for row in hall_of_fame)
    profile_names.update(
        player for row in all_history for player in row["Players"]
    )
    profile_names.update(
        player
        for row in all_scores
        for team in (row["Team1Players"], row["Team2Players"])
        for player in _team_players(team)
    )
    profile_names.update(
        player
        for row in partner_rows
        for player in (row["player1"], row["player2"])
    )
    files = {
        "players.json": players,
        "pairings.json": partner_rows,
        "hall-of-fame.json": hall_of_fame,
    }
    # Profile URLs use the player's name (``#/speler/bruno``). Only when two
    # different players share a name slug do both get a stable suffix from
    # their PlayerID (``jan-8m53x``). ID files stay available so links that
    # were shared with an ID keep working.
    profiles = {}
    for player in sorted(profile_names, key=str.casefold):
        if is_reserve_reference(player):
            continue
        player_id = adapter.find_player_id(player)
        canonical_name = (
            adapter.player_name(player_id) if player_id is not None else player
        )
        profile_key = (
            ("id", player_id)
            if adapter.is_versioned and player_id is not None
            else ("name", canonical_name.casefold())
        )
        profiles.setdefault(profile_key, canonical_name)

    aliases = []
    if adapter.is_versioned:
        aliases_path = adapter.data_dir / "player_aliases.csv"
        with aliases_path.open("r", encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                player_id = row["PlayerID"]
                profiles.setdefault(("id", player_id), adapter.player_name(player_id))
                aliases.append((row["Alias"], ("id", player_id)))

    slug_owners = {}
    for profile_key, canonical_name in profiles.items():
        slug_owners.setdefault(_player_slug(canonical_name), []).append(profile_key)

    def _route_suffix(profile_key):
        kind, value = profile_key
        if kind == "id":
            return value.split("_", 1)[-1]
        return hashlib.sha256(value.encode("utf-8")).hexdigest()[:5]

    profile_routes = {}
    route_owner = {}
    for profile_key, canonical_name in sorted(
        profiles.items(), key=lambda item: (item[1].casefold(), item[0])
    ):
        slug = _player_slug(canonical_name)
        route = (
            slug
            if len(slug_owners[slug]) == 1
            else f"{slug}-{_route_suffix(profile_key)}"
        )
        if route_owner.get(route, profile_key) != profile_key:
            raise ValueError(f"Player profile route collision: {route}")
        route_owner[route] = profile_key
        if len(slug_owners[slug]) == 1:
            profile_routes[slug] = route
        profile = build_profile(canonical_name)
        profile["slug"] = route
        files[f"players/{route}.json"] = profile
        if profile_key[0] == "id":
            files[f"players/{profile_key[1]}.json"] = profile

    routes_by_key = {key: route for route, key in route_owner.items()}
    for alias, profile_key in aliases:
        alias_slug = _player_slug(alias)
        route = routes_by_key[profile_key]
        owners = slug_owners.get(alias_slug, [])
        if profile_key in owners and len(owners) > 1:
            continue  # ambiguous name: only the suffixed routes exist
        if any(owner != profile_key for owner in owners) or (
            route_owner.get(alias_slug, profile_key) != profile_key
        ):
            # An older alias with another player's link (R-12): that link
            # keeps going to the other player; publishing goes on.
            LOGGER.warning(
                "Player profile link %s belongs to another player; alias route skipped.",
                alias_slug,
            )
            continue
        profile_routes[alias_slug] = route
        if alias_slug != route:
            files[f"players/{alias_slug}.json"] = files[f"players/{route}.json"]

    files["player-routes.json"] = profile_routes

    # Scorebladen for the active season's playdays without any score yet, so
    # they can be printed from the site before the playday.
    scored_dates = {row["Date"] for row in all_scores}
    open_dates = {
        row["Date"]
        for row in all_history
        if row["Season"] == active_season and row["Date"] not in scored_dates
    }
    for play_date, content in _scoresheets(
        data_dir, history_path, open_dates, assignments
    ).items():
        relative = f"{SCORESHEET_DIR}/{play_date}.xlsx"
        files[relative] = content
        reference = {
            "file": relative,
            "sha256": hashlib.sha256(content).hexdigest(),
        }
        for payload in (season_payloads.get(active_season), all_season_payload):
            for day in payload["playdays"] if payload else ():
                if day["date"] == play_date:
                    day["scoresheet"] = dict(reference)

    for label, payload in season_payloads.items():
        files[f"seasons/{_season_key(label)}.json"] = payload
    files["seasons/all.json"] = all_season_payload
    manifest = {
        "schemaVersion": 1,
        "generatedAt": None,
        "buildId": None,
        "activeSeason": active_season,
        "seasons": season_index,
    }
    return manifest, files


def _build_id(files):
    """Content hash of the snapshot files: equal data gives an equal id.

    Scorebladen (bytes) count through the SHA-256 in their playday's JSON.
    """
    content = json.dumps(
        {path: value for path, value in files.items() if not isinstance(value, bytes)},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(content).hexdigest()[:16]


def snapshot_build_id(data_dir):
    """The buildId a publication of ``data_dir`` would get, without writing."""
    return _build_id(build_snapshot(data_dir)[1])


def generate_snapshot(data_dir, output_dir, generated_at=None):
    """Write a fresh JSON snapshot directory and return its manifest."""
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Snapshot output directory must be empty: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest, files = build_snapshot(data_dir)
    manifest["buildId"] = _build_id(files)
    manifest["generatedAt"] = (
        generated_at
        or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    )
    files["manifest.json"] = manifest
    for relative_path, value in files.items():
        path = output_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            path.write_bytes(value)
            continue
        path.write_text(
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ) + "\n",
            encoding="utf-8",
        )
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate a derived JSON snapshot for the static Manillen mirror."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="new, empty directory for the generated snapshot",
    )
    args = parser.parse_args(argv)
    manifest = generate_snapshot(args.data_dir, args.output)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
