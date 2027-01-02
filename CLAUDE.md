# <Project name>

<!-- /kickoff fills in the angle brackets. Every session loads this file, so keep it under 80 lines. -->

<One sentence: what this is and for whom.> More in [docs/product/vision.md](docs/product/vision.md).

autonomy: gated

## Commands

- `./scripts/setup` installs everything in a clean checkout or a new worktree. Safe to run twice.
- `./scripts/check` is the only definition of green. `--full` adds the slow suites.
- `./scripts/dev` runs the product locally.
- `python3 scripts/kb.py board` shows features and tasks. `kb.py check` validates the knowledge base.

## Who does what

The main session is the coordinator. It is the only one that talks to the user, starts agents, changes
a status, or merges. A sub-agent ignores this section and follows its own agent file and its brief.

Size the work before you start:

- **Trivial** (typo, config value, obvious one-file fix): do it yourself and run the check. No agents, no task file.
- **Small** (one clear change, no design choice): one task file, then engineer, then reviewer: `/build T-xxxx`.
- **Feature** (new behaviour, or several modules): `/feature <idea>`, then `/build F-xxx`.
- **Several features on your own**, only when the user asks for it: `/autopilot`.

Read [docs/process/agents.md](docs/process/agents.md) before you start any agent, and
[docs/process/workflow.md](docs/process/workflow.md) before you change a status or merge.

## Autonomy

- `gated`: stop at all three gates in the workflow. `/autopilot` skips gates 1 and 2 for its own run.
- `auto`: skip gates 1 and 2, write each assumption into the feature file, and continue.
- In both modes, ask before you spend money, delete data, publish, touch production, or change secrets.

## Where knowledge lives

[docs/README.md](docs/README.md) says what to read for which question. One fact has one home; link to it.

- To answer "why is it like this?", look in `docs/adr/`, then `docs/tech-design/`, then `docs/knowledge/gotchas.md`.
- When something took more than one attempt, add it to `gotchas.md` before you finish.
- Create features, tasks and ADRs with `python3 scripts/kb.py new`, so IDs stay unique.
- Rules for one file type go in `.claude/rules/*.md` with `paths:`, not here.

## Conventions

- Nobody pushes to main. Work lands through a PR from `feat/F-xxx-<slug>`.
- Commit subjects start with the task or feature ID when there is one: `T-0001: validate uploads`.
- <Hard conventions of this project that the code does not show.>

## Corrections

<!-- Anything the user had to correct twice. One line each. -->
