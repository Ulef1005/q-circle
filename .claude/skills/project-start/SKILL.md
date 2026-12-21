---
name: project-start
description: "Create a project page for work that is not an app: the goal, the phases and the open questions. Use on 'start a project', 'track a new project', 'create project X', 'I want to plan X'. Not for a new app (app-new) and not for an idea that has no plan yet (the wiki-agent files those)."
license: MIT
---

# Start a Project

A project is work with a plan: several steps toward one goal. A thought without a plan is an idea: it goes to
`wiki/ideas/` and becomes an issue. Something with its own code and users is an app: use `app-new`.

## Step 1: ask what is missing

First read `CLAUDE.md` with the Read tool, the whole file. The start guard lets you write only after that.

One question at a time, and only what the owner has not said yet:

1. **The name.**
2. **The goal:** what will be true when it is done? "Build X" names a solution. Ask which problem it solves, and for whom.
3. **How you can tell** that it worked.
4. **What is not part of it.**

## Step 2: look for what exists

Make the file name from the project name: lowercase, hyphens, nothing else. Then look in `wiki/index.md`, `wiki/projects/`,
`wiki/projects/completed/` and `wiki/projects/abandoned/`. If the project is there, or one that covers the same goal, say
so and offer to open it (`project-open`). If it grew from an idea, link the idea page.

## Step 3: write the page

In your session's own worktree, as `CLAUDE.md` says. A session that is not in `scripts/session-roster.toml` cannot bring files to main
itself: commit them, and ask the wiki-agent to do it.

Copy `wiki/templates/project.md` to `wiki/projects/<project>.md` and fill it in:

- **`status: planned`.** It becomes `active` when the owner approves the plan, not before.
- **Summary:** the problem, who has it, how you can tell it is solved.
- **Relations:** only links the owner named or a page states. An empty table is fine.
- **Plan / Phases:** rough phases, each with the way to tell that it is done. Where you do not know yet, write that.
- **Open Questions:** the decisions that hold the work up.

Add its line to `wiki/index.md` under Projects, in the same commit. If the project gets a session of its own, the
wiki-agent adds it to `scripts/session-roster.toml`.

## Step 4: report

The path, the first open question, and how it goes on: "When the plan is ready, run `/project-review <project>` in a fresh
session, then approve it."

No work on the project starts before the owner has approved the plan.
