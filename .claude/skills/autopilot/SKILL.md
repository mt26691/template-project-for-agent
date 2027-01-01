---
name: autopilot
description: Picks the next feature and takes it from idea to an open PR without stopping, then starts the next one. Use only when the user asks for autopilot or asks you to develop features on your own.
argument-hint: "[number of features, default 1] [idea]"
---
Run: $ARGUMENTS (a number is how many features to finish, default 1; other text is the idea for the first one)

Read `docs/process/workflow.md` and `docs/process/agents.md` first. By starting this, the user skips gates 1 and 2 for
this run, even when `CLAUDE.md` says `gated`. Gate 3 stays: you open PRs and the user merges them. What `CLAUDE.md`
says to ask about first still needs the user, and nobody is here to answer. Leave it out of the scope, or stop.

## For each feature

1. **Pick.** Switch to a clean, up-to-date main. Run `./scripts/check` and `python3 scripts/kb.py board`. Take the
   first that exists:
   1. the idea that the user gave, or the open feature that already covers it
   2. an unfinished feature, also under OPEN BRANCHES. One that is `accepted` only waits for the user's merge: open its
      PR if that is missing and the remote allows it, and do not count it
   3. a `draft` feature on main: an idea that waits
   4. a new idea: start `pm` and ask what to build next. Take its first idea.

   Every feature starts from main. So skip one that needs code from an unmerged branch or changes the same part of
   the product as one.
2. **Plan.** Follow `.claude/skills/feature/SKILL.md` as in `auto` mode. Go straight on after its last step.
3. **Build.** Follow `.claude/skills/build/SKILL.md` up to the PR. For an unfinished feature, start here.
4. **Next.** Write one line for the user: the feature, the PR, and how many are left.

## Stop early when

- main is red before you start. Say what fails.
- a feature ends `blocked`, or its PR stays red. Do not start another one on top of a problem.
- every idea left waits for an unmerged PR. Name the PR.
- `pm` finds nothing worth building. That is a good result.

## Report

For each feature: the PR, why it was picked, evidence per criterion, and the assumptions that the user should check
first. Then why you stopped, the ideas that were not taken, and the lessons for the template from `/build`.
