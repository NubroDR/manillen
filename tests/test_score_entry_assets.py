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
    # R-09: a draft remembers the saved value it was typed over, is offered as
    # a choice when that value changed, and expires after two days.
    assert "base: input.defaultValue" in script
    assert "draft.base !== input.defaultValue" in script
    assert "2 * 24 * 60 * 60 * 1000" in script
    assert "Op een ander toestel is intussen" in script
    # R-23: changed games without 101 are confirmed once before saving.
    assert "gamesWithout101" in script and "stopImmediatePropagation" in script
    app_source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert 'data_draft_choice="mine"' in app_source
    assert 'data_score_confirm="yes"' in app_source


def test_app_offers_save_and_publish_without_erasing_reserve_names():
    app_source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert '"save_and_publish"' in app_source
    assert "@reactive.event(input.save_and_publish)" in app_source
    # Publishing never saves reserve names (R-03); see tests/test_speelavond.py.
    assert "Publishing never saves reserve names" in app_source
    assert "SCORE_ENTRY_JS" in app_source
    assert "score_validation" not in app_source


def test_beheer_app_shares_the_public_site_look():
    css = (ROOT / "www" / "manillen.css").read_text(encoding="utf-8")
    shell = (ROOT / "www" / "admin_shell.js").read_text(encoding="utf-8")
    app_source = (ROOT / "app.py").read_text(encoding="utf-8")
    # Same tokens and dark theme as site/styles.css; no external font request.
    assert "--accent: #0f6e67;" in css and ':root[data-theme="dark"]' in css
    assert "fonts.googleapis.com" not in css
    # Same theme storage key as the public site; Bootstrap follows the theme.
    assert '"manillen-theme"' in shell and "data-bs-theme" in shell
    assert "ADMIN_SHELL_JS" in app_source and "THEME_BOOT_JS" in app_source
    assert "navigation-toggle" in app_source
