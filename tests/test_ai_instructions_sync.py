"""The AI instructions in .github (Copilot) and .claude (Claude Code) must match."""

from sync_ai_instructions import ROOT, check, convert_rule, sync

RULE = """---
description: "Use when changing the mirror."
name: "Public Mirror"
applyTo:
  - "site/**"
  - "manillen_core/**"
---

# Public mirror guidance

- Keep it read-only.
"""


def test_repository_github_and_claude_instructions_are_in_sync():
    problems = check(ROOT)
    assert problems == [], (
        "Run `python sync_ai_instructions.py --from github` (or --from claude): "
        + "; ".join(problems)
    )


def test_scope_key_round_trips_between_tools():
    claude = convert_rule(RULE, "github")
    assert "paths:\n  - \"site/**\"" in claude
    assert "applyTo" not in claude
    assert claude.split("---\n", 2)[2] == RULE.split("---\n", 2)[2]
    assert convert_rule(claude, "claude") == RULE


def test_sync_in_both_directions_without_deleting(tmp_path):
    (tmp_path / ".github" / "instructions").mkdir(parents=True)
    (tmp_path / ".github" / "skills" / "demo").mkdir(parents=True)
    (tmp_path / ".github" / "copilot-instructions.md").write_text("# Algemeen\n", encoding="utf-8")
    (tmp_path / ".github" / "instructions" / "mirror.instructions.md").write_text(
        RULE.replace("\n", "\r\n"), encoding="utf-8", newline="",
    )
    (tmp_path / ".github" / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: \"Demo\"\n---\n\nBody\n", encoding="utf-8",
    )
    assert len(check(tmp_path)) == 3

    sync("github", tmp_path)
    assert check(tmp_path) == []
    assert "paths:" in (tmp_path / ".claude" / "rules" / "mirror.md").read_text(encoding="utf-8")

    new_rule = tmp_path / ".claude" / "rules" / "extra.md"
    new_rule.write_text(RULE.replace("applyTo", "paths").replace("mirror", "extra"), encoding="utf-8")
    assert check(tmp_path) == ["missing: .github/instructions/extra.instructions.md"]
    sync("claude", tmp_path)
    assert check(tmp_path) == []
    assert "applyTo:" in (
        tmp_path / ".github" / "instructions" / "extra.instructions.md"
    ).read_text(encoding="utf-8")

    (tmp_path / ".github" / "skills" / "demo" / "SKILL.md").unlink()
    assert check(tmp_path) == ["missing: .github/skills/demo/SKILL.md"]
    assert (tmp_path / ".claude" / "skills" / "demo" / "SKILL.md").is_file()
