# Scaffold sync — provenance marker + update channel

Status: revised after builder check, awaiting approval
Date: 2026-12-03
Upstream: `f43d/project-scaffold`

## Intent

Repos instantiated from project-scaffold v1/v2 carry a vendored copy of the kit and have no way to
learn that v3 exists. v3 removed the PAT push fallback, split maintenance rules out of the
downstream template, tightened permissions, and added tests/CI. Downstream agents therefore keep
following stale rules, and four repos still ship a broad-token auth path v3 calls a leak risk.
They need a standing instruction to check upstream, plus a way to fetch and compare that does not
depend on the user remembering a special phrase.

## Goals

- Any agent session in a scaffold-derived repo can answer "am I on the newest scaffold?" on demand,
  and see a scoped diff of shared tooling against the **newest released tag**, not against its own
  pin. Comparing a repo to the tag it is already pinned to would always print OK and defeat the
  purpose.
- The instruction is durable (lives in `AGENTS.md`), costs nothing at session start (no automatic
  network call), and never applies changes on its own.
- Only shared tooling is proposed. Project-specific `AGENTS.md` content and docs prose are never
  overwritten.
- Future projects inherit the mechanism automatically; the 7 existing repos are migrated in one pass.
- `push-with-pat.sh` is gone from the active repos, with every reference repointed to the
  deploy-key flow.

## Non-goals

- Auto-pull, auto-merge, or dependency resolution.
- Periodic/background checks (cron, session-start hooks).
- Migrating project-specific docs prose or rewriting a project's `AGENTS.md`.
- Replacing shared files inside the 7 migrated repos. They get the check and the marker now; the
  actual file upgrade is a separate, opt-in `--apply` run per repo.
- Committing or pushing anything in the 7 downstream repos. Edits stay in the working tree for
  review, because two of them carry local state (`openstock` is 3 commits ahead,
  `daily_stock_analysis` is on branch `hk-reports`).

## Anti-goals

- Silently overwriting `AGENTS.md` or `docs/` content.
- `curl | python3` — executing unpinned remote code.
- Using `main` to change local behavior. `main` may be *read* to discover the newest tag; code is
  only ever fetched from that tag.

## Constraints

- Must work in old repos with zero new vendored code.
- Scaffold conventions: stdlib-only Python, tests green, root `AGENTS.md` <= 150 lines, every
  backticked path exists, leak scan clean.
- 7 target repos; `daily_stock_analysis`'s `AGENTS.md` is Chinese, the others English.
- Git remotes differ: `tradingview` and `daily_stock_analysis` use non-`github.com` deploy-key
  aliases, so push instructions must not assume the `github.com` URL.
- The scaffold's own `AGENTS.md` says "don't push to main; open a PR". The user has explicitly
  chosen to push `main` and tag, which overrides that rule for this release.

## Approaches considered

**A. Prose-only protocol (chosen for existing repos).** The block in `AGENTS.md` tells the agent to
fetch the **whole tagged source tarball** (not just `CHANGELOG.md` + a starter), and carries a
compact copy of the classification table so the agent can scope the diff without reading this
document. Zero new code, works today. Cost: an LLM does the diff, so it is judgement-based.
**B. Vendored `scripts/sync_scaffold.py` (chosen for v3+).** Deterministic comparison against the
newest tag, per-file classification, prints a patch, will not write without `--apply --yes`.
Cost: one more vendored script to keep in sync.
**C. Remote-executed script.** Rejected — running unpinned remote code violates the
no-blind-execution posture and would defeat the leak scan.

Chosen: **A** for the 7 existing repos (plus a `SCAFFOLD-VERSION` baseline), **B** shipped by the
scaffold and copied into new repos by `/bootstrap`.

## Design

### 1. Version marker

`SCAFFOLD-VERSION` at repo root, five `key=value` lines, no secret-shaped keys:

```
upstream=f43d/project-scaffold
version=3.1.0
ref=v3.1.0
template=generic
instantiated=2026-12-03
```

`template` is the repo's stack (`generic` / `python` / `typescript-web` / `data-scripts`), detected
from its manifests at migration time. Migrated repos get an honest baseline — `version=2.x-unknown`,
`ref=vendored`, with `template` set — where `ref=vendored` means "no tag; compare against the newest
release". The marker is never a version literal in prose: it is the single source of the number.

### 2. Shared-file classification

| Class | Files | Action |
|---|---|---|
| REPLACE_SAFE | `.opencode/agents/*`, `.opencode/commands/*`, `.opencode/skills/*`, `scripts/end-of-day.py`, `scripts/check_rules_sync.py`, `scripts/sync_scaffold.py`, `CLAUDE.md` | propose replacement |
| MERGE | `opencode.jsonc` (permissions / policies / compaction) | propose field-level merge; project overrides win |
| NEVER | `AGENTS.md` body, `docs/*` prose, `README.md`, `CHANGELOG.md`, `.github/**`, project code | compare only, never write |
| DELETE_CANDIDATE | `scripts/push-with-pat.sh` (removed upstream in v3/P5) | report as removable, never auto-delete |

`.github/workflows/ci.yml` is deliberately NEVER: test commands and runtimes are project-specific,
and replacing it would break a project's CI. Wildcards in REPLACE_SAFE mean "members upstream ships",
not "wipe the directory".

### 3. The provenance block

One section, placed as `## Scaffold provenance & update check` immediately after the intro
blockquote of each `AGENTS.md`. Identical wording in every repo (no version literal — it lives in
`SCAFFOLD-VERSION`); Chinese version for `daily_stock_analysis`.

```
## Scaffold provenance & update check
Instantiated from `f43d/project-scaffold`; pinned in `SCAFFOLD-VERSION`.
Before changing `AGENTS.md`, `opencode.jsonc`, `.opencode/`, or `scripts/` — or whenever the user
asks about scaffold updates — run `python3 scripts/sync_scaffold.py --check` if it exists.
If it does not: download the source tarball for the newest release, read `CHANGELOG.md`, and diff
by hand. Shared files are: `.opencode/agents|commands|skills/*`, `scripts/end-of-day.py`,
`scripts/check_rules_sync.py`, `scripts/sync_scaffold.py`, `CLAUDE.md`, `opencode.jsonc` (merge).
Never write `AGENTS.md` prose, `docs/`, `README.md`, `CHANGELOG.md`, `.github/`, or project code.
Propose a patch, never auto-apply, and wait for approval.
```

### 4. `scripts/sync_scaffold.py` (scaffold only; copied into new repos)

Two network steps: read `SCAFFOLD-VERSION` from `main` to learn the newest tag, then fetch that tag's
tarball. Code never comes from `main`.

- `--check` (default): print `BEHIND`/`AT` for the pin, then `OK / DRIFT / CUSTOMIZED / MISSING /
  EXTRA / DELETE_CANDIDATE` per file. Exit 0 = current and clean, 1 = drift, 2 = error, 3 = behind.
- `--print-diff`: unified diff per drifted file.
- `--apply`: writes REPLACE_SAFE files that are missing locally or byte-identical to the pinned
  version; files that differ from the pin are reported `CUSTOMIZED` and skipped unless `--force`.
  Add-or-replace only — **never deletes**, never touches MERGE/NEVER, refuses without `--yes`.
  On success it rewrites `version`/`ref` in `SCAFFOLD-VERSION`, preserving `template` and
  `instantiated`.
- `--from <dir>`: compare against a local checkout; used by tests, no network.
- stdlib only: `urllib.request`, `tarfile`, `difflib`, `pathlib`, `hashlib`.

### 5. Tag and publish

`CHANGELOG.md` gains a `[v3.1.0]` heading for this feature. The tag is cut **after** the feature
commit so the tarball actually contains `SCAFFOLD-VERSION`, `sync_scaffold.py`, and the updated
template. Then push `main` and `v3.1.0`.

### 6. Migration of the 7 repos (working tree only)

`openstock`, `vela`, `daily_stock_analysis`, `futu-skill`, `ibkr-skill`, `tradingview`,
`tradingagents`. Per repo: add the provenance block, add `SCAFFOLD-VERSION` with the honest
baseline and detected `template`, delete `scripts/push-with-pat.sh`, and repoint its references
(`docs/OPERATIONS.md` push examples, `.opencode/commands/call-it-a-day.md` step 16 in tradingview and
ibkr-skill, `vela/README.md` layout listing). Leave `openstock/.worktrees/hk-heatmap/` untouched.
For `daily_stock_analysis`, edit the checked-out `hk-reports` branch. Add a one-line
`docs/DECISIONS.md` entry per repo. Nothing is committed; a per-repo `git status` and a suggested
commit message are printed at the end.

### 7. Tests (scaffold)

- Integrity test still green; new case asserts `SCAFFOLD-VERSION` exists, parses, and its `version`
  matches the newest `CHANGELOG.md` heading.
- New `tests/test_sync_scaffold.py` against `--from <fixture dir>`: exit codes (0/1/2/3),
  `CUSTOMIZED` detection, `--apply` refuses MERGE/NEVER and without `--yes`, `--apply` never
  deletes, and `--apply` bumps `version`/`ref` while preserving `template`/`instantiated`.

## What's left to the builder

- Exact Chinese wording of the provenance block for `daily_stock_analysis`.
- Per-repo replacement command lines in each `docs/OPERATIONS.md`.
- Detecting `template` per repo from its manifests.