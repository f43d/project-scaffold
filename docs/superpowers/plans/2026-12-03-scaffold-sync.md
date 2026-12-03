# Scaffold Sync Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give every repo built on project-scaffold a standing, on-demand way to detect it is behind upstream and see a scoped diff of shared tooling, without ever overwriting project-specific rules.

**Architecture:** Add a five-line `SCAFFOLD-VERSION` marker plus one stdlib-only script, `scripts/sync_scaffold.py`, that compares a repo's shared files against the newest released tag and prints a classified report (`--check`), a patch (`--print-diff`), or applies only provably-unmodified files (`--apply --yes`). Existing repos get the marker and a prose protocol block in `AGENTS.md`; new repos inherit both through `templates/agents/` and `/bootstrap`.

**Tech Stack:** Python 3.11+ stdlib only (`urllib.request`, `tarfile`, `difflib`, `pathlib`, `hashlib`, `unittest`), Markdown, git.

**Spec:** `docs/superpowers/specs/2026-12-03-scaffold-sync-design.md`

## Global Constraints

- Stdlib only. No third-party imports, no `pip install`.
- Exit codes: `0` current and clean · `1` drift · `2` usage/IO/network/malformed-marker error · `3` behind newest release.
- Marker keys, exactly: `upstream`, `version`, `ref`, `template`, `instantiated` (five `key=value` lines).
- Upstream slug: `f43d/project-scaffold`. Code is fetched only from a tag, never from `main`; `main` is read only to discover the newest version.
- Root `AGENTS.md` stays <= 150 lines and every backticked path must exist.
- Never print, store, or commit a PAT or any secret; push via deploy key only.
- `--apply` is add-or-replace only: it never deletes, never writes `MERGE` or `NEVER` files.
- `.github/**` is `NEVER` — project CI commands differ and must not be replaced.
- Downstream repo edits stay uncommitted (approved decision).

## Review Focus

- `--check` in a repo whose marker says `ref=vendored` — must not crash, must not answer OK; it reports the pin as unknown and still diffs against the newest tree.
- Offline or 404 upstream — must exit `2` and write nothing.
- `--apply` where a `REPLACE_SAFE` file was locally customized — must report `CUSTOMIZED` and skip, not clobber.
- `--apply` where the repo has extra local skills/agents — must leave them in place and report `EXTRA`.
- A malformed or missing `SCAFFOLD-VERSION` key — must exit `2` rather than guess.
- A tag whose tarball predates the script — must report `MISSING` for `scripts/sync_scaffold.py`, not pass silently.

---

### Task 1: Version marker + changelog + integrity assertion

**Files:**
- Create: `SCAFFOLD-VERSION`
- Modify: `CHANGELOG.md` (newest heading, above `## [v3.0.0]`)
- Test: `tests/test_scaffold_integrity.py` (add one test to `ScaffoldIntegrityTest`)

**Interfaces:**
- Produces: the file `SCAFFOLD-VERSION` whose `version=` value downstream scripts and Task 2's parser read.

- [ ] **Step 1: Write the failing test**

```python
    def test_scaffold_version_marker_matches_changelog(self):
        marker = ROOT / "SCAFFOLD-VERSION"
        self.assertTrue(marker.exists(), "SCAFFOLD-VERSION missing")
        fields = dict(
            line.split("=", 1) for line in marker.read_text().splitlines() if "=" in line
        )
        self.assertEqual(
            set(fields),
            {"upstream", "version", "ref", "template", "instantiated"},
        )
        headings = re.findall(r"^## \[v([0-9.]+)\]", (ROOT / "CHANGELOG.md").read_text(), re.M)
        self.assertTrue(headings, "no versioned CHANGELOG heading found")
        self.assertEqual(fields["version"], headings[0], "marker version != newest CHANGELOG")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest tests.test_scaffold_integrity -v`
Expected: FAIL with `SCAFFOLD-VERSION missing`.

- [ ] **Step 3: Create the marker and the changelog entry**

`SCAFFOLD-VERSION`:

```
upstream=f43d/project-scaffold
version=3.1.0
ref=v3.1.0
template=generic
instantiated=2026-12-03
```

`CHANGELOG.md`, inserted directly under the intro line `All notable changes ...`:

```markdown
## [v3.1.0] — 2026-12-03

Downstream update channel: `SCAFFOLD-VERSION` marker + `scripts/sync_scaffold.py`.

- **Added** `SCAFFOLD-VERSION` — five-line marker recording upstream, pinned version/ref, template, and date.
- **Added** `scripts/sync_scaffold.py` — `--check` / `--print-diff` / `--apply --yes`, classified by file.
- **Added** a `## Scaffold provenance & update check` block to every `templates/agents/` starter.
- **Changed** `/bootstrap` to write `SCAFFOLD-VERSION` for a newly scaffolded repo.
- **Removed** the PAT push fallback from the seven migrated downstream repos.

Full reasoning: `docs/SCAFFOLD-EVOLUTION.md` (§v3.1).
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m unittest tests.test_scaffold_integrity -v`
Expected: PASS (10 tests).

- [ ] **Step 5: Commit**

```bash
git add SCAFFOLD-VERSION CHANGELOG.md tests/test_scaffold_integrity.py
git commit -m "feat(scaffold): add SCAFFOLD-VERSION marker + v3.1.0 changelog"
```

---

### Task 2: Marker parsing and file classification

**Files:**
- Create: `scripts/sync_scaffold.py`
- Test: `tests/test_sync_scaffold.py`

**Interfaces:**
- Produces: `parse_marker(text: str) -> dict[str, str]`, `read_marker(root: Path) -> dict[str, str]`, `classify(rel: str) -> str`, constants `REPLACE_SAFE`, `MERGE`, `NEVER`, `DELETE_CANDIDATE`, `UNMANAGED`, `MARKER_KEYS`.

- [ ] **Step 1: Write the failing tests**

```python
import tempfile
import unittest
from pathlib import Path

from scripts import sync_scaffold as s


class MarkerAndClassifyTest(unittest.TestCase):
    def test_parse_marker_returns_all_keys(self):
        text = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                "template=python\ninstantiated=2026-12-03\n")
        self.assertEqual(s.parse_marker(text)["template"], "python")

    def test_parse_marker_rejects_missing_key(self):
        with self.assertRaises(ValueError):
            s.parse_marker("upstream=f43d/project-scaffold\nversion=3.1.0\n")

    def test_classify_shared_and_project_files(self):
        self.assertEqual(s.classify("scripts/end-of-day.py"), s.REPLACE_SAFE)
        self.assertEqual(s.classify(".opencode/commands/resume.md"), s.REPLACE_SAFE)
        self.assertEqual(s.classify("opencode.jsonc"), s.MERGE)
        self.assertEqual(s.classify("AGENTS.md"), s.NEVER)
        self.assertEqual(s.classify("docs/HANDOFF.md"), s.NEVER)
        self.assertEqual(s.classify(".github/workflows/ci.yml"), s.NEVER)
        self.assertEqual(s.classify("scripts/push-with-pat.sh"), s.DELETE_CANDIDATE)
        self.assertEqual(s.classify("app/page.tsx"), s.UNMANAGED)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_sync_scaffold -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts'`. Run the tests from the repo root so `scripts.sync_scaffold` resolves as an implicit namespace package; no `__init__.py` is needed.

- [ ] **Step 3: Implement the module skeleton**

Create `scripts/sync_scaffold.py` with a module docstring (mirroring `check_rules_sync.py`'s docstring style), `from __future__ import annotations`, and:

```python
UPSTREAM_SLUG = "f43d/project-scaffold"
MARKER = "SCAFFOLD-VERSION"
MARKER_KEYS = ("upstream", "version", "ref", "template", "instantiated")

REPLACE_SAFE = "REPLACE_SAFE"
MERGE = "MERGE"
NEVER = "NEVER"
DELETE_CANDIDATE = "DELETE_CANDIDATE"
UNMANAGED = "UNMANAGED"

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
    """Parse key=value marker text; raise ValueError unless all five keys exist."""


def read_marker(root: Path) -> dict[str, str]:
    """Read <root>/SCAFFOLD-VERSION; raise ValueError/OSError on absence or damage."""


def classify(rel: str) -> str:
    """Return the class for a repo-relative POSIX path."""
```

`classify` checks `_EXACT`, then `_SAFE_PREFIXES` -> `REPLACE_SAFE`, then `_NEVER_PREFIXES` -> `NEVER`, else `UNMANAGED`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_sync_scaffold -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_scaffold.py tests/test_sync_scaffold.py
git commit -m "feat(scaffold): add sync_scaffold marker parser and file classifier"
```

---

### Task 3: Comparison, report, and `--check` exit codes

**Files:**
- Modify: `scripts/sync_scaffold.py`
- Test: `tests/test_sync_scaffold.py`

**Interfaces:**
- Produces: `Finding` dataclass (`rel: str`, `status: str`, `detail: str = ""`), statuses `OK`, `DRIFT`, `CUSTOMIZED`, `MISSING`, `EXTRA`, `BEHIND`, `AT`; `version_key(v: str) -> tuple[int, ...]`; `iter_shared(root: Path) -> list[str]`; `compare(local_root, newest_root, pin_root) -> list[Finding]`; `render(findings) -> str`; `main(argv) -> int`.

- [ ] **Step 1: Write the failing tests**

```python
class CompareTest(unittest.TestCase):
    def _tree(self, files: dict[str, str]) -> Path:
        d = Path(tempfile.mkdtemp())
        for rel, body in files.items():
            p = d / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        return d

    def test_compare_flags_drift_missing_and_extra(self):
        local = self._tree({"scripts/end-of-day.py": "old\n",
                            ".opencode/skills/mine/SKILL.md": "local only\n"})
        newest = self._tree({"scripts/end-of-day.py": "new\n",
                             "scripts/sync_scaffold.py": "new\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, pin_root=None)}
        self.assertEqual(got["scripts/end-of-day.py"], s.DRIFT)
        self.assertEqual(got[".opencode/skills/mine/SKILL.md"], s.EXTRA)
        self.assertNotIn("scripts/sync_scaffold.py", got)  # missing upstream file is MISSING, see next test

    def test_compare_reports_missing_when_absent_locally(self):
        local = self._tree({})
        newest = self._tree({"scripts/sync_scaffold.py": "new\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, pin_root=None)}
        self.assertEqual(got["scripts/sync_scaffold.py"], s.MISSING)

    def test_compare_reports_customized_when_it_differs_from_pin(self):
        local = self._tree({"scripts/end-of-day.py": "mine\n"})
        newest = self._tree({"scripts/end-of-day.py": "v3.1\n"})
        pin = self._tree({"scripts/end-of-day.py": "v3.0\n"})
        got = {f.rel: f.status for f in s.compare(local, newest, pin)}
        self.assertEqual(got["scripts/end-of-day.py"], s.CUSTOMIZED)

    def test_version_key_orders_numerically(self):
        self.assertLess(s.version_key("3.1.0"), s.version_key("3.10.0"))

    def test_check_exits_three_when_behind(self):
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=3.0.0\nref=v3.0.0\ntemplate=generic\ninstantiated=2026-12-02\n",
                            "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n",
                             "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 3)

    def test_check_exits_zero_when_current_and_clean(self):
        marker = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                  "template=generic\ninstantiated=2026-12-03\n")
        local = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 0)

    def test_check_reports_drift_for_vendored_pin(self):
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=2.x-unknown\nref=vendored\ntemplate=python\ninstantiated=2026-11-14\n",
                            "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n",
                             "scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 1)

    def test_check_exits_two_on_malformed_marker(self):
        marker = "upstream=f43d/project-scaffold\nversion=3.1.0\n"  # ref/template/instantiated missing
        local = self._tree({"SCAFFOLD-VERSION": marker, "scripts/end-of-day.py": "x\n"})
        newest = self._tree({"scripts/end-of-day.py": "x\n"})
        self.assertEqual(s.main(["--check", "--root", str(local), "--from", str(newest)]), 2)

    def test_check_exits_two_when_from_dir_is_unreadable(self):
        marker = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
                  "template=generic\ninstantiated=2026-12-03\n")
        local = self._tree({"SCAFFOLD-VERSION": marker})
        self.assertEqual(s.main(["--check", "--root", str(local),
                                 "--from", str(local / "does-not-exist")]), 2)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_sync_scaffold -v`
Expected: FAIL with `AttributeError: module 'scripts.sync_scaffold' has no attribute 'compare'`.

- [ ] **Step 3: Implement comparison and reporting**

Rules to encode:
- `iter_shared(root)` returns repo-relative POSIX paths for every `REPLACE_SAFE`/`MERGE`/`NEVER`/`DELETE_CANDIDATE` file present in `root` (walk `root`, filter by `classify`).
- `compare` unions `iter_shared(local)` and `iter_shared(newest)`. For each `MERGE`/`NEVER` file return `OK`/`DRIFT` only when both sides exist; skip absent-both.
- For `REPLACE_SAFE`: absent locally -> `MISSING`; equal to newest -> `OK`; differs and (pin is `None` or differs from pin) -> `CUSTOMIZED`; differs but equals pin -> `DRIFT`.
- Any `DELETE_CANDIDATE` present locally -> `DELETE_CANDIDATE`.
- `render` prints one `STATUS rel` line per finding, sorted by status then rel, plus a final summary line.
- `main --check`: `--from <dir>` bypasses network; otherwise read `--upstream-ref` (or the upstream `SCAFFOLD-VERSION` from `main`) and download the tarball into a temp dir via `urllib.request` + `tarfile`.
- Exit `3` if `version_key(local.version) < version_key(newest.version)`, else `1` if any non-`OK`/`EXTRA` finding, else `0`; exit `2` on `ValueError`/`OSError`/`URLError`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_sync_scaffold -v`
Expected: PASS (12 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_scaffold.py tests/test_sync_scaffold.py
git commit -m "feat(scaffold): compare shared files against newest release with exit codes"
```

---

### Task 4: `--print-diff` and safe `--apply`

**Files:**
- Modify: `scripts/sync_scaffold.py`
- Test: `tests/test_sync_scaffold.py`

**Interfaces:**
- Produces: `print_diff(findings, local_root, newest_root) -> int`; `apply(findings, local_root, newest_root, pin_root, force: bool) -> int`; `bump_marker(local_root: Path, newest_marker: dict[str, str]) -> None`.

- [ ] **Step 1: Write the failing tests**

```python
class ApplyTest(unittest.TestCase):
    MARKER = ("upstream=f43d/project-scaffold\nversion=3.1.0\nref=v3.1.0\n"
              "template=python\ninstantiated=2026-12-03\n")

    def _tree(self, files):
        d = Path(tempfile.mkdtemp())
        for rel, body in files.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(body)
        return d

    def test_apply_refuses_without_yes(self):
        local = self._tree({"SCAFFOLD-VERSION": self.MARKER})
        newest = self._tree({"scripts/sync_scaffold.py": "new\n"})
        self.assertEqual(s.main(["--apply", "--root", str(local), "--from", str(newest)]), 2)
        self.assertFalse((local / "scripts/sync_scaffold.py").exists())

    def test_apply_skips_customized_and_never_files(self):
        local = self._tree({"SCAFFOLD-VERSION": self.MARKER,
                            "scripts/end-of-day.py": "mine\n",
                            "AGENTS.md": "project rules\n",
                            "docs/HANDOFF.md": "project handoff\n"})
        newest = self._tree({"scripts/end-of-day.py": "new\n", "AGENTS.md": "upstream\n",
                             "docs/HANDOFF.md": "upstream\n", "scripts/check_rules_sync.py": "new\n"})
        pin = self._tree({"scripts/end-of-day.py": "old\n"})
        self.assertEqual(s.main(["--apply", "--yes", "--root", str(local),
                                 "--from", str(newest), "--from-pin", str(pin)]), 1)
        self.assertEqual((local / "scripts/end-of-day.py").read_text(), "mine\n")
        self.assertEqual((local / "AGENTS.md").read_text(), "project rules\n")
        self.assertTrue((local / "scripts/check_rules_sync.py").exists())

    def test_apply_never_deletes_extra_files(self):
        local = self._tree({"SCAFFOLD-VERSION": self.MARKER,
                            ".opencode/skills/mine/SKILL.md": "mine\n"})
        newest = self._tree({"scripts/sync_scaffold.py": "new\n"})
        s.main(["--apply", "--yes", "--root", str(local), "--from", str(newest)])
        self.assertTrue((local / ".opencode/skills/mine/SKILL.md").exists())

    def test_apply_bumps_marker_and_preserves_template(self):
        local = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                            "version=3.0.0\nref=v3.0.0\ntemplate=python\ninstantiated=2026-12-02\n"})
        newest = self._tree({"SCAFFOLD-VERSION": "upstream=f43d/project-scaffold\n"
                             "version=3.1.0\nref=v3.1.0\ntemplate=generic\ninstantiated=2026-12-03\n"})
        s.main(["--apply", "--yes", "--root", str(local), "--from", str(newest)])
        got = s.read_marker(local)
        self.assertEqual(got["version"], "3.1.0")
        self.assertEqual(got["ref"], "v3.1.0")
        self.assertEqual(got["template"], "python")
        self.assertEqual(got["instantiated"], "2026-12-02")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.test_sync_scaffold -v`
Expected: FAIL with `AttributeError: module 'scripts.sync_scaffold' has no attribute 'apply'`.

- [ ] **Step 3: Implement diff and apply**

Rules to encode:
- `--print-diff`: `difflib.unified_diff` per `DRIFT`/`MISSING` file, headed by the rel path; writes nothing; exit like `--check`.
- `--apply` without `--yes` -> exit `2`, print the required flag, write nothing.
- `--apply` uses `pin_root`: without `--from-pin` (or a resolvable `ref` tag) only `MISSING` files are written; `CUSTOMIZED` is skipped unless `--force`.
- Writes `REPLACE_SAFE` only; `MERGE`/`NEVER` are printed as skipped.
- After any write, `bump_marker` updates `version`/`ref` from the newest marker and preserves `template` and `instantiated`.
- Exit `1` if anything was skipped, `0` if everything is current.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.test_sync_scaffold -v` and `python3 -m unittest discover -s tests -v`
Expected: PASS, 26 tests total.

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_scaffold.py tests/test_sync_scaffold.py
git commit -m "feat(scaffold): add --print-diff and guarded --apply with marker bump"
```

---

### Task 5: Templates, bootstrap, and scaffold self-docs

**Files:**
- Modify: `templates/agents/AGENTS.generic.md`, `AGENTS.python.md`, `AGENTS.typescript-web.md`, `AGENTS.data-scripts.md`
- Modify: `.opencode/commands/bootstrap.md` (new step after step 3)
- Modify: `AGENTS.md` (On-Demand Documentation line)
- Modify: `docs/DECISIONS.md`
- Test: `tests/test_scaffold_integrity.py`

**Interfaces:**
- Consumes: `SCAFFOLD-VERSION` (Task 1) and `scripts/sync_scaffold.py` (Task 2).

- [ ] **Step 1: Write the failing test**

```python
    def test_every_template_carries_the_provenance_block(self):
        templates = sorted((ROOT / "templates" / "agents").glob("AGENTS.*.md"))
        self.assertTrue(templates)
        for f in templates:
            self.assertIn("## Scaffold provenance & update check", f.read_text(), f"{f.name}")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest tests.test_scaffold_integrity -v`
Expected: FAIL on all four templates.

- [ ] **Step 3: Insert the block and update bootstrap**

Insert this section into each template directly after the intro line(s), before the first `##`:

```markdown
## Scaffold provenance & update check
Instantiated from `f43d/project-scaffold`; pinned in `SCAFFOLD-VERSION`.
Before changing `AGENTS.md`, `opencode.jsonc`, `.opencode/`, or `scripts/` — or whenever the user
asks about scaffold updates — run `python3 scripts/sync_scaffold.py --check` if it exists.
If it does not: download the source tarball for the newest release, read `CHANGELOG.md`, and diff
by hand. Shared files are `.opencode/agents|commands|skills/*`, `scripts/end-of-day.py`,
`scripts/check_rules_sync.py`, `scripts/sync_scaffold.py`, `CLAUDE.md`, and `opencode.jsonc`
(merge only). Never write `AGENTS.md` prose, `docs/`, `README.md`, `CHANGELOG.md`, `.github/`, or
project code. Propose a patch, never auto-apply, and wait for approval.
```

`bootstrap.md`, after step 3: write `SCAFFOLD-VERSION` with `upstream=f43d/project-scaffold`, the
`version`/`ref` from the scaffold's own marker, the chosen `template` name, and today's date; copy
`scripts/sync_scaffold.py` in.

`AGENTS.md` On-Demand line: add `SCAFFOLD-VERSION` and `scripts/sync_scaffold.py` (both exist).

`docs/DECISIONS.md`: one entry — "Downstream update channel: marker + classified script diff;
prose protocol (A) for pre-v3 repos, script (B) for v3+; rejected `curl | python3`."

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest discover -s tests -v`
Expected: PASS (27 tests).

- [ ] **Step 5: Commit**

```bash
git add templates/agents/ .opencode/commands/bootstrap.md AGENTS.md docs/DECISIONS.md tests/test_scaffold_integrity.py
git commit -m "docs(scaffold): ship provenance block in templates and bootstrap marker"
```

---

### Task 6: Migrate the seven downstream repos (working tree only)

**Files (each repo):** `AGENTS.md`, `SCAFFOLD-VERSION` (new), `scripts/push-with-pat.sh` (delete)
**Files (conditional):** `docs/OPERATIONS.md`, `docs/DECISIONS.md`,
`.opencode/commands/call-it-a-day.md`, `README.md`

**Interfaces:**
- Consumes: the block text from Task 5 and the marker keys from Task 1.

| Repo | `template=` | PAT script | Insert block before | Extra edits |
|---|---|---|---|---|
| `openstock` | `typescript-web` | delete | `## The mental model (four layers)` | `docs/OPERATIONS.md` push example |
| `vela` | `typescript-web` | delete | same | `docs/OPERATIONS.md`, `README.md` layout |
| `tradingview` | `python` | delete | same | `docs/OPERATIONS.md`, `call-it-a-day.md` |
| `ibkr-skill` | `python` | delete | same | `call-it-a-day.md` |
| `tradingagents` | `python` | none | same | `docs/DECISIONS.md` entry only |
| `futu-skill` | `python` | none | `## Skill stack` | `docs/DECISIONS.md` entry only |
| `daily_stock_analysis` | `python` | none | `## 1. 硬规则` | Chinese block; branch `hk-reports` |

- [ ] **Step 1: Apply the block and marker to all seven**

For each repo: insert the Task 5 block (Chinese variant for `daily_stock_analysis`), write
`SCAFFOLD-VERSION` with `version=2.x-unknown`, `ref=vendored`, the table's `template`, and today's
date.

Chinese block for `daily_stock_analysis`:

```markdown
## 脚手架来源与更新检查
本仓库源自 `f43d/project-scaffold`，版本固定记录在 `SCAFFOLD-VERSION`。
在修改 `AGENTS.md`、`opencode.jsonc`、`.opencode/` 或 `scripts/` 之前，或用户询问脚手架更新时，
若存在则运行 `python3 scripts/sync_scaffold.py --check`；否则下载最新发行版源码包，阅读
`CHANGELOG.md` 后人工比对。共享文件为 `.opencode/agents|commands|skills/*`、
`scripts/end-of-day.py`、`scripts/check_rules_sync.py`、`scripts/sync_scaffold.py`、`CLAUDE.md`
及 `opencode.jsonc`（仅合并）。绝不改写 `AGENTS.md` 正文、`docs/`、`README.md`、
`CHANGELOG.md`、`.github/` 或项目代码。只提交补丁建议，不自动应用，等待确认。
```

- [ ] **Step 2: Delete the PAT script and repoint every reference**

Delete `scripts/push-with-pat.sh` in `openstock`, `vela`, `tradingview`, `ibkr-skill`. Replace each
reference with the deploy-key flow (`git push` with `core.sshCommand` already configured). Leave
`openstock/.worktrees/hk-heatmap/` untouched.

- [ ] **Step 3: Add the per-repo decisions entry**

Append one line to each `docs/DECISIONS.md`: PAT push path removed in favour of the deploy key;
scaffold provenance block added.

- [ ] **Step 4: Verify no references remain and no repo is dirty beyond intent**

```bash
for d in openstock vela tradingview ibkr-skill tradingagents futu-skill daily_stock_analysis; do
  grep -rn "push-with-pat" "$d" --exclude-dir=.worktrees --exclude-dir=.git || true
  git -C "$d" status --short --branch
done
```
Expected: no `push-with-pat` hits outside `.worktrees/`; each repo shows only the intended
modified/untracked files, no commits created.

- [ ] **Step 5: Print the handoff summary**

For each repo print `git status --short`, the diff stat, and a suggested commit message:
`docs(scaffold): add provenance marker + block, drop PAT fallback`.

---

### Task 7: Publish the release

**Files:** none (git operations only)

- [ ] **Step 1: Confirm the full suite is green**

Run: `python3 -m unittest discover -s tests -v && python3 scripts/check_rules_sync.py`
Expected: all tests PASS; rules-sync reports `MISSING` for `.lingma`/`.trae` (acceptable, exit 0).

- [ ] **Step 2: Smoke-test the script offline against itself**

Run: `python3 scripts/sync_scaffold.py --check --from .`
Expected: exit `0`, every shared file `OK`.

- [ ] **Step 3: Push main**

```bash
git push origin main
```

- [ ] **Step 4: Tag after the feature commit**

```bash
git tag -a v3.1.0 -m "v3.1.0 — downstream update channel"
git push origin v3.1.0
```

- [ ] **Step 5: Verify the tag tarball contains the script**

```bash
tar -tzf <(curl -fsSL https://codeload.github.com/f43d/project-scaffold/tar.gz/refs/tags/v3.1.0) | grep -E 'sync_scaffold.py|SCAFFOLD-VERSION'
```
Expected: both paths listed under `project-scaffold-3.1.0/`.