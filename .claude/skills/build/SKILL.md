---
name: build
description: Builds a feature or tasks from the backlog with parallel engineers and independent reviews, up to a PR with evidence. Safe to run again after a crash.
argument-hint: "[F-001 | T-0001 ...]"
disable-model-invocation: true
---
Build: $ARGUMENTS (when empty, take the open feature that is `approved` or `building`; ask if there are several)

Read `docs/process/workflow.md` and `docs/process/agents.md` first. They hold the statuses, branches, brief format and
limits. All state lives in files and git, so this works the same on a first run and after a crash.

## 1. Find out where we are

Run `python3 scripts/kb.py board`, `git status`, `git worktree list` and `git branch --list 'feat/*' 'task/*'`.
Switch to the feature branch, or create it from main for a standalone task. Never start with uncommitted changes that
you cannot explain; ask.

For each task that is `in_progress` or `in_review` from an earlier run, look at its worktree and at
`task/<task file name>`. The `locked` file in `.git/worktrees/<folder name>/` may name a process. If it still runs,
another session is building this: stop and ask.

- merged already: run `./scripts/check`, then set it to `done`
- has commits: if the engineer finished, send it to review. If not, remove its worktree and start a new engineer,
  who continues on that branch
- no commits: clean up its worktree and branches as in step 2.5, and set it back to `todo`

The feature must be `approved` or `building`. If not, go back to `/feature`.

## 2. Loop until every task is done

1. **Pick** up to 3 ready tasks whose `paths` do not overlap. Set them to `in_progress` (and the feature to
   `building`), run `python3 scripts/kb.py check`, and commit. Engineers only see committed work.
2. **Start** one `senior-engineer` per task, all in one message. Stay on the feature branch.
3. **When one reports DONE**: add branch, commit and evidence to the task's Log, set `in_review`, commit. Run
   `python3 scripts/kb.py scope T-xxxx --base <feature branch> --head <task branch>`. If it fails, send the output
   back to the engineer. Then start a `reviewer` with the task path, base, branch and worktree path.
   **BLOCKED**: if you can answer from the files, answer with `SendMessage`. Otherwise start `tech-lead`. If nobody
   can continue, set `blocked` with the reason as the last Log line.
4. **VERDICT: CHANGES**: add the findings to the Log and send them to the same engineer with `SendMessage`. Then send
   the new commits to the same reviewer. After 2 failed rounds, stop and go to `tech-lead`; then to the user.
5. **VERDICT: APPROVE**: `git merge --no-ff <task branch>`, then `./scripts/check`. If the merge conflicts or the
   check is red, fix a trivial cause yourself, or send the engineer back with the feature branch merged in.
   When green: set `done`, add the verdict to the Log, commit. Then clean up:
   `git worktree unlock <path>`, `git worktree remove <path>`, then `git branch -d <task branch> worktree-<folder name>`.
   Claude Code made the second branch when it made the worktree. "Is not locked" is fine.

Start the next ready task as soon as a slot is free. Do not wait for the whole group.

## 3. Accept

1. Run the product with `./scripts/dev` and use it. Collect evidence for every acceptance criterion: real output, or
   screenshots for UI.
2. Start `pm` with the feature path and the evidence. If a criterion fails, create a task for it and go back to step 2.
3. Set the feature to `accepted` and commit.

## 4. Write back and hand over

1. Add what took more than one attempt to `docs/knowledge/gotchas.md`, and new words to the glossary. Delete gotchas
   that are no longer true.
2. Run `./scripts/check`. Push the feature branch and open a PR with the repo's PR template. If CI runs
   on it, wait for the result and fix a red run on the branch. Without a remote, leave the branch
   and give the user the merge command.
3. Report: what was built, evidence per criterion, what the reviews caught, and open follow-ups. In a separate list,
   name the lessons that belong in the **template** and not only in this project: problems with the agents, hooks,
   skills or process files.
4. **Gate 3.** Stop. The user merges.
