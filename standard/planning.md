---
title: "Planning on GitHub"
type: standard
---

# Planning on GitHub

## Summary

Milestones are the plan, issues are the work, and labels say where each issue stands. This page says who decides, how to set
up a milestone, how an issue moves from filed to closed, and how a milestone ends. Pull requests, decisions and design
reviews are in [GitHub](github.md).

## Who Decides

- **Product** looks after milestones, issues and labels. Without a product session, the app session does it.
- **The owner decides** which milestones exist and their order. Product proposes, the owner answers in the session, and the
  result goes on GitHub.
- **Every write** goes through `scripts/gh-bot.py`, never through the owner's login. The few things the bot cannot do are listed in
  [GitHub](github.md).

## The Plan Is the Open Milestones

- **Their order is the plan.** There are no due dates, no board and no "now, next, later" labels.
- **Everything planned is in a milestone.** An issue has none only until product has planned it.
- **Hard order:** an issue is never in an earlier milestone than one that blocks it. A parent is in the same milestone as its
  sub-issues. An issue goes where it can be closed: if its check needs work from a later milestone, it belongs there.
- **The app page** links to the milestones and names the parked ones. It does not copy their status.

## Ideas

Every idea of the owner's is saved as a page in `wiki/ideas/`, in the owner's words. The wiki-agent does that.

**It becomes an issue as soon as it is saved.** The issue goes into the app's repo. An idea for an app that does not exist yet
goes into your q-circle repo, and moves to the app's repo once that exists. The page links to the issue and the issue to the
page. The issue starts as `enhancement` and `needs-triage`, and gets a milestone only when product plans it.

GitHub cannot move an issue from a private repo to a public one. Then file a new issue in the app's repo, close the old one with a
link to it, and link the idea's page to the new one.

If the issue cannot be filed, say so and file it as soon as it works. Look for the page and the issue first, so a second try makes
neither of them twice.

If the app's repo is public, so is the issue: leave out everything private, also the link to the page.

## Setting Up a Milestone

1. **One phase of the plan is one milestone.** The [app-new](../.claude/skills/app-new/SKILL.md) skill makes the first ones, after
   the owner has approved the plan.
2. **The description** opens with three lines, then how to tell that it is done and a rough duration ("2 to 3 weeks"):
   - **Goal:** one sentence with the outcome, not a list of tasks. It names the personas, and one check that shows the outcome
     after shipping: a count, a use, or a user's word.
   - **Order:** its issues in the order to build them.
   - **Why now:** why it stands where it does among the others, from evidence.
3. **The issues** are use cases, one each, with their done checks. How to build them is decided later, when they are sliced.
   "Blocked by" links show the hard order.
4. **The gate issue,** `Gate: <milestone>`, holds the checks as a task list. At first these are the goal's check and "every use case
   demonstrated". The detailed checks come when slicing ends, before the first code.
5. **A short deck** explains the goal: why, for whom, what changes for the user, what is out. It is a PDF in the app's
   `docs/milestones/`. It is due before the milestone's first issue closes. `scripts/deck-pdf.py` makes the PDF from slides kept as
   files.
6. **Work outside the app's repo** is still an issue there. It names the repo where the change lands.

**Parked milestones** hold work that nobody has committed to. They need no gate and no deck, and no session picks one as its current
milestone. Two are common: "On request and housekeeping", and "Bugs" for bugs that no other milestone needs.

## Issues

- **The issue is the spec.** There is no other document for a feature: its decisions, its design and what is out of scope are in the
  issue.
- **Forms.** `enhancement` asks for the job ("When ___, I want to ___, so I can ___"), who has it and how they do it today. `bug`
  asks what happened, what was expected and how to repeat it. Below a line, the maintainers add what triage finds out.
- **"Blocked by" only for hard order.** Then the mark can be believed. Issues designed together get a parent issue. Everything
  looser is a sentence under "Related".
- **Scope cuts go on the issue:** what was cut, where it went and who decided. Otherwise a closed issue reads as complete.

**Value and effort.** Every issue in a milestone has a `value:` label, and an `effort:` label once it is sliced. Gate issues have
neither.

| | High, or L | Medium, or M | Low, or S |
|---|---|---|---|
| **Value** | essential for the release, one of your users' top gaps, what sets the app apart, or work those depend on | asked for from outside, or a smaller job | a convenience nobody has asked for |
| **Effort** | the data model changes across features, or several screens and sources | a new screen or flow, a new data source, or an addition to the data model | one screen or one export; the data model stays |

## Labels

| Group | Labels |
|---|---|
| Type: exactly one | `bug`, `enhancement`, `question` (from an outside user), `documentation` |
| Status: exactly one on every open issue | `needs-triage`, `needs-info`, `possible-duplicate`, `triaged`, `candidate`, `approved`, `sliced`, `in-progress`, `to-verify` |
| Waiting | `waiting-on-owner`: the work waits on a decision of the owner's |
| Design | `ui-design`: new or changed screens need the owner's written yes before anyone builds |
| Build | `agent-buildable`: an agent can build it alone |
| Scope | `on-request`: built when an outside user asks. `housekeeping`: repo upkeep. `outside-request`: asked for by someone other than the owner |
| Score | `value: high`, `value: medium`, `value: low`, `effort: S`, `effort: M`, `effort: L` |
| Kept from GitHub | `accessibility`, `duplicate`, `good first issue`, `help wanted`, `invalid`, `wontfix` |

An app's own labels are listed in product's folder for that app.

## How an Issue Moves

| Status | Means | Who moves it on | Next |
|---|---|---|---|
| `needs-triage` | Just filed | the session that triages | `triaged`, `needs-info` or `possible-duplicate` |
| `needs-info` | Waiting for the person who filed it | their answer. Closed after 30 days without one | `needs-triage` |
| `possible-duplicate` | It may exist already | the owner | closed, or `triaged` |
| `triaged` | The type is known, it is no duplicate, and it holds no personal data | a session that works it out | `candidate` |
| `candidate` | Worked out, with its open decisions | **the owner** answers them | `approved` |
| `approved` | The owner said yes to the scope and the decisions | the slicing, when its milestone is being built | `sliced` |
| `sliced` | Cut into slices, read cold, accepted by product. It means: build it | the session that builds | `in-progress` |
| `in-progress` | Someone is building it. A comment names the task | the session that builds | `to-verify`, or closed |
| `to-verify` | Merged, not yet on test | the session, when it deploys | closed |

- **`approved` only on the owner's yes.** Product may set it and records the words in its decision log.
- **The owner's go to build is the order of the milestones.** Only issues in the milestone being built are sliced, and a sliced
  issue needs no further go.
- **"Fix this now" from the owner is also a go.** For a small fix, the way to reproduce it and the check that it is gone are the
  slicing. Comment with the owner's words and the date.
- **Bugs skip** `candidate`, `approved` and `to-verify`: from `triaged`, with a way to reproduce it, to `sliced`. They close once the
  fix is on test, with a test that covers it. A bug that needs a decision or new screens takes the full path.
- **Every issue closes with a note:** what was built, the test that covers it and where it runs. For a screen, add a picture. The
  owner reopens it if something is off.
- **After a release to production,** comment `Deployed to prod, tag prod-<sha>` on every issue it contains.
- **Assigned to the owner means: it waits on the owner.** That is so for `candidate`, `possible-duplicate`, `waiting-on-owner` and a
  gate that needs a decision. Nothing else has an assignee. GitHub's "Assigned to you" is then one inbox for all apps.
- **Change the status in one edit:** add the new one and remove the old one together.
- **Parent issues and gate issues** have no status.
- **Not built:** close as not planned, with `duplicate`, `wontfix` or `invalid`.

## Building a Milestone

1. **The hardest unknown first,** as a small experiment. Then what everything else needs. Then the use cases, from easy to hard.
2. **Screens before slicing ends,** if the milestone has new or changed ones. Product writes a briefing and the design role starts. The owner approves the
   screens in writing: [Identity and design](identity-design.md).
3. **Slice the first issues together** with what they share, before any code: the [issue-slicer](../.claude/skills/issue-slicer/SKILL.md)
   skill. The later ones follow when their turn comes. Each slice becomes a sub-issue, so the bar on the use case shows how far it is.
4. **Build.** The app session gives each `agent-buildable` issue to its own `coder` agent in its own worktree. Issues that share no files
   may run at the same time. They are merged one after the other. The app session runs the review, the tests and the check, and merges.
   It builds the other issues itself.
5. **If the slices do not fit the code,** the agent stops and hands the issue back. If the use case is wrong, the session says so on the
   issue, and product decides.
6. **A question for the owner** goes on the issue it blocks, with `waiting-on-owner`. The answer goes there too.

**Look at the plan again** at every gate and every release: what was learned, what outside users asked for, whether the order still holds.
Product proposes, the owner decides, and product writes the owner's words into its decision log.

## Closing a Milestone

1. **Review whole modules.** Before the gate, read everything since the last release as whole modules, not change by change. Look at
   least at real accounts, data, secrets, and docs against code. It is an issue of its own. Check every finding against the code.
   Product turns the real ones into issues.
2. **Turn the deck into a report:** the goal and the result, what was done, what changed and why, the important decisions, the proof for
   each check, what went well and badly, and what carries over. It says whether the goal's check is met, not met or too early. Not met
   becomes an issue.
3. **Pass on what holds for other apps.** The wiki-agent collects it for this standard.
4. **Close the gate** once every check is done. One that needs the owner, such as a release or an approval of screens, stays the
   owner's.
5. **Never write "closes" or "fixes" before a gate's number** in a commit or pull request. GitHub would close it.

The next milestone may start before that if the open checks only wait for time to pass. Moving a check to a later milestone is the
owner's decision.

## Checklist

- [ ] Every planned issue is in a milestone, with `value:`, and with `effort:` once it is sliced
- [ ] Every milestone has its goal, its order, its reason, a gate issue and a deck, unless it is parked
- [ ] Every open issue has exactly one type and one status, and an assignee only while it waits on the owner
- [ ] Every saved idea has its issue
- [ ] Before a gate: the modules are reviewed, the report is written
