---
title: "GitHub: Pull Requests, Decisions and Approvals"
type: standard
---

# GitHub: Pull Requests, Decisions and Approvals

## Summary

How an app works with its GitHub repo: who writes to GitHub and how, how pull requests land, how decisions are recorded,
how the owner approves what they see, and when a UI fix is done. Milestones, issues, labels, status and slicing are in
[planning](planning.md) and are not repeated here. Part of the [q-circle standard](app-standard.md).

## Repo and Template

- **A new repo starts from the app template** through `/app-new`. GitHub's "Use this template" button does not copy labels,
  settings or Projects, so `scripts/github-setup.sh` adds them: the labels from `.github/labels.json`, the repo settings the
  API allows on a private repo, and a check that the agents' GitHub App is installed. It needs the owner's login, so ask
  first. `--dry-run` shows what it would do.
- **The template ships** `.github/` (issue forms, workflows including the `check`, Dependabot settings), the community files
  (`LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`), `docs/adr/` with a template and an index, and the
  layout described in [repo checks](repo-checks.md).
- **Head branches are deleted on merge.** Every app repo has "Automatically delete head branches" on (Settings, General,
  Pull Requests). `scripts/github-setup.sh` sets it. The agents' GitHub App cannot change it, so the owner runs the script or
  ticks the box once. Without it, merged branches pile up.
- **The public-snapshot test runs in `check.sh`** with a file of private patterns. Text added later never names private hosts.
  When the pattern list grows, the app session fixes the matches in the same week.
- **Visibility.** An app starts private and goes public at its own [open-source release](oss-release.md). Until then `main`
  carries a temporary status README: a pre-release banner, a status table, a link to the open milestones, and the licence
  and trademark lines. It names no host, no house wiring and no cutover state, because private files go public at the flip.
  The full README replaces it at release.
- **Back up the repo** to one more place than GitHub, for example a scheduled clone.

## Who Writes to GitHub

- **All agents act through one GitHub App**, so the owner can tell their own actions from the agents'. Comments, labels and
  closes show as `<app>[bot]`; the owner's show as the owner. `scripts/gh-bot.py --repo <owner>/<repo> -- <gh args>` runs
  `gh` as the bot, and `--batch <file>` runs one call per line on one token, for bulk set-up such as milestones and many
  issues. Reading with `gh` is fine; writing issues and labels with plain `gh` is not.
- **Permissions.** The App has Contents, Issues, Pull requests, Workflows and Actions (read and write), and Checks and Metadata (read).
  Each call gets its own token with less: Issues and Pull requests, and Contents write only for a `pr` or `release` call or
  a branch delete, Actions write only to start a workflow. The owner creates the App, installs it on each repo and keeps
  its key outside every repo.
- **What the bot cannot do:** reach projects owned by a personal account, or dismiss code-scanning alerts. Those keep using the
  owner's login. Dependabot answers only to users with write access, so a `@dependabot rebase` comment from the bot is
  ignored and the pull request stays red on its old base. Bring it up to date with
  `gh-bot.py --repo <owner>/<repo> -- pr update-branch <n>`, which merges `main` into the pull request branch.
- **GitHub operations are the session's own decision, except releases and tags.** A session opens and merges pull requests once
  the check is green and the review before land has run with its findings verified. It closes issues it has resolved or found
  superseded, deletes merged branches and runs workflows, all through `gh-bot.py`, and names each in its handoff.
  Releases and version tags stay the owner's: they run through `gh-bot.py` only on the owner's word, with that word and the
  commands recorded.
- **Multi-line bodies go through `--body-file <file>`,** never inline, so quoting cannot cut or alter the text.
- **A pull request with no CI run.** A pull request created through the bot sometimes gets no `pull_request` run, and
  `gh pr checks` shows "no checks reported" indefinitely. After a few minutes, close and reopen it through the bot. Also,
  `gh pr checks <n> --watch` returns at once on "no checks reported" right after a push, before the run exists. Poll until a
  pass or fail line for the pull request's last commit appears, and merge only then.
- **Decisions are written down, not quoted, on GitHub.** Anything written to GitHub or committed to an app repo that records a
  decision (issues, milestones, pull requests, comments, reviews, release notes, ADRs, commit messages) states the decision
  itself, with no quote of the owner and no "the owner decided": once decided, the decision is the fact. The owner's wording
  stays in the decision logs. A gate commit carries `Gate-Approved: <date> <what was approved>`; a later commit that records
  the approval of an earlier one adds that commit's short SHA in brackets.

## Pull Requests and Landings

A code change in a GitHub repo lands by pull request, because that is where the tests run. A changelog, a deck or a note may
go straight to `main`; the push run there checks them.

| Topic | Rule |
|---|---|
| How many | One pull request per concern: one feature, or one batch of related fixes (same issue, review round or area), with a commit per fix. Unrelated changes are split |
| Size | Aim for 100 to 400 changed lines without generated files. Over about 1,000, split by concern. Nothing of 20 lines or fewer travels alone unless it is urgent |
| Open at once | One open pull request per session and repo, three per repo. More may wait as drafts for the owner's design approval |
| Stacks | None. A dependent stack lands as one pull request |
| Drafts | A draft shows work and runs no check (`if: !github.event.pull_request.draft`, plus the `ready_for_review` trigger). "Ready" starts the one run. Draft events get their own concurrency group, so a late draft event cannot cancel the run started by "Ready" |
| When to push | Commit locally as often as you like. Push when the local tier is green and the work is ready for a run. Aim for two runs per pull request at most. A newer push cancels the older run |
| Merge order | Oldest green first. A pull request run tests the merge with `main` as it was then, so it is not re-run only because `main` moved. It is updated and re-run when it conflicts or touches the same files as a merge since. The `check` runs again on every push to `main`; that is the check after the merge |
| Dependabot | Weekly. Minor and patch updates are grouped into one pull request per ecosystem. Each major gets its own. Pins that depend on each other share one group, listed first and without `update-types`, so they move together. `open-pull-requests-limit: 10`, so open majors cannot hold back the group pull request. Merge them in the same pass as your own pull requests |
| Docs-only | The same rules. Where the repo has a docs-only fast path, it skips the app tests; where it has none, the whole check runs |
| Urgent fix | Alone and first, still by pull request, and the title says so |

A failed run is fixed locally and pushed once. `[skip ci]` is not used: paths decide what runs. The limits are guidance, not
enforced by code; outliers go to the owner.

- **A session merges its own pull requests** once CI is green and the review is done, through `gh-bot.py pr merge`, which
  refuses a merge without a green `check` on the head commit. The owner's yes stays required for what the pull request deploys
  to production, for a release, and at the gates the app page names.
- **A pull request that conflicts with `main` merges `main` in.** No rebase and force-push while it is open, so its history
  and its review stay intact. Confirm that the merged tree equals the one the checks passed on.

## Decisions and ADRs

- **Ask in the session.** A decision needed from the owner during a task is put to the owner in the session, one question at
  a time (through the wiki-agent, where one runs). The result goes on the issue it affects. While it is open, that issue
  carries `waiting-on-owner`, and work that does not depend on it goes on. There are no "decision" issues.
- **Record it as an ADR.** When the owner has decided, write `docs/adr/NNNN-kebab-title.md` from `docs/adr/0000-template.md`
  (status, date, context, options, decision, consequences, links). Add a row to `docs/adr/README.md` and link it on the issue.
- **Only decisions that bind future work get an ADR:** the API contract, the data model, the licence, the scope, a dependency
  or a security rule. UI details and bug fixes do not.
- **An accepted ADR is not edited.** A change is a new ADR, and the old one becomes "superseded by NNNN".

## Design on GitHub

- **The design hand-off.** Whoever sets `ui-design` on an issue writes the hand-off in the same step, as one issue comment
  headed `Design hand-off: #<n> <title>`. When the issue's decisions change, the comment is edited in place, not duplicated.
  The comment is public with the repo, so every datum in it is made up.
  It lists: what to read (`design/BRAND.md`, the `<app>-design` skill, the screens the work extends, `DESIGN-CHECK.md`); what
  to design (each screen and state with its purpose, content, interactions and place in the navigation); devices and themes;
  the rules, and any change that wins over the design; what stays out; and the deliverable. The deliverable is screens named
  by section, state, width and theme, reviewed on the review page and posted back as the design frames comment. The
  owner's written approval removes `ui-design`.
- **Design frames on an enhancement.** When an enhancement's UI is designed, its frames are posted to the issue as one
  comment: one embedded frame per state, plus light and dark links per size, from `design/screens/NN-<screen>/` on `main`.
- **Visual approval in the issue.** The owner approves UI by looking. After a fix has landed and runs on test, the session
  takes viewport shots with a headless browser at 1440 by 900 and 390 by 844 (mobile emulation with touch), light theme, two
  per page: the top, then one screen down. Full-page shots fail when the shell scrolls an inner container. The shots are
  committed to a branch `design-audit` under `shots/<issue>/<page>-<width>[-2].png`, which is never merged, so `main` stays
  clean, and embedded through `raw` URLs. One comment per issue holds a table: the design frame, the app at the top, the app
  scrolled, and a "what to check" list.
- **Check every image before you hand it over.** Open each screenshot or frame you post, compare it with the design frame or
  the issue, and fix what is off before the owner sees it. DOM measurements and tests still run (sizes, computed styles,
  text, image load state); they find layout faults, and looking finds the rest.
- **When the owner replies.** An enhancement closes on its successful deploy with the implemented note and its screenshots.
  The owner replies on the closed issue or reopens it when something is off. A bug fix needs no screenshots.
- **Design audits.** One tracking issue per audited page ("Design audit vN: <page>", label `documentation`) holds a findings
  table: id, finding, severity (functional, visible or cosmetic), the task that fixes it, and what is logged and not fixed.
  Cosmetic findings are logged only. At most two fix rounds per page; what remains is logged. Findings are checked against
  `design/` and `DESIGN-CHECK.md`, and against the four rules on how the app feels in the [UX concept](ux-concept.md): waits, tap
  feedback, platform patterns, and what each screen shows.
- **The issue is current in the same step.** Whoever built an issue updates it together with the merge or the deploy: each done check
  that is met is ticked with its evidence, and the issue is closed when all are. One that stays open ends with the line
  `Open because: <what is missing>, waits on <who>`. A merged change on an issue without ticks or that line is a miss, and the next
  session that finds it repairs it before it builds.

## Definition of Done for a UI Fix

1. The finding is verified against `design/` (`DESIGN-CHECK.md`) before building.
2. `scripts/check.sh` passes, and so does the docs check: the change carries its `docs/` update or a `Docs: none` trailer.
3. The review ran (`scripts/reviewer-chain.py`) and each finding was verified, within the review-round rule in
   [app-development-guideline](app-development-guideline.md): rounds that find only design points stop after two, and the
   ceiling is four.
4. It is landed and deployed to test.
5. For an enhancement, the screenshots are posted to the issue.
6. The session closes the issue with the implemented note: **Fix / Test / deployed to test at `<sha>`**, or to production,
   tag `prod-<sha>`. It does not wait for the owner.

A bug fix is done after step 4: the session posts the same closing note, filling the bug template's maintainer part, and
closes the issue.

**Every approved variant is compared.** A UI issue closes only after every approved frame and state it names has been
compared with the test host, at each width the design draws. A frame that the frame check has no target for is compared by
hand, and the implemented note says so.

## Code Scanning

CodeQL's default setup runs on every push to `main`.

- **Triage every open alert.** A real finding becomes a `bug` issue that names the alerts and lines, and is fixed through the
  normal lifecycle. A false positive, test-only code or an accepted low risk is dismissed in GitHub with the matching reason
  (`false positive`, `used in tests`, `won't fix`) and a one-line comment that says why, never without one.
- **A fix CodeQL cannot see is a false positive,** and so is an edited line under a dismissed alert, which comes back as a
  new alert. Dismiss with a comment naming the fixing commit and the helper. Do not exclude a query in the CodeQL config: it
  would hide the next real one.
- **Dismissals use the owner's login,** because the bot has no code-scanning permission.
- **Done when** code scanning shows 0 open alerts after the analysis of the landed commit. The bug's closing note says so.

## Release Order

- **The order:** the release commit; the full local gate; the candidate on the test instance
  once, including the schema upgrade on a copy of the real data; production only after the owner's yes and a checked backup
  ([deploy and monitoring](deploy-monitoring.md)); then the session tags the SHA the owner names.
  The tag starts its CI and the image build, which are checked as in [OSS release](oss-release.md).
- **A fix to a released version starts from its release tag,** not from `main`. It lands by pull request on a branch `release/<version>`,
  and goes to test and prod from there. Afterwards test gets `main` again, and the fix goes to `main` too.
- **A release is done** only when you have seen its release page (`gh release view <tag>`) and the version running in
  production matches the tag. Report both. An app that is not deployed, or has no GitHub repo, reports only what applies.
- After each release to production, the issues it shipped get a comment with the production tag.

## Done When

- [ ] The repo is created from the template, and `scripts/github-setup.sh` has run (labels, branch deletion on merge)
- [ ] Issue forms are on `main`, and `docs/adr/` has its template and index
- [ ] The README links the open milestones, and a temporary status README stands until the release
- [ ] Agents write to GitHub only through `scripts/gh-bot.py`
