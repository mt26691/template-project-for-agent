# Workflow

```
idea -> pm: feature file -> GATE 1 (user: scope)
     -> if ui: true, screens in design/ (from the user, or a draft the user approves)
     -> tech-lead: tech design + ADRs + backlog -> GATE 2 (user: approach)
     -> per ready task: senior-engineer -> reviewer -> merge to the feature branch
     -> main session runs the product and collects evidence -> pm: acceptance
     -> write back what we learned -> PR -> GATE 3 (user: merge)
```

`/feature` runs the flow up to gate 2. `/build` runs the rest. In `auto` mode (see `CLAUDE.md`), gates 1 and 2
are skipped and each assumption goes into the feature file. Gate 3 always stops. `/autopilot` picks a feature itself
and runs both, for one or more features.

## Features and tasks

- `F-xxx` says what and why, in the user's words. `T-xxxx` says how, in code terms.
- Every task points to one feature, except small standalone tasks, which use `feature: none`.
- A task has the right size when one engineer finishes it in one run and a reviewer can read the diff in one
  sitting: roughly under 400 changed lines.
- "Done when" must be something you can run. If it is not, the tech lead rewrites it.
- `paths` lists every file the task may change. `*`, `**` and `?` are wildcards; everything else is literal.

## Status

Only the main session changes a status, and it commits the change right away.

| File | Status | Set when |
|---|---|---|
| Feature | `draft` | the file is created. On main, a draft is an idea that waits |
| | `approved` | gate 1 is passed, or skipped in `auto` |
| | `building` | the first engineer starts |
| | `accepted` | the PM judged every criterion as passed |
| Task | `todo` | the file is created, or the work is restarted |
| | `in_progress` | just before the engineer starts |
| | `in_review` | the engineer reported DONE |
| | `done` | the branch is merged and the check is green after the merge |
| | `blocked` | nobody can continue. The last Log line says why |

## Branches

- `feat/F-001-<slug>` starts from main. It holds the feature file, tech design, backlog and code.
- A standalone task uses `feat/T-0001-<slug>` in the same way.
- An engineer works on `task/<name of the task file>` in its own worktree. That branch starts from the current
  `HEAD`, so stay on the feature branch while engineers start.
- Merge with `git merge --no-ff` after approval, then run `./scripts/check` again. Two green branches can
  break together.
- Nobody pushes to main.

## Design files

`design/` is the source of truth for how the product looks. `docs/tech-design/` is how it is built. Never mix them.

- `design/system.md` holds colors, type, spacing and components, each with its token name.
- `design/F-001-<slug>/` holds the screens of one feature (HTML, PNG or SVG) and `notes.md`, which covers what a
  picture does not show.
- When a `ui: true` feature has no folder yet, the main session asks the user: either they add it, or the main
  session drafts it there for approval. In `auto` mode it drafts from `system.md` and says so in the feature file.
- Engineers use tokens from `system.md`, never one-off values, and never edit `design/`.
- "Done when" for a UI task includes screenshots at the agreed widths.
