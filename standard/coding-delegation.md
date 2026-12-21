---
title: "Coding Delegation"
type: standard
---

# Coding Delegation

## Summary

Who writes, drafts and reviews code, and how it lands. Every session writes, tests and commits its own code. It may also hand a well-described task to the `coder` subagent, which gets every piece of code from the drafting chain. Other models only draft (`scripts/coder-chain.py`) and review (`scripts/reviewer-chain.py`) through two chains. Their models, providers and order are data in `scripts/model-chains.toml` and are named nowhere else. Code lands by pull request on a green check.

## Who Does What

| Role | Runs as | Used for |
|---|---|---|
| Session (app session, wiki-agent) | Claude Code | plans, tests, commits, reviews what the chains return, deploys, keeps the wiki |
| `coder` subagent | `.claude/agents/coder.md`, started with the model `coder-chain.py --agent-model` prints | builds one well-described task: gets the code from the drafting chain, applies it, tests it, commits if the brief says so, reports. Counts as the session. Never writes code by hand |
| Drafting chain | `scripts/coder-chain.py` | drafts code as a diff from the models of `[[draft]]` in `scripts/model-chains.toml`. It prints the family of the model that answered, for the review |
| Review chain | `scripts/reviewer-chain.py`, the `reviewer-chain` skill | read-only review before land, in any repo. The session checks each finding against the code before it acts |

The owner may name a model for one call (`--model`). A model that is not a step of the chain runs only on the owner's word, per call. A model is added to a chain only as a step in `scripts/model-chains.toml`. Never use a model to do something that a permission check refused.

**Small changes.** A change that takes about 10 tool calls or fewer, and touches no security, authentication or personal data, production data or migration, hook, gate, permission, CI, schema or chain script, needs no second model. It lands after the session's own review: the full diff read, an edge-case pass and the tests, with a `Review: self, small` trailer. The edge-case pass covers an interrupted or half-finished run, missing, None or empty values, and what runs at import or start-up.

## The Coder Brief and Report

A brief to the coder states:

- the change, in a few lines
- the `path:line-range` pointers to what the session already read
- the exact build and test commands
- what "done" means
- the worktree, and the q-circle folder that holds `scripts/`
- the path of the engineer variation for the app, when one exists

The coder calls `coder-chain.py <worktree> --brief <file> --files <files it may change>`, with `--new`, `--context` and `--test "<command>"` where the brief calls for them. `--test` makes the chain retry on a failing test before the session sees the draft. Give every run its own `--out` folder. However the run ends, the script writes a `DONE` file there with the result, so a caller that lost the run can still read how it went. The coder applies the patch with `git apply` and runs the tests and the repo's check. On a failure it calls the script again with the error. It does not repair the code by hand.

| Exit code | Meaning |
|---|---|
| 0 | Go on with the patch |
| 1, 2, 3 | Correct the call and try once more, then report `blocked` |
| 4 | No model passed the test. The patch exists but fails |
| 75 | Every model is used up. Report `blocked`; the session asks the owner and substitutes nothing |

- The chain refuses a change by its kind (deleting, renaming, making a file executable). The coder does that step itself with `git rm`, `git mv` or `chmod`, with no content edit.
- A change to a file the chain will not send (a secret-looking name) or one over its size limit is reported `blocked`.
- The report starts with `done`, `question`, `blocked` or `handoff` on a line of its own. After two failures with different causes the coder stops as `blocked`. Near its context limit it reports `handoff`: what is done, half done and ruled out, and what comes next. Then the files and commit, the model family the script printed, what it ran with the real output, and every choice the brief did not cover.
- A correction goes to a running coder as a message.

## Review

- **Started as a tracked background job.** Run `scripts/reviewer-chain.py` with the Bash tool's `run_in_background`, never in the foreground and never detached with `&`, `nohup` or `setsid`. `scripts/commit-guard.py` blocks any other start in sessions that load it. A session in another repo follows the rule itself.
- **Independence.** Pass the author's family: `reviewer-chain.py <repo> <target> --author <family>`. A reviewer of that family is skipped. A change you wrote yourself has the family `claude`. A change drafted by two families needs every author family skipped, and the script takes one.
- **Review context.** When the change belongs to an issue or an approved plan, put that text in a file and pass it with `--context <file>`, once for each file. The reviewer reports where the change departs from it, apart from its bug findings. The text goes to the same provider as the code, so no private data goes in. The scripts refuse a secret-looking file, a path through a link and a file over 30,000 bytes. Pass only a context file the session wrote itself. When a code-reviewer variation exists for the app, its text goes into the context file too.
- **When no reviewer is left** (exit 76: each failed, or was of the author's family), ask the owner and substitute nothing. If you have only Claude and Claude wrote the code, the owner may allow a Claude model: run without `--author` and say so in the pull request.
- **Check every finding** against the code. It is real (fix it, with a test that would have caught it), real but meant that way (say why), or wrong (say what the code does). Never pass on the raw list. If the reviewer says it could not check something, that part is not reviewed.
- **Rounds.** Review again when you changed more than a few lines. Go on while the findings are real bugs, up to four rounds. Stop after two rounds that only argue about design. From the second round on, pass the earlier findings, with what you did about each, as `--previous <file>`: the reviewer then checks the fixes instead of finding the same things again.
- **The pull request says** which model reviewed it, what it found and what you did about it. A drafted change names the model that drafted it.

## Context Limits and Subagents

- **A subagent's context is limited.** What a later step needs goes into the handoff or a page, and a file is read again before it is edited.
- **Lookups** go to a cheap read-only agent that starts without the repo contract. Its brief states the question, the scope and what the answer is for.
- **Advisors** (`role-advisor`) run at medium effort, with a turn limit, and answer with what they have by the end of it.
- **Cheaper subagent models.** A session may give subagents a cheaper model for searches, triage and mechanical edits. The coder's model comes from the chain file, and a role subagent runs on the model its role page names.

## Session Worktrees

This section is about the q-circle repo. In an app's repo, work also happens in a worktree, but lands by pull request.

A session works in its own worktree and branch, never in the shared checkout. Several sessions share one repo this way without touching each other's files. The wiki-agent stays on main.

- **Commands:** `python3 scripts/session-worktree.py start <name>`, `status`, `sync <name>` (rebase the session onto main; do it at the start of each task), `consolidate <name> [--dry-run]` and `remove <name>`. Exit codes: 0 ok, 1 error or finding, 2 usage, 3 rebase conflict.
- **Bring it to main** with `python3 scripts/clearance.py consolidate <name>`, never with `session-worktree.py consolidate`: only the first checks that the paths are the session's own. The second is for the wiki-agent. On `wait` it asks the wiki-agent. Anything else is the wiki-agent's operation.
- **Consolidation** rebases the session onto the main tip, checks that no commit was lost, runs the repo gate, fast-forwards main and pushes. A conflict aborts and exits 3 with the paths. Dropping content needs the owner's yes.
- **"Without loss"** means every commit of the session branch has a patch-equivalent commit on main, or a pair with the same subject that keeps every added and removed non-blank line. It does not prove line order, blank lines, binary files, mode changes or that the combined result is right. The gate does that. The check fails closed, and cases it flags that are not real losses go to a person.
- **One lock per repo** serialises `session-worktree.py`.
- **The gate:** a dirty session worktree blocks. A session branch ahead of main warns as `unconsolidated`. A merged branch that still exists is informational.
- **Shared append-only files** merge as a union (`.gitattributes`): both sides' lines stay.
- **Remove a worktree** that is clean and whose commits are all on main or pushed, together with its fully merged branch. Never remove the main checkout, or a worktree with uncommitted or unpushed work.

## Close Gate

Before a session ends, run `python3 scripts/repo-status.py --fetch`. It must show no blocking item. If one has to stay, the owner is told why and the handoff names it. It reports, across the registered repos and the session worktrees: uncommitted paths, commits ahead of upstream, main checkouts that are behind, commits to a gate file without a `Gate-Approved` trailer, and folders the registry does not know. A change made directly on a deployed server is committed and pushed before the session ends.

## Done When

- [ ] The session wrote the code itself, or the coder built it through the drafting chain
- [ ] Each change was reviewed through `reviewer-chain.py` with the author's family, or carries `Review: self, small`
- [ ] Every finding was checked against the code
- [ ] The work was done in a worktree and is on main: by `clearance.py consolidate` in the q-circle repo, by pull request in an app's repo
- [ ] `repo-status.py --fetch` shows no blocking item, or the owner knows why one stays and the handoff names it
