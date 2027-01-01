# Project template for Claude Code

A stack-agnostic way of working: four sub-agents, a knowledge base, a file-based backlog, and checks that keep them
honest. It contains no product code.

Needs [Claude Code](https://code.claude.com/docs/en/) 2.1.295 or later, git, bash and Python 3.9 or later.

## Start a project

1. Click **Use this template** on GitHub, clone your copy, and run `claude` in it.
2. `/kickoff` interviews you, picks the stack with you, and builds a running skeleton with a green check.
3. `/feature <idea>` writes the feature file, then the tech design and the backlog. You approve both.
4. `/build F-001` implements the tasks in parallel, has each one reviewed, and opens one PR with evidence.

Also: `/adr <title>` records a decision, and `/new-agent <role>` adds a role if it is worth one.
Small change? Just ask. [CLAUDE.md](CLAUDE.md) says how work is sized, and [docs/README.md](docs/README.md) where
everything is. Set `autonomy: auto` in `CLAUDE.md` to skip the scope and approach gates.

## Let it work on its own

`/autopilot 3` develops three features without asking, each from idea to its own PR. It continues unfinished work
first, then takes `draft` features, then lets the PM propose something from the vision. `/autopilot <idea>` starts with
yours. It never merges: you review the PRs. To store an idea for later, ask for a draft feature.

Without you at the keyboard, set a spending limit, because every feature starts many agents:

```bash
claude -p "/autopilot 1" --permission-mode auto --max-budget-usd 20
```

To repeat it, use `/loop 1d /autopilot` in an open session, or `/schedule` for a cloud task.

## Three commands

`./scripts/setup` installs, `./scripts/check` is the only definition of green, `./scripts/dev` runs the product.
Until `/kickoff` has added checks for your stack, `./scripts/check` fails in an active project.

## Protect main on GitHub

The guard hook stops Claude from pushing to main or force pushing. It is a seat belt, not a security boundary, so turn
on the real thing: **Settings > Rules > Rulesets > New branch ruleset**, target the default branch, then enable
*Require a pull request before merging*, *Require status checks to pass* (add `check`), and *Block force pushes*.
Private repos need a paid GitHub plan for this.

## Template files

`TEMPLATE_VERSION` says which version a project started from. There is no automatic update. To update by hand, copy the
files the template owns and compare the shared ones.

| Owner | Files |
|---|---|
| Template | `.claude/hooks/`, the 4 agents and 6 skills it ships, `docs/process/`, `docs/templates/`, `docs/README.md`, `scripts/{kb.py,check,setup}`, `scripts/tests/`, `.github/pull_request_template.md`, `TEMPLATE_VERSION` |
| Shared | `.claude/settings.json`, `.gitignore`, `.worktreeinclude`, `.github/workflows/check.yml` |
| Project | everything else, such as `CLAUDE.md`, `README.md`, `LICENSE`, `docs/product/`, `docs/tech-design/`, `docs/adr/`, `docs/knowledge/`, `design/`, `backlog/`, `scripts/project/`, `scripts/dev` |
