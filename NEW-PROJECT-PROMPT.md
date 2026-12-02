# New Project Deployment — Orchestrator Prompt

> Point an AI agent at this file to bootstrap a new project from GitHub onto the Proxmox homelab.
> It gathers requirements, picks a target and tooling, then presents a full plan for approval
> before building anything.

Read this top-to-bottom, then follow it. You are deploying a real repo onto the homelab, using
`project-scaffold` as the single source of truth for how work gets done.

## Hard boundaries (read once)

- Never touch the PVE host: no `pvesh` / `pct` / `qm`, no SSH to the node.
- Never `sudo`, `rm -rf`, `shutdown` / `reboot` / `poweroff`, or any disk command.
- Secrets (`.env`, keys, tokens) are never printed, copied, or committed.
- Push only via a repo-scoped SSH **deploy key** — never a PAT.
- The human does these manually: create the LXC/VM, add `id_agent.pub` to `authorized_keys`,
  create the GitHub repo.

## Stages (complete each before the next)

### 1. Load context

Read `AGENTS.md`, `docs/SCAFFOLD-EVOLUTION.md`, and the target repo(s): stack, language, build
system, ports, env vars, deps, tests, deploy docs. Done when you can state in one paragraph what
the project is and how it runs.

### 2. Gather requirements (Q&A)

Ask one question at a time, always as concrete options + a recommendation + the reason. Cover:
repo URL(s), target (existing/new LXC or VM), purpose and audience, data/persistence, ports/TLS/
reverse-proxy, resources, constraints. Done when the human confirms your restatement.

### 3. Assess the target

Reconcile the repo's needs against the chosen target (OS, CPU/RAM/disk, services, ports).
Recommend one of: keep · add resources · new LXC/VM — with a one-line reason.

### 4. Research the best path

- Survey installed skills + MCP servers; pick the ones that apply and say why.
- Research the repo's tooling for current best practice (Context7 for library docs, web search
  otherwise).
- Produce the full build-and-deploy method, step by step. Dispatch subagents for independent
  research tracks; in the plan, name the best model for each remaining sub-task and why.

### 5. Repo & access setup

Confirm the project name/repo. Generate one deploy key per repo (`~/.ssh/<repo>_deploy`); give the
human the **public** key to add as a write deploy key on GitHub. **Stop until confirmed.** Confirm
the local file rights and the manual steps only the human can do.

### 6. Pick the mode

Ask **interactive** (check in each stage) or **autopilot** (report at the end); recommend by risk.

### 7. Present the full plan

Write the whole plan: numbered stages, file paths, target + resources, tools/skills, subagents +
models, deploy commands, verification, and the end-of-day routine.
**STOP. Do not execute until the human approves.**

### 8. Execute (after approval)

1. Scaffold `~/work/<name>/` with `README.md`, `.gitignore`, `opencode.jsonc`, and a starter
   `AGENTS.md` instantiated from the matching `templates/agents/` template
   (python / typescript-web / data-scripts / generic) — **not** this repo's scaffold-maintenance
   `AGENTS.md`.
2. Build test-first (plan → TDD → review); deploy; verify; finish with `/call-it-a-day`.