---
name: issue-slicer
description: "Cut an issue into steps that can be built: the architect checks the use case against the code and cuts it, a fresh reader looks for gaps, product accepts, and the result goes on the issue with its labels. Use on 'slice issue #N', 'slice the first issues of milestone X', 'can an agent build #N', 'make #N agent-buildable', '/issue-slicer'. Not for filing or sorting issues (product), building them (the app session) or code review (reviewer-chain)."
license: MIT
---

# Slice an Issue

An approved issue says what someone needs. A sliced one also says what to change in the code, in which order, and how to
tell that each step is done. Whoever builds it does not have to decide anything.

The **architect** cuts, **product** accepts, and you write. You are the product session, or the app session when there is
none. Everything you write on GitHub goes through `scripts/gh-bot.py`.

## Step 1: what to slice

- One issue, or the first issues of a milestone together. Slice together what shares a data shape, or the slices will not
  fit each other.
- Only issues in the milestone that is being built. The code changes too much for slices made in advance.
- The issue is `approved`. A bug is `triaged` and says how to reproduce it.

Read each issue with its comments: `gh issue view <N> --repo <owner>/<repo> --comments`. It needs a use case and a way to
tell that it is done. If one is missing, product adds it first.

In the app's repo, run `git fetch -q origin`, then `git rev-parse --short origin/main`. Write the commit down: the slices
are true for this one.

## Step 2: the architect cuts

Use `ask-role` for `architect`, with this in the brief:

- The use case and the done checks, quoted from the issue.
- The folder of the app's repo, the commit, and the files the issue names. They may be out of date.
- This question:

  ```
  Check this use case against the code at <commit>. Give:
  (a) the target state: what exists after the change, by module and data shape
  (b) the slices: steps in the order to build them, each with the files it
      touches and a check that a test or a command can prove
  (c) for each of the five criteria below, met or not, and why
  (d) the effort: S, M or L
  (e) if there are several issues: the shapes they share, and any gap between them
  ```

  followed by the five criteria from Step 5.

Run it on `opus`: name the model in the request. The architect's own default is for advice on the data model.

The advisor reads the files as they are in the folder. If that folder is not at the commit, give it a worktree that is:
`git worktree add --detach <folder> <commit>`, and remove it afterwards.

## Step 3: a fresh reader looks for gaps

Start a read-only agent (`role-advisor`) on another model than yours. Give it the use case, the slices, the folder and the commit. Do not give it the
architect's reasons. Ask:

```
Would building these slices in this order meet the use case and its done checks?
Name every gap: a file that does not exist, a step that is missing, a check that
cannot be run, a shape on which two slices disagree.
```

Several issues go to one reader together. Gaps between issues show only there. Close every gap. If that changes the design,
ask the architect again.

## Step 4: product accepts

Product reads the slices against the use case and accepts them, or sends them back with the reason. If the slices change
what the user gets, product decides: slice again, cut the scope or move the issue. That goes on the issue and into
product's decision log.

A question only the owner can answer goes on the issue, with the label `waiting-on-owner`. This issue stops there.

## Step 5: write it on the issue

**The comment:**

```
## Slicing (checked against main <commit>)

**Target state:** …

**Slices:**
1. <step>. Files: … Done when: <test or command>
2. …

**Agent-buildable:** yes | no: <the criterion that fails, and what would meet it>

Cut by the architect, read cold, accepted by product, <date>.
```

**One sub-issue per slice,** right after the comment and before the labels, when there are two slices or more. A single slice
stays in the comment. Save the comment's text to a file, then:

```bash
python3 scripts/file-subissues.py --repo <owner>/<repo> --milestone "<milestone>" --parent <N>=<file> --blocks <N>.2:<N>.1 --dry-run
```

Run it again without `--dry-run`. Each slice becomes an issue "#N slice K: …", linked under its parent, in the parent's milestone and
labelled `sliced`. `--blocks A:B` says that slice A waits for slice B. The use-case issue stays the parent: it keeps the
done checks for the whole. End the slicing comment with a line that names the sub-issues.

**The labels,** in one `issue edit`:

- the status `sliced` in place of `approved` or `triaged`. It means: build it
- `effort: S`, `effort: M` or `effort: L`, in place of an older one
- `agent-buildable`, only when all five hold:
  1. The agent can run every done check itself: no live account, no device, no production data, nobody who has to look.
  2. No design question and no decision of the owner is open.
  3. Nothing in it needs a yes: no step in production, no deletion, no change to hooks or permissions.
  4. It was checked against the commit in the comment.
  5. No open issue blocks it.

An issue that is not agent-buildable is fine. The app session builds it, and the comment says what stood in the way.

## Afterwards

- If the issue or its slices change, the status goes back to `approved` (a bug: `triaged`) and `agent-buildable` comes off.
  Slice it again, and change its sub-issues too: file a new slice, close a dropped one with a comment.
- The pull request of a slice says `Closes #<sub-issue>`, and the bar on the parent moves. The parent is closed by product or the app
  session, once its own done checks hold.
- Before building, compare the commit with main. If a file named in the slices has changed, check those slices first.
- A builder who finds that the use case is wrong stops and says so on the issue. Product decides, as in Step 4.
