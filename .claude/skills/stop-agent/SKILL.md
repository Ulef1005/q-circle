---
name: stop-agent
description: "Stop a session so the next one can pick up: writes the handoff, commits and pushes this session's files, and checks that nothing is left behind. Use on '/stop-agent', 'stop', 'close the session', 'write a handoff', 'context is full', 'that's all for today', and always before /clear."
license: MIT
---

# Stop an Agent

What is not in the handoff, a page or an issue is gone after `/clear`.

**If the context is nearly full,** do Steps 1 and 2 at once, then the rest as far as it goes.

## Step 1: write the handoff

Every app session, role session, project session and the wiki-agent writes one. Another session writes one only when the
owner asks.

**First check the old one's open threads:** `python3 scripts/handoff.py threads <session-name>`. It looks up every issue, pull
request and branch a thread names. `resolved` says only that they are all closed or merged. Drop such a thread when its work is
done too, and name it in your report. Keep the `open` ones. An `unchecked` one you keep gets the note "(not checked)".

The file is `wiki/handoffs/<session-name>-handoff.md` in your worktree. There is one per name, and you write over the old
one: git keeps the earlier versions. The shape is in `wiki/templates/handoff.md`.

- **`created:`** stays as it was in the first version.
- **`project:`** links the project page. An app without one links its app page, and the wiki-agent links
  `roles/wiki-agent.md`. A role session has `role:` instead, with a link to its variation.

| Section | What goes in |
|---|---|
| Summary | The app or project, and what this session did. Two to four sentences |
| Read First | First the link to your role page in `roles/` (a project session: to `CLAUDE.md`). Then only what the next session needs before it starts |
| State | First what `python3 scripts/handoff.py state <session-name>` prints, unchanged. Then what no tool knows: what runs on test and on production, what is still running |
| Open Threads | Unfinished work: who has it, where it stopped, what comes next. Also what you tried that did not work, with the reason, so nobody tries it again |
| Next Steps | The next tasks in order, with issue numbers |
| Do Not Touch | What must stay as it is, and why. Leave it out if there is nothing |

Write it for someone who knows nothing about this conversation. Facts, not rules: rules are on the pages you link. Look up
the state of issues and pull requests now; do not copy it from the old handoff.

Then stamp it and check it, in the worktree:

```bash
python3 scripts/handoff.py stamp wiki/handoffs/<session-name>-handoff.md
python3 scripts/handoff.py check wiki/handoffs/<session-name>-handoff.md
```

The check must show no error. Never type `written:` or `base:` yourself.

## Step 2: commit and push

1. `git status --short`. Know which files are yours. Leave everything else alone.
2. Put your commit message in a file outside the repo, then commit your files by name:

   ```bash
   python3 scripts/gcommit.py <message-file> <each file you changed>
   ```

3. In your worktree: `python3 scripts/session-worktree.py sync <session-name>`. A conflict goes to the wiki-agent. Then
   `python3 scripts/clearance.py consolidate <session-name>`, which brings your files to main and pushes them. If it
   answers `wait`, ask the wiki-agent.

   The wiki-agent is not in the session list, so it syncs the same way and then runs
   `python3 scripts/session-worktree.py consolidate wiki-agent`. When main itself holds commits that are not pushed, it looks at
   `git log origin/main..main` first and pushes only its own.
4. In an app's repo: push your branches. Work that is not finished stays on its branch, and the handoff names it.

The next session reads the handoff from GitHub. Until it is on main there, it does not exist.

## Step 3: check that nothing is left

**Permissions that have run out.** A permission the owner gave for a limited time names its end date. Remove your own that have
passed, without asking, and say so in the report. One without a date stays, and another session's is not yours to remove.

```bash
python3 scripts/repo-status.py --fetch
```

Settle every blocking line that is yours: commit, push, or remove a worktree that is merged and clean. If one has to stay,
tell the owner why, and write it under Open Threads.

## Step 4: report

Three things, in a few lines: what is done, what waits on the owner, and how to go on:

```
/clear
/start-agent <session-name>       (a project without an app: /project-open <session-name>)
```

A session cannot clear itself. The owner types both.
