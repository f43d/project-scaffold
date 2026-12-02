# Operations

Day-2 maintenance guide. Goal: anyone (human or AI agent) can fix any common problem in <10 min.

## Local development

```bash
# canonical install / run / test commands for this project
```

## Environment variables

| Var | Where set | Used by | Where to obtain |
| --- | --- | --- | --- |
| _example_ | _local + CI_ | _module path_ | _URL or process_ |

Never commit secrets. `.env.example` documents the schema (if any).

## Deploy

<step-by-step from commit to live/running>

## Push (auth)

Push via the repo-scoped SSH deploy key (`core.sshCommand`, one key per repo). Never use a PAT.

## Common gotchas

<list as you hit them>

## Sources / credentials checklist

<third-party services + GitHub roles the owner needs>