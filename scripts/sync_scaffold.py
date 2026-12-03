#!/usr/bin/env python3
"""Compare a repo's scaffold tooling against the newest project-scaffold release.

A repo instantiated from project-scaffold records where it came from in a
five-line `SCAFFOLD-VERSION` marker. This script reads that marker, fetches
the newest released tag, and classifies every shared file so an agent can
propose a scoped upgrade instead of guessing.

Files are classified because not everything upstream ships should be copied
blindly:

    REPLACE_SAFE     upstream owns it; copy when the local copy is unmodified
    MERGE            shared config (opencode.jsonc); merge, never overwrite
    NEVER            project-owned prose/config; compare only, never write
    DELETE_CANDIDATE upstream removed it; report it, never delete

Usage:
    sync_scaffold.py [--check | --print-diff | --apply --yes] [options]

Dependencies: Python 3 stdlib only.
"""

from __future__ import annotations

from pathlib import Path

UPSTREAM_SLUG = "f43d/project-scaffold"
MARKER = "SCAFFOLD-VERSION"
MARKER_KEYS = ("upstream", "version", "ref", "template", "instantiated")

REPLACE_SAFE = "REPLACE_SAFE"
MERGE = "MERGE"
NEVER = "NEVER"
DELETE_CANDIDATE = "DELETE_CANDIDATE"
UNMANAGED = "UNMANAGED"

# Exact-path overrides win over the prefix rules below, so a project-owned
# file can be protected even when it lives under a shared directory.
_EXACT = {
    "CLAUDE.md": REPLACE_SAFE,
    "scripts/end-of-day.py": REPLACE_SAFE,
    "scripts/check_rules_sync.py": REPLACE_SAFE,
    "scripts/sync_scaffold.py": REPLACE_SAFE,
    "opencode.jsonc": MERGE,
    "AGENTS.md": NEVER,
    "README.md": NEVER,
    "CHANGELOG.md": NEVER,
    "scripts/push-with-pat.sh": DELETE_CANDIDATE,
}
_SAFE_PREFIXES = (".opencode/agents/", ".opencode/commands/", ".opencode/skills/")
_NEVER_PREFIXES = ("docs/", ".github/")


def parse_marker(text: str) -> dict[str, str]:
    """Parse `key=value` marker text; raise ValueError if any key is missing.

    A partial marker is treated as damage, not as defaults: guessing the
    pinned version would make the comparison silently wrong.
    """
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        fields[key.strip()] = value.strip()
    missing = [k for k in MARKER_KEYS if k not in fields]
    if missing:
        raise ValueError(f"{MARKER} missing keys: {', '.join(missing)}")
    return fields


def read_marker(root: Path) -> dict[str, str]:
    """Read `<root>/SCAFFOLD-VERSION`; raise OSError or ValueError on damage."""
    return parse_marker((Path(root) / MARKER).read_text())


def classify(rel: str) -> str:
    """Return the sync class for a repo-relative POSIX path."""
    rel = rel.replace("\\", "/")
    if rel in _EXACT:
        return _EXACT[rel]
    if rel.startswith(_SAFE_PREFIXES):
        return REPLACE_SAFE
    if rel.startswith(_NEVER_PREFIXES):
        return NEVER
    return UNMANAGED


if __name__ == "__main__":
    raise SystemExit("sync_scaffold: CLI lands in the next task")