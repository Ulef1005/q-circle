---
name: project-open
description: "Open a project that is not an app and pick up where it stopped, or change its status. Use on 'let's work on X', 'open project X', 'continue X', and on 'X is done', 'put X on hold', 'drop X', 'merge X into Y'. An app session starts with start-agent. Whether a plan is any good is project-review."
license: MIT
---

# Open a Project

## Step 1: find it

Take the project from the request. If none is named, list the open projects from `wiki/index.md` and ask.

If there is an app page `wiki/apps/<name>-app.md`, this is an app: use `start-agent`. This skill still changes the status
of an app's project page.

## Step 2: read

Do these in one turn:

- Read `CLAUDE.md` with the Read tool, the whole file. The start guard lets you write only after that.
- `python3 scripts/project-brief.py <project>`: the status, the summary, the phases, the open questions and how long each
  section is.
- `python3 scripts/handoff.py read <session-name>`. If the handoff was already put into your context at the start, add
  `--status`. Act on every warning. No handoff is normal.

Do not read the whole page. Read a section when the work needs it, and the history page only for a question about the past.

## Step 3: the brief

```
## <Project>: <status>

**Goal:** <one sentence>
**Phase:** <the current one, and what is open in it>
**Next:** <the first next step of the handoff, or the first open item>
```

If the session is not named after the project, ask the owner to type `/rename <project>`.

- **`active`:** go on with the next step in your worktree: `python3 scripts/session-worktree.py start <project>`, or `sync`
  if you already have one.
- **`planned`:** the plan is not approved. Work on the plan, not on the project.
- **`on-hold`, `completed`, `abandoned`:** ask what the owner wants before you change anything.

## Changing a project

**Answer an open question.** Take it off the project page and put it on the history page with the answer, in the owner's
words.

**Add a dated entry.** It goes on the history page, `wiki/projects/history/<project>-history.md`, newest first. If there is
none, make it from `wiki/templates/history.md` and link it under `## Log`.

**Approve the plan.** `planned` becomes `active` only on the owner's clear yes to the plan. Put the words and the date on
the history page.

**Finish or drop it.** First ask for the outcome in one question, because the page cannot tell you: did it work, was it
given up, and why? Then:

1. Set `status:` to `completed` or `abandoned`, and write the outcome into the Summary and the history page.
2. Move the page with `git mv` to `wiki/projects/completed/` or `wiki/projects/abandoned/`. Move its history page to the
   `history/` folder there.
3. Repair the links. Links inside the moved pages need one more `../`, except the links between the two. Find the links to
   them with `grep -rn "<project>.md\|<project>-history.md" wiki roles`.
4. Change its line in `wiki/index.md`.
5. Commit the old and the new paths together: `git commit -m "…" -- <old paths> <new paths> wiki/index.md`. `gcommit.py` refuses, because
   `git mv` has staged the move already.

**Merge it into another project.** It is `abandoned` with a pointer, never deleted.

1. List what it holds: decisions, open questions, options. Ask for each what goes along and what stays.
2. Copy what goes along word for word to the other project, and say there where it came from.
3. Start the Summary of the old page with "Merged into <link> on <date>". Everything else on it stays.
4. Then finish it as above.
