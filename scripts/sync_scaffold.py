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

import re
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

UPSTREAM_SLUG = "f43d/project-scaffold"
MARKER = "SCAFFOLD-VERSION"
MARKER_KEYS = ("upstream", "version", "ref", "template", "instantiated")

REPLACE_SAFE = "REPLACE_SAFE"
MERGE = "MERGE"
NEVER = "NEVER"
DELETE_CANDIDATE = "DELETE_CANDIDATE"
UNMANAGED = "UNMANAGED"

OK = "OK"
DRIFT = "DRIFT"
CUSTOMIZED = "CUSTOMIZED"
MISSING = "MISSING"
EXTRA = "EXTRA"

RAW_MARKER_URL = f"https://raw.githubusercontent.com/{UPSTREAM_SLUG}/main/{MARKER}"
TARBALL_URL = f"https://codeload.github.com/{UPSTREAM_SLUG}/tar.gz/refs/tags/{{tag}}"
HTTP_TIMEOUT = 20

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

# Walking these makes a real repo scan unusably slow; none can hold shared files.
_SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".superpowers", ".worktrees"}

USAGE = """\
usage: sync_scaffold.py [--check | --print-diff | --apply --yes] [options]

Compare this repo's shared scaffold files against the newest release.

modes:
  --check            report per-file status (default); writes nothing
  --print-diff       unified diff for each drifted file; writes nothing
  --apply            write shared files that are safe to replace; needs --yes

options:
  --root DIR         local repo root (default: this script's repo)
  --from DIR         compare against a local upstream checkout (offline)
  --from-pin DIR     local copy of the pinned tag, for CUSTOMIZED detection
  --upstream-ref TAG compare against this tag instead of newest
  --force            with --apply, also replace CUSTOMIZED files
  --yes              confirm an --apply run
  --help             show this help and exit

exit codes:
  0  current and clean
  1  drift found
  2  usage, IO, network, or malformed-marker error
  3  behind the newest release
"""


@dataclass(frozen=True)
class Finding:
    """One classified file. `detail` carries the reason when it is not obvious."""

    rel: str
    status: str
    detail: str = ""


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


def version_key(version: str) -> tuple[int, ...]:
    """Numeric sort key; unparseable suffixes (e.g. `2.x-unknown`) just drop out."""
    return tuple(int(part) for part in re.findall(r"\d+", version))


def iter_shared(root: Path) -> list[str]:
    """Repo-relative POSIX paths of every shared file present under `root`."""
    root = Path(root)
    out: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in _SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if classify(rel) == UNMANAGED:
            continue
        out.append(rel)
    return out


def _same(a: Path, b: Path) -> bool:
    return a.read_bytes() == b.read_bytes()


def compare(local_root: Path, newest_root: Path, pin_root: Path | None = None) -> list[Finding]:
    """Classify every shared file between a local repo and an upstream tree."""
    local_root, newest_root = Path(local_root), Path(newest_root)
    local = set(iter_shared(local_root))
    newest = set(iter_shared(newest_root))
    pin_root = Path(pin_root) if pin_root is not None else None
    pinned = set(iter_shared(pin_root)) if pin_root is not None else set()

    findings: list[Finding] = []
    for rel in sorted(local | newest):
        klass = classify(rel)
        in_local, in_newest = rel in local, rel in newest

        if klass == DELETE_CANDIDATE:
            if in_local:
                findings.append(Finding(rel, DELETE_CANDIDATE, "upstream removed this file"))
            continue

        if klass == REPLACE_SAFE:
            if in_local and not in_newest:
                findings.append(Finding(rel, EXTRA, "not shipped upstream; left untouched"))
            elif not in_local:
                findings.append(Finding(rel, MISSING, "upstream ships it; repo lacks it"))
            elif _same(local_root / rel, newest_root / rel):
                findings.append(Finding(rel, OK))
            elif pin_root is None or (rel in pinned and _same(local_root / rel, pin_root / rel)):
                findings.append(Finding(rel, DRIFT, "unmodified since the pin"))
            else:
                findings.append(Finding(rel, CUSTOMIZED, "differs from the pinned copy"))
            continue

        # MERGE / NEVER: only meaningful when both sides exist, and never written.
        if in_local and in_newest:
            status = OK if _same(local_root / rel, newest_root / rel) else DRIFT
            findings.append(Finding(rel, status, f"{klass}: compare only"))
    return findings


def render(findings: list[Finding]) -> str:
    """Human-readable report: one line per finding plus a status tally."""
    lines = [
        f"{f.status:<16} {f.rel}" + (f"  # {f.detail}" if f.detail else "")
        for f in sorted(findings, key=lambda f: (f.status, f.rel))
    ]
    counts = Counter(f.status for f in findings)
    tally = ", ".join(f"{k}={counts[k]}" for k in sorted(counts)) or "no shared files"
    lines.append(f"summary: {tally}")
    return "\n".join(lines)


def _fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT) as response:
        return response.read()


def _download_tag(tag: str, dest: Path) -> Path:
    """Download a release tarball to `dest` and return the extracted tree root."""
    archive = dest / f"{tag}.tar.gz"
    archive.write_bytes(_fetch(TARBALL_URL.format(tag=tag)))
    with tarfile.open(archive, "r:gz") as handle:
        handle.extractall(dest)  # noqa: S202 - trusted upstream release archive
    roots = [p for p in dest.iterdir() if p.is_dir()]
    if len(roots) != 1:
        raise OSError(f"unexpected tarball layout for {tag}: {[p.name for p in roots]}")
    return roots[0]


def _newest_tag(upstream_ref: str | None) -> str:
    if upstream_ref:
        return upstream_ref
    return parse_marker(_fetch(RAW_MARKER_URL).decode())["ref"]


def _parse_args(argv: list[str]) -> tuple[dict[str, str], str, str | None]:
    """Return (options, mode, error)."""
    valued = {"--root", "--from", "--from-pin", "--upstream-ref"}
    flags = {"--check", "--print-diff", "--apply", "--yes", "--force", "--help", "-h"}
    opts: dict[str, str] = {}
    mode = "--check"
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in valued:
            if i + 1 >= len(argv):
                return opts, mode, f"{arg} needs a value"
            opts[arg] = argv[i + 1]
            i += 2
            continue
        if arg in flags:
            if arg in ("--check", "--print-diff", "--apply"):
                mode = arg
            else:
                opts[arg] = "1"
            i += 1
            continue
        return opts, mode, f"unknown argument: {arg}"
    if opts.get("--yes") and mode != "--apply":
        return opts, mode, "--yes only makes sense with --apply"
    return opts, mode, None


def main(argv: list[str]) -> int:
    opts, mode, error = _parse_args(argv)
    if "--help" in opts or "-h" in opts:
        print(USAGE, end="")
        return 0
    if error:
        sys.stderr.write(f"error: {error}\n")
        print(USAGE, end="", file=sys.stderr)
        return 2

    root = Path(opts.get("--root") or Path(__file__).resolve().parent.parent)
    try:
        local_marker = read_marker(root)
        if "--from" in opts:
            newest_root = Path(opts["--from"])
            if not newest_root.is_dir():
                raise OSError(f"upstream checkout not readable: {newest_root}")
        else:
            newest_root = _download_tag(_newest_tag(opts.get("--upstream-ref")),
                                        Path(tempfile.mkdtemp(prefix="scaffold-upstream-")))

        pin_root = None
        if "--from-pin" in opts:
            pin_root = Path(opts["--from-pin"])
            if not pin_root.is_dir():
                raise OSError(f"pinned checkout not readable: {pin_root}")
        elif "--from" not in opts and re.fullmatch(r"v\d[0-9.]*", local_marker["ref"]):
            # Only resolve the pin when we are online anyway; an offline run
            # cannot download it and must not fail for that reason.
            pin_root = _download_tag(local_marker["ref"],
                                     Path(tempfile.mkdtemp(prefix="scaffold-pin-")))

        newest_marker = read_marker(newest_root)
        findings = compare(root, newest_root, pin_root)
    except (ValueError, OSError, urllib.error.URLError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    if mode != "--check":
        sys.stderr.write(f"error: {mode} is not implemented yet\n")
        return 2

    print(render(findings))
    if version_key(local_marker["version"]) < version_key(newest_marker["version"]):
        print(f"BEHIND newest {newest_marker['version']} "
              f"(this repo: {local_marker['version']})")
        return 3
    return 1 if any(f.status not in (OK, EXTRA) for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))