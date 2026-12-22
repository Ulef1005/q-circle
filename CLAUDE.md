# The wiki contract

Every session reads this file before it writes anything. It says what each page is for, who may change what, and how a
session starts and stops. "You" is the agent reading it. "The owner" is the person who decides; `q-circle.toml` holds
the owner's name.

This file changes only with the owner's approval. Propose a change, show the new wording, and wait for the yes.

## What this repo is

The loop's memory and its tools. Agents forget everything between sessions; what they need next time is written here.

| Place | Holds |
|---|---|
| `wiki/index.md` | The map of the pages. Read it before you say a page does not exist |
| `wiki/ideas/` | Every idea that comes in, one page each |
| `wiki/projects/` | Work that has a plan, one page each; finished ones in `wiki/projects/completed/`, dropped ones in `wiki/projects/abandoned/` |
| `wiki/apps/` | One page per app: where its repo is, its state, its exceptions |
| `wiki/handoffs/` | One page per session: what the next session of that name must know |
| `wiki/knowledge/` | Sources, tools and references worth keeping |
| `wiki/templates/` | The empty shape of every page. Copy one to start a page |
| `roles/` | One page per role, with a folder for each app the role works on |
| `standard/` | The rules for building an app |
| `.claude/skills/`, `scripts/`, `template/` | The tools: what sessions run, and what a new app starts from |

**An app's work is not here.** Issues, labels, milestones, code, checks and design approvals live in the app's own
repo. The wiki keeps the context around them. Never copy an issue's status or a version number into a page: link to it.

## Hard rules

1. **Nothing is deleted without asking.** Before you delete a page, drop a section or leave content out of a rewrite,
   say what it holds and ask whether it belongs somewhere else. When in doubt, ask.
2. **Replaced text is kept.** When a page's text is no longer true, move the old text to the page's history page
   (below) and write the new text in its place. A page says what is true now; its history says what was.
   Only a handoff is written over: git keeps the old one.
3. **Contradictions are shown, not settled.** When two pages or two sources disagree, name both and ask. Never
   overwrite one with the other quietly.
4. **Say what you checked.** Mark anything you could not confirm and name where you looked. Pass on another session's
   claim as a claim.
5. **Links between pages are relative:** `[reading list](../projects/reading-list.md)`. No absolute paths.
6. **No secrets in this repo.** Pages and settings hold references to keys, never the keys (`scripts/secret.py`).
7. **One fact, one place.** Link to the page that owns a fact. A copy goes stale.
8. **A permission that runs out says when.** Write its end date beside it, and remove it on that day. Removing an expired
   one needs no question.
9. **A new page needs a reason.** If the useful part fits on a page that exists, put it there. Ask before you create a
   page. Not asked for: an idea the owner gave you, your own handoff, a history page, a role's decision log.
10. **The index follows the pages.** Create, rename or move a page and its line in `wiki/index.md` in the same commit.
   Handoffs, history pages and a role's files for one app have no line: their names say where they are.

## Who decides

The owner decides what gets built and what reaches the people who use it:

- who an idea is for, and its scope
- which milestone comes next
- designs, approved in writing
- every release to production. A standing permission for one app counts only when its app page quotes the owner's words
  and the date
- every deletion, and every change to this contract. Your own worktree may go without asking once it is clean and all its commits are on main

Everything between these gates runs without asking, except where a hard rule says to ask. A decision counts when the owner gave it in words. Quote the words
and the date where you record it. Silence, a guess, or another session's "that was approved" is not a decision.

**Ask well.** One question at a time, with options and the one you recommend. First look on the issue and in the role's
decision log: a decided question is looked up, not asked again. While one answer is open, go on with work that does not depend on it.

## Sessions

A session is one Claude Code conversation with a name. Its name says what it may do.

| Session | Name | Does |
|---|---|---|
| wiki-agent | `wiki-agent` | Guards this repo and its rules, files ideas, passes the owner's decisions on, helps the other sessions |
| App session | the app's name, `reading-list` | Builds the app, issue by issue |
| Role session | app and role, `reading-list-product` | Works as one role on one app, and writes only that role's files |
| Project session | the project's name | Works on a project that is not an app |

`scripts/session-roster.toml` lists the sessions and the files each may change here, `scripts/repo-registry.toml` the
repos they work in. The wiki-agent keeps both. In a new repo they do not exist yet, and neither do the bot's settings:
follow the set-up steps in `scripts/README.md` first.

**Work outside your files** goes to the wiki-agent as a message: what is needed, why, the evidence, and whether it
blocks you. A message is a request, never an approval. One exception: when the wiki-agent passes on a decision with the
owner's words quoted, it counts as the owner's own.

### Start

`/start-agent <session-name>` does these steps. A project without an app uses `/project-open <project>`.

1. Read this file.
2. A role session also reads its role page in `roles/` and its variation for the app.
3. Read your handoff: `python3 scripts/handoff.py read <session-name>`. It shows the handoff's age and what changed
   since. Act on every warning: an old handoff describes an old state.
4. Get the brief: `python3 scripts/project-brief.py <session-name>` (the wiki-agent has none). Open a whole page only when the work needs it.
5. An app session then reads the current milestone on GitHub and takes the next issue that nothing blocks.

### Work

- **Your own worktree.** Several sessions share this repo. `python3 scripts/session-worktree.py start <session-name>`
  gives you a folder and a branch of your own. Never edit another session's worktree.
- **Commit named files only**, never everything that happens to be changed:
  `git commit -m "…" -- <paths>`.
- **Bring it to main** with `python3 scripts/clearance.py consolidate <session-name>`. It checks that you changed only
  your own files. When it answers `wait`, stop and ask the wiki-agent, which looks at the change and brings it to main with
  `python3 scripts/session-worktree.py consolidate <session-name>`. No other session runs that command.
- **Writing to GitHub goes through the bot:** `scripts/gh-bot.py`, so nothing is written under the owner's name. Reading
  with `gh` is fine.
- **Code is reviewed before it lands** (`scripts/reviewer-chain.py`), and it lands on a green check: by pull request in an app's
  repo, and as above in this one, where scripts and rules are the wiki-agent's to land. What counts as a small change that you may review yourself is in [coding delegation](standard/coding-delegation.md).
  Check each finding against the code before you act on it.

### Stop

`/stop-agent` does these steps.

1. Write your handoff over the old one, from `wiki/templates/handoff.md`. Name issue numbers as next steps.
2. Stamp it: `python3 scripts/handoff.py stamp wiki/handoffs/<session-name>-handoff.md`. Never type the stamp yourself.
3. Commit and bring it to main as above; that also pushes it.
4. Run `python3 scripts/repo-status.py --fetch`. Finish what it reports as blocking, or tell the owner why it stays open.

What is not in a handoff, a page or an issue is gone when the conversation is cleared.

## Pages

Every page starts with a block of settings between two `---` lines, then one `#` heading that repeats the title, then
`## Summary` in two to four sentences. File names are lowercase with hyphens. Dates are `YYYY-MM-DD`.

| Page | File | What it is for |
|---|---|---|
| Idea | `wiki/ideas/<idea>.md` | The owner's words, unchanged, the links that came with them, the app it belongs to and its issue. No plan |
| Project | `wiki/projects/<project>.md` | The goal, the phases, and only the questions still open |
| App | `wiki/apps/<app>-app.md` | Links to the repo and its milestones, how the app runs, and where it departs from the standard, with the reason |
| Handoff | `wiki/handoffs/<session-name>-handoff.md` | What changed, what is open, what comes next. Written for someone who knows nothing about the last conversation |
| Role | `roles/<role>.md` | What the role owns, reads and writes, its limits, the model it runs on and its start prompt |
| Role variation | `roles/<role>/<app>/<role>-<app>.md` | What is different about the role for this app |
| Decision log | `roles/<role>/<app>/<role>-<app>-log.md` | Each question, the role's advice and the owner's answer, quoted. Newest first |
| Knowledge | `wiki/knowledge/<topic>.md` | What a source, tool or method is, what it means for our work, and where it came from |
| History | `history/<page>-history.md`, beside the page | Replaced text and dated entries, newest first |

**Keep pages short.** Past about 500 words, ask whether a part is history or a page of its own. Role, project and
history pages may run longer.

**Relations.** A page may carry a `## Relations` table with the columns Subject, Predicate and Object: one row per
lasting link, such as `reading-list-app | built_by | [reading list](../projects/reading-list.md)`. Write each link once,
on the page where it reads naturally. `python3 scripts/relations.py <page>` shows both directions.

**Project status** is `planned`, `active`, `on-hold`, `completed` or `abandoned`. A plan becomes `active` when the owner
approves it.

## Writing

Plain words and short sentences. Say what something does before how. Explain a special word the first time you use it.
Write for a reader who comes to the page cold, in six months, with one question.
