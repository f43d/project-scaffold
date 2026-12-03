# Decision log

**Append-only.** Newest entry at the bottom. Each entry:

```
## YYYY-MM-DD — short title
- **Decision**:
- **Context**:
- **Alternatives rejected**:
- **Consequence**:
- **Cost to revisit**:
```

Capturing the rejected alternatives is what makes future agents work well — they don't have to
re-argue settled points.

---

## YYYY-MM-DD — adopt project-scaffold convention

- **Decision**: use this convention (`AGENTS.md`, `.opencode/`, `docs/sessions/`, `DECISIONS.md`, etc.).
- **Context**: first commit; no prior history.
- **Alternatives rejected**: relying on git messages only; decisions in code comments; README-only.
- **Consequence**: every change leaves a searchable record; sessions start with full context.
- **Cost to revisit**: if the project grows to multi-team scale, replace with ADRs (`docs/adr/0001-*.md`).

---

## 2026-12-03 — downstream update channel

- **Decision**: downstream repos carry a `SCAFFOLD-VERSION` marker and a `## Scaffold provenance &
  update check` block; v3+ repos also get `scripts/sync_scaffold.py`, which classifies every shared
  file and reports `OK / DRIFT / CUSTOMIZED / MISSING / EXTRA / DELETE_CANDIDATE`.
- **Context**: v1/v2 repos vendored the kit and never learned v3 existed; four still shipped the
  PAT fallback v3 removed. There was no way for an agent to answer "am I current?".
- **Alternatives rejected**: `curl | python3` of an unpinned script (blind remote execution);
  auto-pull on session start (moving target mid-session, token cost every session); replacing
  `AGENTS.md` wholesale (destroys project rules).
- **Consequence**: prose protocol for pre-v3 repos, script for v3+; comparisons always target the
  newest release, never the repo's own pin; `--apply` never deletes and never writes `MERGE`/`NEVER`.
- **Cost to revisit**: one more vendored script to keep in sync; the prose path is LLM-judgement,
  so it can miss a file the script would catch.
