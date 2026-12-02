"""Static checks for the mobile score entry of the writable app (Fase 7A)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_score_entry_script_validates_and_keeps_drafts():
    script = (ROOT / "www" / "score_entry.js").read_text(encoding="utf-8")
    # F7-07: the same rules as the server, shown per game while typing.
    assert "Gelijke scores zijn niet toegestaan." in script
    assert "Geen van beide scores is 101 of hoger." in script
    assert "Gebruik gehele getallen vanaf 0." in script
    # F7-09: drafts per playday survive a reload or dropped connection.
    assert '"manillen-score-draft:"' in script
    assert "localStorage" in script
    # Shiny triggers output events through jQuery.
    assert 'jQuery?.(document).on("shiny:value"' in script


def test_app_offers_save_and_publish_without_erasing_reserve_names():
    app_source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert '"save_and_publish"' in app_source
    assert "@reactive.event(input.save_and_publish)" in app_source
    # Publishing only saves reserve names when the Scorebladen inputs exist.
    assert "rendered_reserve_assignments(play_date) if play_date else None" in app_source
    assert "SCORE_ENTRY_JS" in app_source
    assert "score_validation" not in app_source
