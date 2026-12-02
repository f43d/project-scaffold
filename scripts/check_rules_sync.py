#!/usr/bin/env python3
"""Keep the repo-root AGENTS.md as the single source of truth for AI rules.

Other AI tools (Lingma, Trae, etc.) read their own rule files instead of
AGENTS.md. This script keeps a small set of tool-specific copies in sync with
the root AGENTS.md so every tool reads the same rules.

The root AGENTS.md is treated as a plain Markdown body (no frontmatter of its
own). Each target copy may carry YAML frontmatter of the form:

    ---
    <yaml>
    ---
    <body>

Frontmatter is preserved (or added for brand-new copies); only the body is
replaced so the copy always matches AGENTS.md.

Usage:
    check_rules_sync.py [--copy | --fix] [--help]

Modes:
    (no flags)   read-only check
    --copy       write all target copies to match AGENTS.md
    --fix        alias for --copy
    --help       print this help and exit

Exit codes:
    0  no drift: every existing copy is in sync (missing-only is fine)
    1  at least one existing copy is in drift
    2  usage or IO error (AGENTS.md unreadable, unknown flag, write failure)

Dependencies: Python 3 stdlib only.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

# The script lives in <repo>/scripts/, so the repo root is its parent dir.
REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_PATH = REPO_ROOT / "AGENTS.md"

FRONTMATTER_OPEN = "---\n"


@dataclass(frozen=True)
class Target:
    """A rule-file copy to keep in sync with the root AGENTS.md."""

    rel_path: str        # path relative to the repo root
    new_frontmatter: str  # minimal YAML for a brand-new copy (no '---' lines)


# Default list of tool-specific copies. Edit here to add/remove targets.
DEFAULT_TARGETS: tuple[Target, ...] = (
    Target(".lingma/rules/agents.md", "description: synced from AGENTS.md"),
    Target(".trae/rules/project_rules.md", "rules: AGENTS.md"),
)

USAGE = """\
usage: check_rules_sync.py [--copy | --fix] [--help]

Keep the repo-root AGENTS.md as the single source of truth for AI rules and
sync it to tool-specific rule-file copies.

arguments:
  (none)     read-only check; print OK / DRIFT / MISSING per target
  --copy     write all target copies to match AGENTS.md
  --fix      alias for --copy
  --help     show this help and exit

exit codes:
  0  no drift (every existing copy in sync; missing-only is fine)
  1  at least one existing copy is in drift
  2  usage or IO error
"""


def split_frontmatter(content: str) -> tuple[str | None, str]:
    """Return (frontmatter_yaml, body) for a rule file.

    frontmatter_yaml is None when the content has no leading `---` block
    (including the common case of a bare body). The body is everything after
    the closing `---` line, returned verbatim.
    """
    if content.startswith(FRONTMATTER_OPEN):
        rest = content[len(FRONTMATTER_OPEN):]
        end = rest.find("\n---\n")
        if end != -1:
            yaml = rest[:end]
            body = rest[end + len("\n---\n"):]
            return yaml, body
    return None, content


def load_agents_body() -> str:
    """Read the root AGENTS.md body, raising OSError if unreadable."""
    return AGENTS_PATH.read_text()


def check(targets: tuple[Target, ...], agents_body: str) -> int:
    """Read-only check. Returns 0 in sync, 1 if any existing copy drifted."""
    drifted = False
    for target in targets:
        path = REPO_ROOT / target.rel_path
        if not path.exists():
            print(f"MISSING {target.rel_path}")
            continue
        _, body = split_frontmatter(path.read_text())
        if body == agents_body:
            print(f"OK  {target.rel_path}")
        else:
            print(f"DRIFT {target.rel_path}")
            drifted = True
    return 1 if drifted else 0


def sync(targets: tuple[Target, ...], agents_body: str) -> int:
    """Write every target copy to match AGENTS.md. Returns 0 on success."""
    for target in targets:
        path = REPO_ROOT / target.rel_path
        if path.exists():
            yaml, _ = split_frontmatter(path.read_text())
            if yaml is not None:
                # Existing frontmatter is preserved; only the body changes.
                new_content = f"---\n{yaml}\n---\n{agents_body}"
                note = "preserved frontmatter"
            else:
                # No frontmatter on this copy: write the body alone.
                new_content = agents_body
                note = "wrote body (no frontmatter to preserve)"
        else:
            # Brand-new copy: create parent dirs and add minimal frontmatter.
            new_content = (
                f"---\n{target.new_frontmatter}\n---\n{agents_body}"
            )
            note = "created with minimal frontmatter"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new_content)
        print(f"WROTE {target.rel_path} ({note})")
    return 0


def parse_args(argv: list[str]) -> tuple[bool, bool, list[str]]:
    """Return (copy_mode, show_help, positionals)."""
    copy_mode = False
    positionals: list[str] = []
    for arg in argv:
        if arg in ("--copy", "--fix"):
            copy_mode = True
        elif arg in ("--help", "-h"):
            return copy_mode, True, []
        elif arg.startswith("-"):
            sys.stderr.write(f"error: unknown flag: {arg}\n")
            return copy_mode, False, ["__usage_error__"]
        else:
            positionals.append(arg)
    return copy_mode, False, positionals


def main(argv: list[str]) -> int:
    copy_mode, show_help, positionals = parse_args(argv)

    if show_help:
        print(USAGE, end="")
        return 0
    if positionals:
        if "__usage_error__" not in positionals:
            sys.stderr.write(f"error: unexpected argument: {positionals[0]}\n")
        print(USAGE, end="", file=sys.stderr)
        return 2

    try:
        agents_body = load_agents_body()
    except OSError as exc:
        sys.stderr.write(f"error: cannot read {AGENTS_PATH}: {exc}\n")
        return 2

    try:
        if copy_mode:
            return sync(DEFAULT_TARGETS, agents_body)
        return check(DEFAULT_TARGETS, agents_body)
    except OSError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))