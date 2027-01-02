---
name: kickoff
description: Turns a fresh copy of the template into a project with a stack, a running skeleton and a green check.
argument-hint: "[what you want to build]"
disable-model-invocation: true
---
Set up this copy as a real project. What the user said so far: $ARGUMENTS

If `.claude/project-state` says `active`, the project is already set up. Say so and stop.
Run `claude --version`. Below 2.1.354, ask the user to update first, because the engineer gate does not work in auto mode.
Work on a branch `chore/kickoff` and commit after each step. If the repo has no commit yet, commit the template first.

## 1. Interview

Use `AskUserQuestion`, at most 2 rounds. Skip what the user already told you. Cover: what it is, for whom,
non-goals, stack, hosting, constraints (budget, deadline, data, compliance), UI or not, and the autonomy level.
For each question, put your recommendation first and say why. When you have no `AskUserQuestion` tool (`claude -p`),
take the answers from the text above, choose the recommended option for the rest, and list your assumptions in the
final report.

Also ask what to do with `LICENSE`: the template ships Apache-2.0. Keep it, replace it, or delete it.

## 2. Knowledge

- Fill in `docs/product/vision.md` and the first words of `docs/knowledge/glossary.md`.
- Fill in every angle bracket in `CLAUDE.md`, and set `autonomy:`.
- Record the stack: `python3 scripts/kb.py new adr "Use <stack>"`, with the real alternatives and why they lost.
  Set it to `accepted`.
- Replace `README.md` with one for this project: what it is, and the three commands. Keep the section
  "Template files" from the old README.

## 3. Commands for the real stack

`scripts/setup` and `scripts/check` belong to the template. They call these files, which you write:

- `scripts/project/setup`: install everything in a clean checkout or a new worktree. Safe to run twice.
- `scripts/project/check`: format check, lint, types, tests, build. Under 2 minutes. `--full` adds slow suites.
  It must run every step and fail if one fails. In the config of each tool, exclude `.claude/`, `scripts/kb.py` and
  `scripts/tests/`: the first holds worktrees, and the rest belongs to the template.
- `scripts/dev`: replace it. It runs the product locally.

Make all three executable. Add a `PostToolUse` formatter hook for `Edit|Write` to `.claude/settings.json` if the
stack has a fast formatter; keep the existing hooks. Add what the stack installs or builds to `.gitignore`.

## 4. Design

Only if the project has a UI: create `design/system.md` from `docs/templates/design-system.md`. Use what the user
gives you, or propose one and ask. Without a UI, skip this; do not create the folder.

## 5. Walking skeleton

Build the thinnest version that runs end to end, with one real test of real behaviour. Nothing that is not needed yet.

Then prove the check: break the code on purpose, see `./scripts/check` fail for that reason, and undo it.
Add the toolchain that CI needs to `.github/workflows/check.yml`.

## 6. Finish

1. Write `active` into `.claude/project-state`. Claude Code may ask for permission, because it protects `.claude/`.
2. Run `./scripts/setup`, `./scripts/check` and `./scripts/dev`, and show the real output.
3. If there is a GitHub remote: push the branch, open a PR, and wait until CI is green. Without one, say that CI has
   not run.
4. On GitHub, ask whether to protect main now with `./scripts/protect-main`. It changes the repo settings, so never run
   it unasked. A cloud session may not do this; then give the user the command.
5. Suggest the first 3 features, one line each, with the one you would start with first.
