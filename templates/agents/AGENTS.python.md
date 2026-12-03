# AGENTS.md — <project name> (Python)

<2–4 sentences: what, who, where.>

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

- `src/<pkg>/` — package source.
- `tests/` — pytest suite.
- `pyproject.toml` — uv-managed deps + tool config.
- `output/` — generated; gitignored.

## Commands

```bash
uv sync                 # install
uv run pytest           # test
uv run ruff check .     # lint
uv run mypy src         # typecheck
```

## Conventions

- Use `uv`; pin deps in `pyproject.toml` and commit `uv.lock`.
- `ruff` for lint/format, `mypy` for types, `pytest` for tests.
- Secrets via env vars, never committed.

## Skills

Check the installed skills and MCP servers and use whichever can help — don't hand-roll a
workflow a skill already covers.

## Testing & Definition of Done

- `uv run pytest`, `uv run mypy src`, and `uv run ruff check .` must pass.
- Never delete or skip a failing test.

## Prohibitions

- Never commit secrets or `.env` files.
- Don't add a dependency without a `docs/DECISIONS.md` entry.

## Commits & PRs

- `<type>(<scope>): <summary>`.
- Push via the repo deploy key; open a PR.

## When to Stop and Ask

- Changing schema / deps / auth, contradicting a settled decision, or the same test failing twice.