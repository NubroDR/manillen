"""Helpers for the beheer-app (NAS): start screen and publication status.

The beheer-app no longer shows overviews; it only needs to know which playday
to focus on, how far that playday is, and whether the public site already
shows the current data.
"""

import json
import os
import re
import time
from datetime import date
from urllib.request import Request, urlopen

_REPOSITORY_PART = re.compile(r"^[A-Za-z0-9._-]+$")
_WEEKDAYS = ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")
_MONTHS = (
    "januari", "februari", "maart", "april", "mei", "juni", "juli",
    "augustus", "september", "oktober", "november", "december",
)


def script_json(value):
    """JSON for inside an inline ``<script>``: ``<``, ``>`` and ``&`` escaped.

    A name such as ``</script>`` then cannot end the script (review R-14);
    ``JSON.parse`` and JavaScript read the escapes as the same characters.
    """
    return (
        json.dumps(value, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def public_site_url(environ=None):
    """URL of the public site, or None when it cannot be determined.

    ``PUBLIC_SITE_URL`` wins; otherwise the GitHub Pages URL is derived from
    ``GITHUB_REPOSITORY`` (``owner/repo``), which the publication already uses.
    """
    environ = os.environ if environ is None else environ
    explicit = (environ.get("PUBLIC_SITE_URL") or "").strip()
    if explicit:
        if not explicit.startswith("https://"):
            return None
        return explicit if explicit.endswith("/") else explicit + "/"
    repository = (environ.get("GITHUB_REPOSITORY") or "").strip()
    parts = repository.split("/")
    if len(parts) != 2 or not all(_REPOSITORY_PART.match(part) for part in parts):
        return None
    owner, name = parts[0].lower(), parts[1]
    if name.lower() == f"{owner}.github.io":
        return f"https://{owner}.github.io/"
    return f"https://{owner}.github.io/{name}/"


def focus_playday(dates, today):
    """The playday the start screen shows, with its kind.

    Today's playday first, otherwise the next planned one, otherwise the most
    recent one. Returns ``(None, None)`` when there are no playdays.
    """
    dates = sorted(set(dates))
    if today in dates:
        return today, "today"
    future = [item for item in dates if item > today]
    if future:
        return future[0], "next"
    if dates:
        return dates[-1], "last"
    return None, None


def long_date_label(iso_date):
    """'woensdag 2 december 2026' for '2026-12-02'; the input when invalid."""
    try:
        value = date.fromisoformat(iso_date)
    except (TypeError, ValueError):
        return str(iso_date)
    return f"{_WEEKDAYS[value.weekday()]} {value.day} {_MONTHS[value.month - 1]} {value.year}"


def fetch_live_build_id(site_url, timeout=6):
    """buildId of the live public site's manifest.

    A query parameter avoids a cached manifest right after a publication.
    Raises OSError/ValueError when the site cannot be read.
    """
    request = Request(
        f"{site_url}data/manifest.json?check={int(time.time())}",
        headers={"Accept": "application/json", "User-Agent": "manillen-beheer"},
    )
    with urlopen(request, timeout=timeout) as response:
        manifest = json.loads(response.read().decode("utf-8"))
    build_id = manifest.get("buildId") if isinstance(manifest, dict) else None
    if not isinstance(build_id, str) or not build_id:
        raise ValueError("Manifest zonder buildId.")
    return build_id


def publication_state(local_build_id, live_build_id):
    """'live' when the public site shows the current data, else 'outdated'."""
    return "live" if local_build_id == live_build_id else "outdated"


def publication_text(state):
    """User-facing text for a publication check, and whether it is live."""
    state = state or {}
    status = state.get("status", "checking")
    if status == "unconfigured":
        return (
            "Het adres van de publieke site is niet ingesteld op de NAS "
            "(GITHUB_REPOSITORY in de stack in Portainer).",
            False,
        )
    if status == "local_error":
        return (
            "De lokale gegevens kloppen niet, dus de publieke site kan niet "
            f"bijgewerkt worden. {state.get('detail', '')}".strip(),
            False,
        )
    if status == "checking":
        return "Publieke site controleren…", False
    if status == "live":
        return (
            f"De publieke site toont de huidige gegevens (gegevensversie {state.get('live', '')}).",
            True,
        )
    if status == "outdated":
        if state.get("started"):
            return (
                "Publicatie gestart. De publieke site is meestal binnen enkele "
                "minuten bijgewerkt; controleer dan opnieuw.",
                False,
            )
        return (
            "De publieke site toont nog niet de laatste gegevens. "
            "Publiceer om ze bij te werken.",
            False,
        )
    return (
        "De publieke site is niet bereikbaar, dus de controle kon niet. "
        "Controleer de internetverbinding van de NAS en probeer opnieuw.",
        False,
    )


def configuration_label(index, score):
    """The choice label of a generated table layout (review R-25).

    ``score`` is the highest number of earlier games together of any two
    players at one table; the organiser reads it as "how often together".
    """
    name = "Beste indeling" if index == 0 else f"Alternatief {index}"
    if score <= 0:
        return f"{name} (niemand speelde al samen)"
    return f"{name} (max. {score}× al samen)"
