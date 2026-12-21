---
name: start-agent
description: "Start a session where its last one stopped: reads the contract, the handoff with its age and what changed since, the app page and the current milestone, then prints a short brief and starts working. Takes the session name: an app (reading-list), a role session (reading-list-product) or wiki-agent. Use on '/start-agent <name>', 'start the X session', 'resume X', and after /clear. Not for a project without an app (project-open) or for reading a handoff only (handoff-read)."
license: MIT
---

# Start an Agent

It works the same for a first start, a new day and after `/clear`.

## Step 1: the name and the folder

- The argument is the **session name**. If this session already runs under another name, stop and ask before you read
  anything.
- You must be in your q-circle repo, the folder with `CLAUDE.md` and `roles/`. If not, stop and ask the owner to start
  the session there: `claude -n <session-name>`. The skills and the rules are only loaded there, also for an app whose
  code is in another folder.
- What kind of session it is:

| Name | Kind | Its pages |
|---|---|---|
| `wiki-agent` | the standing helper | `roles/wiki-agent.md`. Go to "The wiki-agent" below |
| `<app>`, with a page `wiki/apps/<app>-app.md` | app session | `roles/app-session.md` and the app page |
| `<app>-<role>`, with a page `roles/<role>/<app>/<role>-<app>.md` | role session | `roles/<role>.md` and that variation |
| the name of a page in `wiki/projects/`, with no app page | project session | stop, and use `project-open` |

If nothing matches, say what you looked for and ask.

## Step 2: read

Do these in one turn:

- Read `CLAUDE.md` with the Read tool, the whole file. The start guard lets you write only after that, also when the
  file is already in your context.
- Read your role page, at least its `## Start Prompt` and, for a role session, `## As a Session's Own Role`. Follow the
  prompt.
- `python3 scripts/handoff.py read <session-name>`. If the handoff was already put into your context at the start, add
  `--status`. No handoff is normal for a first session.
- `python3 scripts/project-brief.py <session-name>`.

**Act on every warning.** A handoff describes the moment it was written. If pages changed since, read those commits. If
the app's repo or a worktree has newer work than the handoff, an earlier session ended without stopping: say so, and find
out what it was doing before you go on.

## Step 3: the work

**An app session:**

1. Check the app page's `status:`. `planned` means that the owner has not approved the app yet: say so and stop.
2. Read the app page's `## Deviations`. They change the rules for this app.
3. List the open milestones. The repo is on the app page:

   ```bash
   gh api "repos/<owner>/<repo>/milestones?state=open" --jq '.[] | "\(.number) \(.title): \(.open_issues) open, \(.closed_issues) closed"'
   ```

   The current one is the one the handoff's Next Steps name, or the one its issues are in. Otherwise it is the first in
   the plan that still has open issues. The plan's order is the number, unless a description says otherwise. A milestone
   that collects parked work is never the current one, unless the handoff names it.
4. If `roles/product/<app>/` exists and there is a handoff, look at what product decided since:
   `git log --oneline <base>..origin/main -- roles/product/<app>/`. The base is in the handoff.

**A role session** reads the documents its variation lists and the newest entries of its decision log. The brief prints
its role line. It looks at milestones only when its role plans them.

## Step 4: the brief

```
## <App or role>: <status>

**Handoff:** <its age, and what changed since>
**Milestone:** <title, open and closed issues>     (a role session: **Role:** <role> for <app>)
**Next:** <the first next step>
**Changed by product:** <what touches this milestone, or none>
**Deviations:** <those that matter now, or none>
```

If the session is not named `<session-name>`, ask the owner to type `/rename <session-name>`. If no wiki-agent is running,
say so in one line.

Get your worktree: `python3 scripts/session-worktree.py start <session-name>`, or `sync` if you already have one. Then
start with the next step. Do not wait to be told.

## The wiki-agent

1. Read `roles/wiki-agent.md` with the Read tool, the whole file.
2. `python3 scripts/handoff.py read wiki-agent`
3. `python3 scripts/repo-status.py --fetch`
4. Look which other sessions are running.
5. Tell the owner the state in a few lines: what is open, what blocks whom, what waits on the owner.
