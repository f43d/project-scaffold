# AGENTS.md — <project name> (data scripts)

<2–4 sentences: what the pipeline does, who consumes its output.>

## Scaffold provenance & update check
Instantiated from `f43d/project-scaffold`; pinned in `SCAFFOLD-VERSION`.
Before changing `AGENTS.md`, `opencode.jsonc`, `.opencode/`, or `scripts/` — or whenever the user
asks about scaffold updates — run `python3 scripts/sync_scaffold.py --check` if it exists.
If it does not: download the source tarball for the newest release, read `CHANGELOG.md`, and diff
by hand. Shared files are `.opencode/agents|commands|skills/*`, `scripts/end-of-day.py`,
`scripts/check_rules_sync.py`, `scripts/sync_scaffold.py`, `CLAUDE.md`, and `opencode.jsonc`
(merge only). Never write `AGENTS.md` prose, `docs/`, `README.md`, `CHANGELOG.md`, `.github/`, or
project code. Propose a patch, never auto-apply, and wait for approval.

## Project & Directories

- `scripts/` — single-purpose CLI scripts.
- `data/` — raw inputs (usually gitignored).
- `output/` — results; generated.

## Commands

```bash
python3 scripts/<script>.py --dry-run   # preview without writing
python3 scripts/<script>.py             # real run
python3 -m pytest                       # tests (if any)
```

## Conventions

- **Dry-run first**: every mutating script takes `--dry-run` and prints what it would change.
- **Idempotent**: re-running on the same input must not corrupt or duplicate data.
- Secrets via env vars, never committed.

## Skills

Check the installed skills and MCP servers and use whichever can help — don't hand-roll a
workflow a skill already covers.

## Testing & Definition of Done

- Run `--dry-run` then the real run; both must match expectations.
- Never delete or skip a failing test.

## Prohibitions

- Never run destructive SQL (`DELETE` / `DROP` / `TRUNCATE`) without an explicit ask and a `--dry-run` path.
- Never commit secrets, `.env`, or raw `data/` containing PII.

## Commits & PRs

- `<type>(<scope>): <summary>`.
- Open a PR; don't push to `main`.

## When to Stop and Ask

- Changing schema, a destructive operation, or a settled decision; the same test failing twice.