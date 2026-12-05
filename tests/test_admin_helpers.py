"""Beheer-app helpers (Fase 7B): start screen focus and publication status."""
import io
import json
from pathlib import Path

import pytest

from manillen_core import admin_helpers
from manillen_core.admin_helpers import (
    configuration_label,
    fetch_live_build_id,
    focus_playday,
    long_date_label,
    public_site_url,
    publication_state,
    publication_text,
)


def test_public_site_url_is_derived_from_the_publication_repository():
    assert public_site_url({"GITHUB_REPOSITORY": "NubroDR/manillen"}) == "https://nubrodr.github.io/manillen/"
    assert public_site_url({"GITHUB_REPOSITORY": "Owner/owner.github.io"}) == "https://owner.github.io/"
    assert public_site_url({
        "GITHUB_REPOSITORY": "NubroDR/manillen",
        "PUBLIC_SITE_URL": "https://example.org/manillen",
    }) == "https://example.org/manillen/"


@pytest.mark.parametrize("environment", [
    {},
    {"GITHUB_REPOSITORY": "no-slash"},
    {"GITHUB_REPOSITORY": "a/b/c"},
    {"GITHUB_REPOSITORY": "owner/<script>"},
    {"PUBLIC_SITE_URL": "javascript:alert(1)"},
])
def test_public_site_url_is_none_when_not_configured_or_unsafe(environment):
    assert public_site_url(environment) is None


def test_focus_playday_prefers_today_then_next_then_last():
    dates = ["2026-10-10", "2026-11-14", "2026-12-12"]
    assert focus_playday(dates, "2026-11-14") == ("2026-11-14", "today")
    assert focus_playday(dates, "2026-11-20") == ("2026-12-12", "next")
    assert focus_playday(dates, "2027-01-01") == ("2026-12-12", "last")
    assert focus_playday([], "2026-11-14") == (None, None)


def test_long_date_label_is_dutch():
    assert long_date_label("2026-12-02") == "woensdag 2 december 2026"
    assert long_date_label("geen datum") == "geen datum"


def test_publication_state_compares_build_ids():
    assert publication_state("abc", "abc") == "live"
    assert publication_state("abc", "def") == "outdated"


def test_fetch_live_build_id_reads_the_manifest_without_cache(monkeypatch):
    requested = []

    def fake_urlopen(request, timeout):
        requested.append(request.full_url)
        return io.BytesIO(json.dumps({"buildId": "131dd2bc8edd97ab"}).encode("utf-8"))

    monkeypatch.setattr(admin_helpers, "urlopen", fake_urlopen)
    assert fetch_live_build_id("https://example.org/site/") == "131dd2bc8edd97ab"
    assert requested[0].startswith("https://example.org/site/data/manifest.json?check=")


def test_fetch_live_build_id_rejects_a_manifest_without_build_id(monkeypatch):
    monkeypatch.setattr(
        admin_helpers, "urlopen", lambda request, timeout: io.BytesIO(b"{}")
    )
    with pytest.raises(ValueError):
        fetch_live_build_id("https://example.org/site/")


def test_publication_text_tells_local_problems_from_an_unreachable_site():
    """R-18: a local data problem is not reported as a network problem."""
    local, live = publication_text({"status": "local_error", "detail": "seasons.csv, rij 3."})
    assert not live
    assert "lokale gegevens kloppen niet" in local and "seasons.csv, rij 3." in local
    assert "internet" not in local

    offline, live = publication_text({"status": "error"})
    assert not live
    assert "niet bereikbaar" in offline and "internetverbinding" in offline


def test_github_configuration_errors_are_dutch_and_say_where_to_fix(monkeypatch):
    from github_publish import GitHubPublishError, _github_config

    for name in ("GITHUB_TOKEN", "GITHUB_REPOSITORY", "GITHUB_WORKFLOW"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(GitHubPublishError, match="niet ingesteld op de NAS.*Portainer"):
        _github_config()
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setenv("GITHUB_REPOSITORY", "geen-schuine-streep")
    monkeypatch.setenv("GITHUB_WORKFLOW", "publish-mirror.yml")
    with pytest.raises(GitHubPublishError, match="eigenaar/repository"):
        _github_config()


def test_the_date_field_has_a_dutch_tooltip_and_calendar():
    """R-18: no "Date format: yyyy-mm-dd" from Shiny's default."""
    source = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
    assert "ui.input_date(" in source and source.count("ui.input_date(") == 1
    assert 'language="nl"' in source and "Datum als jjjj-mm-dd" in source



def test_layout_labels_say_how_often_players_were_together():
    """R-25: no bare "score 0" for the organiser."""
    assert configuration_label(0, 0) == "Beste indeling (niemand speelde al samen)"
    assert configuration_label(2, 3) == "Alternatief 2 (max. 3× al samen)"


def test_the_reserve_count_text_uses_the_plural():
    source = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
    assert "reserve nodig`" not in source
    assert "'reserve' : 'reserves'" in source

