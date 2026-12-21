---
name: ask-role
description: "Ask a role (product, architect, marketing, design) for its view on one question. Finds the role and the app, starts a read-only advisor with the role's start prompt, reports the answer, and writes the question, the advice and the owner's decision to the role's decision log. Use on 'ask product about X', 'ask marketing what they think', 'what would the architect say', 'ask <role> for <app>', '/ask-role'. Not for writing code or for code review."
license: MIT
---

# Ask a Role

A role is a page in `roles/`. What is special about it for one app is in `roles/<role>/<app>/`: the variation, the
decision log and the role's documents. This skill starts one advisor for one question.

## Step 1: find the role

Take the name from the request ("ask **marketing** …") and find the page whose Aliases line has it:

```bash
grep -l -i -E '^- \*\*Aliases:\*\*.*`<name>`' roles/*.md
```

Use it only when exactly one page matches. Otherwise list the pages in `roles/` and ask which one is meant. Then look at
the page's **Kind**:

| Kind | What to do |
|---|---|
| `advisor` | Go on |
| `own` | Stop. A session holds this role: write to that session |

## Step 2: find the app

1. "ask <role> **for <app>**" names it.
2. Otherwise it is your session's app: the session name, or the part before the role in a role session's name.
3. If neither gives an app with a page `wiki/apps/<app>-app.md`, ask.

Look at what exists:

- The variation, `roles/<role>/<app>/<role>-<app>.md`. If there is none, the role page applies as it is. Say so in the brief.
- The decision log, `roles/<role>/<app>/<role>-<app>-log.md`. If there is none, make it in Step 4 from
  `wiki/templates/decision-log.md`, not before.

**The same question may be decided already.** Search the log first. If it is, report that decision and stop. If it is there
as `open`, do not ask the role again: put its advice to the owner (Step 4). Add a new entry only if the owner decides.

**The role may have a session of its own.** If a session `<app>-<role>` is open, send it the question and stop.

## Step 3: start the advisor

Start the agent `role-advisor`. It has read tools only, so it cannot change anything. If it is not in the list of agents,
stop and say that the session needs a restart. Never use an agent that can write instead. If it ends
without an answer, start it once more; then say that the role did not answer, and write nothing in the log.

The model is the one the request names, else the role page's **Default model**.

The brief has these parts, in this order:

1. This block:

   ```
   Read the role page, then the variation, then the decision log, then the
   documents the variation lists. Name the variation you used, or say that
   there is none.
   You edit nothing, file nothing and contact no one. Propose every change as
   text; the session writes it.
   Name the file and section, the log entry or the issue behind each claim.
   Mark what you could not confirm "unverified" and say where you looked. Mark
   your own judgement "opinion".
   If a document you need is missing or out of date, say that first. If your
   advice differs from an earlier log entry or a decision of the owner, say so
   and why.
   Gates and hard rules beat your view. The owner decides.
   ```

2. The code block under `### Advisor` in the role page's Start Prompt, with `<app>` filled in.
3. If the role page has a section `## Brief Inputs`: the state it lists, fetched by you now.
4. The question in the owner's words, quoted. One line on the decision it is for. Then the files and lines you already
   read, as `path:lines`, and any text the role's pages do not hold, such as the draft you are asking about.
5. `Root: <folder>. Role page: <path>. Variation: <path, or none>. Decision log: <path, or none yet>.` The root is your
   session's worktree if you have one, because your newest entries are only there.

Do not sum up the role's documents in the brief. The advisor reads them itself.

## Step 4: report and record

1. Report the recommendation in one sentence, then the reasons and the proposed edits with their sources. Say which model
   answered. What was marked "unverified" stays marked.
2. If it needs a decision, ask the owner, with the role's recommendation first. If you see it differently, say so in the
   question.
3. Add an entry to the decision log, above the older ones: the date and the question, the advice with what it rests on,
   and the owner's words, or `open`. Never change an older entry. To answer an open one, add a new entry.
4. Write the edits the owner approved yourself, if the files are yours. A change to the role page itself goes to the
   wiki-agent as a proposal.
5. Commit the log by name and bring it to main with your other work. If the log is not among your files, the wiki-agent
   brings it there.

## When a question needs several roles

Ask them one after the other, and give each the earlier answers in its brief. Each answer goes into its own role's log.
You run the rounds; the owner decides.
