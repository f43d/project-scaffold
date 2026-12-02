# project-scaffold (v3)

A starter kit for repos that follow a **documented, AI-friendly workflow**, built on the
**four-layer model** for OpenCode: **rules (`AGENTS.md`) → skills → MCP → task prompt**.

Each repo front-loads its own conventions so every agent session is useful from the first prompt,
and a per-day **session log** leaves a written trail of decisions and ops.

## What's inside

```
.
├── AGENTS.md                  # rules for maintaining THIS scaffold (start here)
├── CLAUDE.md                  # @AGENTS.md import for Claude Code (same rules)
├── opencode.jsonc             # V2 permissions / policies / compaction
├── templates/agents/          # downstream starter templates (generic / python / ts-web / data)
├── .opencode/                 # subagents (planner / executor / reviewer), commands, skills
├── scripts/                   # stdlib-only Python (end-of-day, rules-sync)
├── tests/                     # integrity + end-of-day unit tests
├── .github/                   # CI workflow + CODEOWNERS
└── docs/                      # decisions, operations, handoff, sessions, …
```

## Use it

- **Adopt for a new project** — run `/bootstrap`, or copy the matching `templates/agents/` starter
  and fill `AGENTS.md` from your stack.
- **Deploy a repo to the homelab** — run `/new-project` (or read `NEW-PROJECT-PROMPT.md`).
- **Work daily** — `/resume` to pick up context, `/call-it-a-day` to snapshot progress.

## Test

```bash
python3 -m unittest discover -s tests -v
```

## Where the rules live

This README is user-facing. The rules an agent follows live in `AGENTS.md` (conventions, commands,
definition of done, prohibitions) and the lazily-read files under `docs/`. Read
`docs/SCAFFOLD-EVOLUTION.md` for why the scaffold looks the way it does.

## License

MIT — copy, modify, redistribute.