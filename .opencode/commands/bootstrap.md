---
description: Generate or refresh AGENTS.md from the repo, starting from a matching template
---
1. Inspect the repo — `README.md`, package/build manifests (`pyproject.toml`, `requirements*.txt`,
   `package.json`, `Cargo.toml`, `go.mod`), entry points, source layout, existing docs — to
   determine the stack.
2. Pick the closest starter template from `templates/agents/`: `AGENTS.python.md`,
   `AGENTS.typescript-web.md`, `AGENTS.data-scripts.md`, or `AGENTS.generic.md`.
3. Copy that template to the root `AGENTS.md`, then fill its placeholders from evidence: what the
   project is, its stack, and its canonical build/test/lint commands.
4. Keep the 7-section structure: Project & Directories, Commands, Conventions, Testing &
   Definition of Done, Prohibitions, Commits & PRs, When to Stop and Ask.
5. Show the diff and wait for approval before overwriting `AGENTS.md`.