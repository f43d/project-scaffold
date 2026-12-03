# AGENTS.md — project-scaffold (repo self-maintenance)

Single source of truth for maintaining THIS scaffold repo. Downstream starter
templates live under `templates/agents/` (instantiated by the bootstrap and
new-project commands). `docs/SCAFFOLD-EVOLUTION.md` is a historical archive —
read it before changing this file, but never edit it as part of a task.

## Project & Directories

- `AGENTS.md` — this file: rules for maintaining the scaffold itself.
- `templates/agents/` — downstream starter templates (generic / python /
  typescript-web / data-scripts). Edit these to change what new projects inherit.
- `.opencode/` — subagents (planner / executor / reviewer), commands, skills.
- `scripts/` — stdlib-only Python helpers. `docs/` — read lazily, never bulk-loaded.
- `docs/sessions/` — per-day log. `CHANGELOG.md` — user-facing log.
- Do not edit `.opencode/` mechanics or `opencode.jsonc` without a `docs/DECISIONS.md` entry.

## Commands

Run from the repo root:

```bash
# full test suite
python3 -m unittest discover -s tests -v
# single test module
python3 -m unittest tests.test_scaffold_integrity -v
# rule-sync check
python3 scripts/check_rules_sync.py
# end-of-day snapshot
python3 scripts/end-of-day.py --markdown
```

## Conventions

- Scripts are stdlib-only Python, single-purpose, each with a docstring and
  `if __name__ == "__main__":`.
- Commit style: `<type>(<scope>): <summary>`; AI-authored commits carry
  `Co-authored-by: opencode <noreply@opencode>`.
- Every backtick-quoted repo path must exist — the integrity test enforces this.
- Comment the *why* on non-obvious lines (`docs/CODE-COMMENTS.md`), never restate the code.

## Skills

Before non-trivial work, list the installed skills and MCP servers and use whichever can help the
task — never re-implement a workflow an existing skill already covers. A workflow worth repeating
becomes its own skill.

## Testing & Definition of Done

Run the full suite AND the single-test command above; both must pass before
finishing. A change is not done if any test fails or is skipped — fix the code or
fix the test, never delete a failing test. `opencode.jsonc` must stay valid JSONC
with no V1 top-level keys, and agents must never mix V1/V2 frontmatter.

## Prohibitions

- Never hardcode a PAT or secret → use a repo-scoped SSH deploy key (one per repo) or env vars.
- Never `rm -rf` → use `rm -r <specific path>`.
- Never force-push or `git reset --hard` → open a PR or ask first.
- Never edit `.git/`, and never bulk-load `docs/` into `opencode.jsonc` `instructions` → read on demand.

## Commits & PRs

- Do not commit or push to `main` directly or automatically; open a PR and get review.
- Push via the repo deploy key (`core.sshCommand`) — there is no PAT fallback.

## When to Stop and Ask

1. Changing `opencode.jsonc` permissions, policies, or schema.
2. Changing the auth flow or deploy-key usage.
3. A request contradicts existing code or a settled `docs/DECISIONS.md` entry.
4. The same test fails twice in a row — diagnose the cause, don't patch symptoms.

## Code Review Rules

- Report only: never edit, stage, or commit while reviewing.
- Name the root cause before proposing a fix, and split findings into must-fix vs optional.
- Safe read-only commands for inspecting a diff: `git diff`, `git status`, `git log`.

## On-Demand Documentation

Read only when relevant, never pre-load: `docs/DECISIONS.md` (settled trade-offs),
`docs/HANDOFF.md` (current state), `docs/OPERATIONS.md` (day-2 ops),
`docs/ARCHITECTURE.md`, `docs/PERMANENCE.md` (only if the project must outlive its
author), `docs/CODE-COMMENTS.md`, `docs/sessions/` (latest first). To check whether a
downstream repo is behind this scaffold, use `SCAFFOLD-VERSION` and
`scripts/sync_scaffold.py`.