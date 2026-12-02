"""Beheer-app helpers (Fase 7B): start screen focus and publication status."""
import io
import json

import pytest

from manillen_core import admin_helpers
from manillen_core.admin_helpers import (
    fetch_live_build_id,
    focus_playday,
    long_date_label,
    public_site_url,
    publication_state,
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
