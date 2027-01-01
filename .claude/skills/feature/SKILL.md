---
name: feature
description: Takes an idea to an approved feature file, tech design and backlog, up to gate 2. Use when the user describes new behaviour or a change that spans several modules.
argument-hint: "<idea>"
---
Idea: $ARGUMENTS

Read `docs/process/workflow.md` and `docs/process/agents.md` first. They hold the statuses, gates and brief format.
This skill is the order of work. If the idea is trivial or small by the sizing rules in `CLAUDE.md`, say so and use
the lighter path.

1. **Start.** Run `python3 scripts/kb.py board`. If an open feature already covers the idea, ask whether to extend it;
   a `draft` on main is an idea that waits, so use its file. Switch to an up-to-date main. Otherwise create the file
   with `python3 scripts/kb.py new feature "<title>"` (the PM cannot run commands). Then
   `git switch -c feat/F-xxx-<slug>`.
2. **Feature file.** Start `pm` with the path, the idea in the user's own words, and what you know from the
   conversation. If it returns OPEN QUESTIONS, ask the user with `AskUserQuestion` and send the answers to the same
   agent with `SendMessage`.
3. **Gate 1.** Show the problem, the scope, what is left out and the criteria. Ask for approval. In `auto` mode,
   continue and make sure that each assumption is in the file. Set the feature to `approved` and commit.
4. **Design.** Only when `ui: true`: follow "Design files" in the workflow. Commit `design/` before the next step.
5. **Tech design and backlog.** Start `tech-lead` with the feature path and the design folder. Handle questions the
   same way.
6. **Check it yourself.** `python3 scripts/kb.py check` is green, every criterion is covered by a task, every "Done
   when" can be run, and tasks without a dependency between them have separate `paths`. Send problems back to the same
   agent.
7. **Gate 2.** Show the approach, the main trade-off, new ADRs, and the tasks with their order. Ask for approval.
   In `auto` mode, continue. Set new ADRs to `accepted` and commit.

End with the board and the command to continue: `/build F-xxx`. In `auto` mode, when the user asked for the whole
feature, say that the backlog is ready and that `/build` is theirs to start.
