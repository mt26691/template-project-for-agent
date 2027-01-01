# Gotchas

Things that surprised us. Each entry has a symptom, a cause and a rule. Delete an entry when it stops being true.

## A SubagentStop hook that exits 2 can still let the agent stop

- **Symptom:** the check was red, the gate exited 2, and the engineer finished with `STATUS: DONE`.
- **Cause:** when stderr contains `No such file` or `can't open`, Claude Code assumes that the hook script is
  missing and ignores the exit code. Failing tests print those words all the time. A hook that crashes or
  times out is ignored too.
- **Rule:** `SubagentStop` and `Stop` hooks print `{"decision": "block", "reason": ...}` and exit 0, turn every
  exception into a block, and stop on their own before the hook timeout.

## Tools that scan the repo also scan the worktrees

- **Symptom:** tests run twice, or the linter reports files that nobody changed.
- **Cause:** engineers work in `.claude/worktrees/`, which is inside the main checkout.
- **Rule:** exclude `.claude/` in the config of every linter, test runner, bundler and file watcher.

## Tests that use git can write to this repo when a git hook runs them

- **Symptom:** after a commit in a worktree, strange commits and branches appear, and the main checkout says
  `this operation must be run in a work tree`.
- **Cause:** git exports `GIT_DIR` and `GIT_INDEX_FILE` to its hooks. A test that runs `git init` in a temporary folder
  inherits them and changes the real repo.
- **Rule:** hooks call `./scripts/check`, which clears these variables. Any other script that runs such tests starts
  with `unset $(git rev-parse --local-env-vars)`.
