---
name: new-agent
description: Adds a sub-agent role, or explains why a skill or a doc is the better place.
argument-hint: "<role>"
disable-model-invocation: true
---
Requested role: $ARGUMENTS

1. **Apply the test** in "Adding a role" in `docs/process/agents.md`. Answer both parts with facts from this repo:
   - Does the job keep coming back? Name 3 times it came up, or will come up in the current backlog.
   - How does it differ from `pm`, `tech-lead`, `senior-engineer` and `reviewer` in tools, permissions or required
     independence?
2. **If it fails**, say so and offer the better home: a procedure is a skill, knowledge is a doc, a rule for one file
   type is `.claude/rules/*.md` with `paths:`, and a rule without exceptions is a hook. Create that if the user agrees.
3. **If it passes**, write `.claude/agents/<role>.md` in the style of the existing ones: under 60 lines, with mission,
   what to read first, rules and report format. Give it the fewest tools that do the job, no `memory:`, and
   `isolation: worktree` if it writes code. The report has a fixed first or last line that the main session can act on.
4. **Connect it.** Add the role to `docs/process/workflow.md` at the step where it runs, and to the skill that starts it.
   An agent that nobody starts is dead weight.
5. Run `claude plugin validate .claude/agents` and `./scripts/check`, then commit. Tell the user to start a new session
   if the role does not show up in this one.
