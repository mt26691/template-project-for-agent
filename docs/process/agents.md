# Working with agents

Delegation costs tokens and time, and it does not make the answer smarter. Size the work first (see `CLAUDE.md`).

## Starting agents

- Only the main session starts agents. Nesting is off.
- Start at most 3 engineers at once, and only on tasks whose `paths` do not overlap. `kb.py check` reports overlaps.
- Shared contracts (schema, API types, interfaces) are their own task, merged before the tasks that depend on them.
- Commit feature, design, tech design and backlog files before you start an engineer. A worktree only contains
  committed work.
- Sub-agents cannot ask the user. When one returns `OPEN QUESTIONS`, ask the user, then continue the same agent
  with `SendMessage`. Do the same to send review findings back to an engineer: it still has its context.
- After 2 failed review rounds on a task, stop and go to the tech lead. If that fails, go to the user.

## The brief

An agent starts without this conversation. Every brief has:

1. Task or feature ID, and the path of its file
2. Files to read first
3. What done means
4. What not to touch
5. Report format: "as in your agent file", plus anything extra you need

Give a reviewer the branch, the base branch and the worktree path. Do not tell it what the engineer claimed.

## Reports

Every engineer report ends with these lines. `.claude/hooks/engineer_gate.py` reads them and runs the check.

```
STATUS: DONE | BLOCKED
BRANCH: <branch>
WORKTREE: <absolute path>
EVIDENCE: <commands run and their result>
NOTES: <surprises, decisions, follow-ups, or none>
```

The gate is a seat belt. Claude Code lets an agent stop after 8 blocks in a row, so `DONE` is a claim and not proof.
The reviewer runs the check itself, and the main session runs it again after each merge.

Every reviewer report starts with `VERDICT: APPROVE` or `VERDICT: CHANGES`. Each finding has `file:line`, the
failure it causes, and a severity. Only correctness, security, missed requirements, missing tests and out-of-scope
edits count. No style comments.

## Adding a role

Use `/new-agent`. A role needs a job that keeps coming back and that differs from the existing roles in tools,
permissions or required independence. "It is an expert in X" is not enough; that belongs in a skill or a doc.
Do not give a role `memory:`. It would create a second knowledge base beside `docs/`.
