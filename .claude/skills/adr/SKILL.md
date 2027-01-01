---
name: adr
description: Records one decision as an ADR after checking it against the existing ones. Use when a choice is costly to reverse, or when a later reader would ask why it was not done another way.
argument-hint: "<title>"
---
Decision: $ARGUMENTS

1. **Is it an ADR?** If it is cheap to reverse and nobody will ask why, say so and stop. A surprise belongs in
   `gotchas.md`, and a detail of one feature belongs in its tech design.
2. **Check for conflicts.** Read the titles and decisions in `docs/adr/`. If an accepted ADR says something else, show
   it to the user and ask whether the new one supersedes it.
3. **Interview briefly.** One round of `AskUserQuestion`, only for what you cannot find in the conversation or the
   code: the forces behind the choice, the options that were really considered, and what would make us revisit it.
4. **Write it.** `python3 scripts/kb.py new adr "<title>"`, then fill in every section in under one page. Give each
   option its best argument, not a straw man. Under Consequences, include what gets worse.
5. **Link.** When it supersedes an ADR, set `supersedes` in the new one (a list for several), and `superseded_by` and
   `status: superseded` in the old one. Change nothing else in the old one.
6. Set `accepted` if the user decided, otherwise leave `proposed`. Run `python3 scripts/kb.py check` and commit.
