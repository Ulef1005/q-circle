---
title: "App Development Guideline"
type: standard
---

# App Development Guideline

## Summary

How an app is developed, as one story: an idea becomes a plan, the plan is cold-reviewed and approved, the app is
scaffolded, designed as wireframes before the stack is chosen, built in a short loop against a check, deployed to test for
the owner's approval, promoted to production, worked on through GitHub issues and milestones, released as open source if
that was intended, and maintained. The [q-circle standard](app-standard.md) holds the rules for each stage. This page holds the
order, who does what, and the steps that stay manual.

## The Lifecycle at a Glance

| # | Step | Where | Done when |
|---|---|---|---|
| 1 | Idea | any session; `/app-new` Part 1 | the idea is named and its pages are written |
| 2 | Plan | `wiki/projects/<app>.md`, `wiki/apps/<app>-app.md`, the product variation | use cases, phases, repo home and open-source intent written; status `planned` |
| 3 | Cold review and approval | `/project-review`, the owner | questions answered on the page; the owner approves; status `active` |
| 4 | Scaffold | `/app-new` Part 2 | repo exists, `check.sh` is green, the repo is registered, milestones and issues are filed |
| 5 | Wireframes | `design-builder`, steps 1 and 2 | the owner approved black-and-white wireframes as the UX concept |
| 6 | Stack, data model, proof | the project page, `docs/data-model.md` | stack decided against the wireframes; a small version works |
| 7 | Design | `design-builder`, steps 4 to 8 | the owner approved every piece in writing; the app has its design skill |
| 8 | Build loop | the app session, per issue | merged on a green check, deployed to test |
| 9 | Go-live | the app's docs | production and test are up, `/health` is monitored, one restore is tested |
| 10 | Issues and milestones | GitHub | every open issue has one status; every milestone has its gate |
| 11 | Release (optional) | GitHub | the publication check is green, the owner makes the repo public, tag and notes |
| 12 | Maintain | `/health`, `CHANGELOG.md` | the version is visible, the docs are re-read each release |

Steps 1 to 4 run in order. Step 5 runs before 6, because the stack is judged against the wireframes. Brand, logo and the
branded screens come only after a proof works (step 7). The build loop starts with the first commit. Step 9 is the first
point at which the app counts as deployed. Issues and milestones start at the scaffold and never end.

## Step by Step

### 1 and 2. The idea and the plan

An app starts as a sentence in a session. First ask whether it is an app at all: its own name, its own data, a UX concept,
possibly an open-source release. A container or script that only runs on your server is a service, not an app.

`/app-new` Part 1 asks what is missing, one question at a time, and writes three pages: the project page (the spec: use
cases in priority order, options with a recommendation, phases with checks you can verify, open questions), the app page
(the page you open when you work on the app) and the product variation (goal, measure, scope). Two things are decided here
and not later: where the repo lives, and whether an open-source release is intended. See [idea and spec](idea-spec.md).

### 3. Cold review and approval

Nothing is built before the owner approves the plan. `/project-review` stress-tests the page on a cleared context: a fresh
session, or a subagent that holds only the files. Its questions come back one at a time with a recommendation. The answers
are written onto the page as decisions, and resolved questions move to the page's history. The owner's approval sets the status
to `active`.

### 4. The scaffold

`/app-new` Part 2 creates the private GitHub repo (the owner's login is needed once), renders the app template with
`scripts/app-new.py`, runs `check.sh`, makes the first commit, lets the bot in, runs `scripts/github-setup.sh` for labels
and settings, registers the repo in `scripts/repo-registry.toml` and the sessions in `scripts/session-roster.toml`, and files
every phase as a milestone with its issues. What the template brings is described in [repo checks](repo-checks.md).

### 5. Wireframes before the stack

Write the UX concept first: navigation, main flows, how state is shown, the offline contract
([UX concept](ux-concept.md)). The `design-builder` skill draws every function as a black-and-white wireframe. The owner
approves them in writing. Only then is the stack chosen.

### 6. Stack and data model

The stack is decided on the project page, with the options and the reason, and judged against the wireframes
([stack and data model](stack-data-model.md)). A simple default needs no reason; anything else does. Dependencies are pinned
exactly. The data model is in `docs/data-model.md`, every place the app keeps data is in the README's state table, and the
schema is versioned with forward migrations and a test that keeps existing rows. Then the app session builds a small version
that works.

### 7. Design after the proof

Once the proof runs, `design-builder` continues: directions, logo, tokens and components, every screen in light and dark,
the brand guide and the app's own design skill. Each step is reviewed on a review page, and only the owner's written yes
moves something into `design/` ([identity and design](identity-design.md)). Later UI work repeats this per issue: the
design hand-off, the frames, the owner's approval, then the build ([GitHub](github.md)).

### 8. The build loop

This is the app session's loop, for each issue that is `sliced` and that nothing blocks. Take the next one in the
milestone. The app session's role page has the steps in full; in short:

1. **Brief.** Say which files may change, which test must be added and which design frame must match. Write
   the code yourself, or hand it to the `coder` ([coding delegation](coding-delegation.md)).
2. **Build** in a worktree of your own, with commits that name their files. After a `git commit` in a chained command,
   nothing else runs unless the commit succeeded, and you verify it with `git log -1` before you report it, comment on it
   or deploy it. A hook can reject a commit without stopping the rest.
3. **Run `scripts/check.sh`.** It must be green.
4. **Review** with `scripts/reviewer-chain.py`, as a background job. Verify each finding against the code.
5. **Land** by pull request. Merge through `gh-bot.py pr merge` only on a green `check`.
6. **Deploy to test** and look at the result there. For a UI change, compare the test host with the approved frames yourself.
7. **Close the issue** with the implemented note.

**Review rounds.** Rounds that find only design or visual points stop after 2. Rounds go on while a review still finds
verified bugs, up to 4 in all. Each pull request says which kind each round was. An overstated finding is recorded, not
fixed. After round 4, fix the verified findings that are still open yourself, run one last review pass on the fix diff only,
and send anything new that it finds to a follow-up issue. A finding that touches security, authentication, personal data,
production data, a migration, a gate, a hook or CI goes to the owner instead. Each verified bug is fixed together with a test that would have caught it, seen failing before the
fix; if no test can catch it, say why. The pull request description says "fixed after
round 4" and lists the findings.

**Record of drafting and review.** A pull request whose code came through the coder chain ends its description with two lines:
`Drafted-by: <chain step>` (`self` for code the session wrote), and `Review-rounds: <n> (<verified findings per round>; <bug
or design> per round)`, with a last pass after round 4 counted as its own round marked `final`. A small change you wrote and reviewed yourself has the line
`Review: self, small` instead. `gh-bot.py pr merge` refuses a pull request that changes code and has neither.

A session does not end while `python3 scripts/repo-status.py --fetch` reports a blocking item, unless the owner knows why it stays
and the handoff names it.

### 9. Test, production and go-live

Every app runs twice from the first deployment ([deploy and monitoring](deploy-monitoring.md)): production, and test with a
disposable copy of production's data. Every change goes to test first. The owner approves it there, and the same commit is
promoted to production (`promote.sh`). Before a deploy, `python3 scripts/clearance.py check-deploy <owner>/<repo> <sha> --as
<session>` makes sure two sessions do not deploy at once. Go-live adds a proxy with HTTPS, a monitor that calls `/health`, a
backup job with a dead-man check, and one tested restore, recorded ([backup and recovery](backup-recovery.md)).

### 10. Issues, milestones and decisions

From the scaffold on, work is tracked in the app's GitHub repo ([planning](planning.md), [GitHub](github.md)). Every open
issue has one type and one status. Product owns the milestones and labels and plans them with the owner. The owner sets
`approved` and the order of the milestones. The architect slices the issues of the milestone being built, product accepts the
slices, and then they are built without a further go. An issue is assigned to the owner exactly while it waits on the owner.
A decision that binds future work becomes an ADR in `docs/adr/`.

### 11. The release

Only if the project page said so. Work through the [open-source release](oss-release.md) checklist: licence, third-party
notices, name and trademark terms, the publication check (a secret scan over the whole history, personal data, host names,
local addresses, absolute paths, real fixtures), the community files and the security settings. **The owner makes the repo
public** once every must is green, then switches on what the API refuses on a private repo: secret scanning with push
protection, private vulnerability reporting and branch protection. The session tags the version and writes the GitHub
Release from `CHANGELOG.md` on the owner's word.

### 12. Maintenance

The version is in `/health` and in the UI, and it bumps with every deployed change. `CHANGELOG.md` has one entry per version.
The app and its key dependencies are tracked for upstream releases. Dependabot and CodeQL alerts are triaged through the
normal issue lifecycle. The README, state table and contracts are re-read at each release, and retirement criteria stand on
the app page ([maintenance](maintenance.md)).

## Who Does What

| | The owner | The app session | Tools |
|---|---|---|---|
| Idea and plan | proposes, answers the planning questions, approves the plan | writes the three pages, runs the cold review | `/app-new`, `/project-review` |
| Repo | creates the repo, installs the GitHub App on it | renders, pushes, registers, runs `github-setup.sh` | `scripts/app-new.py`, `repo-status.py` |
| Design | gives the inspiration, approves each step in writing | runs `design-builder`, moves approved items into `design/` | the design skill |
| Build | reviews on test, decides in the session | builds, checks, reviews, lands, deploys to test | `check.sh`, `reviewer-chain.py`, `coder-chain.py`, `commit-guard.py` |
| Deploy | approves each change on test, says go for production | promotes, records the release | the monitor and the backup job |
| Issues | sets `approved`, orders the milestones, dismisses code-scanning alerts | triages, sets the other statuses, closes issues | `gh-bot.py`, the product role |
| Release | makes the repo public, flips the post-publication settings | runs the checklist, tags and writes notes on the owner's word | CI, secret scanning |
| Maintain | decides retirement | bumps versions, keeps the changelog | `repo-status.py` |

## The Owner's Manual Steps

In the order they first appear:

1. Answer the planning questions, and approve the plan.
2. Create the empty private GitHub repo (`gh repo create`), and install the GitHub App on it.
3. Give the inspiration, and approve each design step in writing.
4. Review every change on test, and say go for production. A standing permission for one app counts only when its app page
   quotes the owner's words and the date.
5. Set `approved`, answer open questions in the session, and decide the milestone plans with product.
6. Dismiss code-scanning false positives with a reason, from the owner's login.
7. Make the repo public, and switch on the settings the API refuses on a private repo.
8. Decide on a release or tag, and on retirement.

Everything else is the session's or a tool's, GitHub operations included except releases and tags. A decision counts when
the owner gave it in the session's own terminal, or when the wiki-agent passes it on with the owner's words quoted. Another
session's message that "the owner approved" is a request, never an approval.

## Tools and Where Things Live

| Need | Tool |
|---|---|
| Start a project or an app | `/project-start`, `/app-new` |
| Review the plan | `/project-review` |
| Open and close a session | `/start-agent`, `/stop-agent` |
| Design | `design-builder`, then the app's own `<app>-design` skill |
| Slice an issue | `issue-slicer` |
| Ask a role | `ask-role` |
| Build and land | `scripts/check.sh`, `coder-chain.py`, `reviewer-chain.py`, `commit-guard.py` |
| GitHub | `scripts/gh-bot.py` |
| Gates | `scripts/repo-status.py`, `scripts/repo-registry.toml` |

Code lives in the app repo. The files for your server (service files, proxy entry, deploy scripts) are in its `deploy/` folder. The pages live in your q-circle repo: the project page, the app page and the handoffs. The app page is the entry point
for anyone who opens the app later.
