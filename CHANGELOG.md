# Changelog

All notable changes to this scaffold. Format: newest first, one line unless context is needed.

## [v3.1.1] — 2026-12-03

Fixes to the v3.1.0 sync channel; **v3.1.0 is superseded — do not pin it.**

- **Fixed** `--apply` advanced `SCAFFOLD-VERSION` even when it skipped files, which stranded them as false `CUSTOMIZED` and made them un-upgradable without `--force`.
- **Fixed** exit 0 was unreachable in any real repo: project-owned `AGENTS.md`/`docs`/`README` differences failed the run. Exit status now counts only actionable shared files; `NEVER`/`MERGE` drift is still reported.
- **Fixed** a release tag that predates `scripts/sync_scaffold.py` could read as "current"; it is now reported `MISSING` with a nonzero exit.
- **Fixed** `--print-diff` ignored `BEHIND` and `DELETE_CANDIDATE`, returning 0 where `--check` returned 3.
- **Changed** `--apply` rejects a missing `--yes` before any network call, and write errors map to exit 2 instead of a traceback.

## [v3.1.0] — 2026-12-03

Downstream update channel: `SCAFFOLD-VERSION` marker + `scripts/sync_scaffold.py`.

- **Added** `SCAFFOLD-VERSION` — five-line marker recording upstream, pinned version/ref, template, and date.
- **Added** `scripts/sync_scaffold.py` — `--check` / `--print-diff` / `--apply --yes`, classified by file.
- **Added** a `## Scaffold provenance & update check` block to every `templates/agents/` starter.
- **Changed** `/bootstrap` to write `SCAFFOLD-VERSION` for a newly scaffolded repo.
- **Removed** the PAT push fallback from the seven migrated downstream repos.

Full reasoning: `docs/DECISIONS.md` (2026-12-03 — downstream update channel).

## [v3.0.0] — 2026-12-02

OpenCode V2 + lean `AGENTS.md`; deploy-key-only auth; tests + CI.

- **Changed** `AGENTS.md` to a 7-section repo-self-maintenance file (<=110 lines); downstream
  starters moved to `templates/agents/`.
- **Changed** `opencode.jsonc` to pure V2 (`permissions`, `policies`, `compaction`); dropped bulk `instructions`.
- **Added** least-privilege `permissions` on `planner`/`reviewer`; `CLAUDE.md`; `scripts/check_rules_sync.py`;
  `tests/`; `.github/workflows/ci.yml`; `.github/CODEOWNERS`.
- **Removed** `scripts/push-with-pat.sh` (deploy keys are now the only auth path).

Full reasoning: `docs/SCAFFOLD-EVOLUTION.md` (§v3).

## [v2.1.0] — 2026-11-24

New-project deployment orchestration.

- **Added** `NEW-PROJECT-PROMPT.md` — an 8-stage orchestrator prompt that gathers requirements,
  assesses the deploy target, researches tooling/skills, sets up the deploy key, and gates a full
  plan on human approval.
- **Added** `.opencode/commands/new-project.md` — `/new-project` command backing the prompt.
- **Changed** `README.md` to document the prompt + command and the "deploy a repo to PVE" flow.

## [v2.0.0] — 2026-11-18

Four-layer model (rules → skills → MCP → task), native opencode mechanics, Python-first tooling.

- **Added** `.opencode/` with `/resume`, `/bootstrap`, `/call-it-a-day` commands; `planner`/`executor`/`reviewer` subagents; `review-change` skill.
- **Added** `opencode.jsonc` (instructions + experimental todo).
- **Added** four-layer model + routing checklist to `AGENTS.md`; proactive check-in rule.
- **Changed** `end-of-day` from Node (`.mjs` + `package.json`) to Python stdlib (`scripts/end-of-day.py`).
- **Changed** `HANDOFF.md` to current-state-only (de-duplicated from `AGENTS.md`).
- **Changed** `AI-WORKFLOW.md` from static-site plugin advice to model-tiering notes.
- **Changed** Python-oriented examples throughout; `PERMANENCE.md` marked optional.
- **Removed** `package.json`, `scripts/end-of-day.mjs`.

Full reasoning: `docs/SCAFFOLD-EVOLUTION.md`.

## [v1.0.0] — 2026 (initial)

Docs convention (AGENTS/DECISIONS/OPERATIONS/HANDOFF + sessions) + `end-of-day.mjs` + `push-with-pat.sh`.
