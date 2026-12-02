"""Keep the AI instructions for GitHub Copilot (.github) and Claude Code (.claude) in sync.

Pairs:
  .github/copilot-instructions.md            <-> .claude/rules/project.md
  .github/instructions/<name>.instructions.md <-> .claude/rules/<name>.md
  .github/skills/<name>/SKILL.md              <-> .claude/skills/<name>/SKILL.md

Copilot scopes instructions with ``applyTo``; Claude Code uses ``paths``.
Everything else (other front matter and the body) is kept identical.

Usage:
  python sync_ai_instructions.py --check          # exit 1 when out of sync
  python sync_ai_instructions.py --from github    # after editing .github
  python sync_ai_instructions.py --from claude    # after editing .claude

Files are never deleted; a file missing on one side is reported by --check.
Standard library only.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GITHUB_GENERAL = Path(".github/copilot-instructions.md")
CLAUDE_GENERAL = Path(".claude/rules/project.md")
GITHUB_INSTRUCTIONS = Path(".github/instructions")
CLAUDE_RULES = Path(".claude/rules")
GITHUB_SKILLS = Path(".github/skills")
CLAUDE_SKILLS = Path(".claude/skills")
SCOPE_KEYS = {"github": "applyTo", "claude": "paths"}


def _read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _split_front_matter(text):
    """Return (list of (key, value_or_list), body); value lists keep raw items."""
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return None, text
    entries = []
    for line in text[4:end].split("\n"):
        if not line.strip():
            continue
        if line.startswith((" ", "\t")) and line.strip().startswith("- "):
            if not entries or not isinstance(entries[-1][1], list):
                raise ValueError(f"Unsupported front matter line: {line!r}")
            entries[-1][1].append(line.strip()[2:])
            continue
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"Unsupported front matter line: {line!r}")
        value = value.strip()
        entries.append((key.strip(), value if value else []))
    return entries, text[end + len("\n---\n"):]


def _join_front_matter(entries, body):
    lines = ["---"]
    for key, value in entries:
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines.extend(f"  - {item}" for item in value)
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines) + "\n" + body


def convert_rule(text, source):
    """Rename the scope key from one tool's convention to the other's."""
    target = "claude" if source == "github" else "github"
    entries, body = _split_front_matter(text)
    if entries is None:
        return text
    entries = [
        (SCOPE_KEYS[target] if key == SCOPE_KEYS[source] else key, value)
        for key, value in entries
    ]
    return _join_front_matter(entries, body)


def pairs(root=ROOT):
    """Yield (github_path, claude_path, kind) for every file on either side."""
    root = Path(root)
    yield root / GITHUB_GENERAL, root / CLAUDE_GENERAL, "copy"
    names = {
        path.name.removesuffix(".instructions.md")
        for path in (root / GITHUB_INSTRUCTIONS).glob("*.instructions.md")
    } | {
        path.stem
        for path in (root / CLAUDE_RULES).glob("*.md")
        if path.name != CLAUDE_GENERAL.name
    }
    for name in sorted(names):
        yield (
            root / GITHUB_INSTRUCTIONS / f"{name}.instructions.md",
            root / CLAUDE_RULES / f"{name}.md",
            "rule",
        )
    skills = {
        path.parent.name for path in (root / GITHUB_SKILLS).glob("*/SKILL.md")
    } | {
        path.parent.name for path in (root / CLAUDE_SKILLS).glob("*/SKILL.md")
    }
    for name in sorted(skills):
        yield (
            root / GITHUB_SKILLS / name / "SKILL.md",
            root / CLAUDE_SKILLS / name / "SKILL.md",
            "copy",
        )


def _expected(source_text, kind, source):
    return convert_rule(source_text, source) if kind == "rule" else source_text


def check(root=ROOT):
    """Return a list of human-readable problems; empty when in sync."""
    problems = []
    for github_path, claude_path, kind in pairs(root):
        missing = [path for path in (github_path, claude_path) if not path.is_file()]
        if missing:
            problems.extend(
                f"missing: {path.relative_to(root).as_posix()}" for path in missing
            )
            continue
        if _expected(_read(github_path), kind, "github") != _read(claude_path):
            problems.append(
                "out of sync: "
                f"{github_path.relative_to(root).as_posix()} <-> "
                f"{claude_path.relative_to(root).as_posix()}"
            )
    return problems


def sync(source, root=ROOT):
    """Write the other side from ``source`` ('github' or 'claude'); return written paths."""
    written = []
    for github_path, claude_path, kind in pairs(root):
        source_path, target_path = (
            (github_path, claude_path) if source == "github" else (claude_path, github_path)
        )
        if not source_path.is_file():
            continue
        content = _expected(_read(source_path), kind, source)
        if target_path.is_file() and _read(target_path) == content:
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(content, encoding="utf-8", newline="\n")
        written.append(target_path)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="report differences, exit 1 if any")
    group.add_argument("--from", dest="source", choices=("github", "claude"),
                       help="copy this side to the other side")
    args = parser.parse_args(argv)
    if args.check:
        problems = check()
        for problem in problems:
            print(problem)
        print("AI-instructies in sync." if not problems else "Niet in sync.")
        return 1 if problems else 0
    for path in sync(args.source):
        print(f"bijgewerkt: {path.relative_to(ROOT).as_posix()}")
    problems = check()
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
