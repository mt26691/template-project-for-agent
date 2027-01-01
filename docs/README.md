# What to read when

| You need to know | Read |
|---|---|
| Who this is for, and what we will not build | [product/vision.md](product/vision.md) |
| What a feature must do, and how we know it works | `product/F-xxx-*.md` |
| How a feature is built: contracts, data flow, failure cases | `tech-design/F-xxx-*.md` |
| Why we chose this way and not the other | `adr/` (`grep -h "^title:" docs/adr/*.md` lists them) |
| What already surprised us | [knowledge/gotchas.md](knowledge/gotchas.md) |
| What a domain word means, and its name in code | [knowledge/glossary.md](knowledge/glossary.md) |
| How the product should look | `design/` in the repo root. It is absent when there is no UI |
| What is being worked on and what is next | `python3 scripts/kb.py board`, then `backlog/` |
| The flow, statuses, branches and gates | [process/workflow.md](process/workflow.md) |
| How to start, brief and judge agents | [process/agents.md](process/agents.md) |

Rules for this folder:

- One fact has one home. Link to it instead of copying it.
- Do not write lists of files by hand. They go stale; `kb.py board` builds them from frontmatter.
- **ADR**: write one when a choice is costly to reverse, or when a reader will ask "why not the other way?".
  Once accepted, never rewrite the decision. Write a new ADR and link both ways
  (`supersedes` in the new one, `superseded_by` in the old one).
- **Gotcha**: add one when something took more than one attempt. Delete it when it stops being true.
