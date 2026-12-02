# Claude Code instructions for Manillen

`README.md` is the canonical project context; read it before a change.

The project rules load automatically from `.claude/rules/` (`project.md`
always; the others by their `paths`). Skills are in `.claude/skills/`.

These files are mirrored from `.github/` (GitHub Copilot) and must stay
identical: after editing either side run

    python sync_ai_instructions.py --from claude   # or --from github

in the same change. `tests/test_ai_instructions_sync.py` fails when the two
sides differ. Add new rules or skills on one side and sync them across.
