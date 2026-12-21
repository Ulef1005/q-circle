---
title: "q-circle standard"
type: standard
---

# q-circle standard

## Summary

Every app meets the same standard: eleven stages, each with a check that says when it is done. The loop builds an app's features; the
standard makes sure that the app can be run, restored and handed on. The stages are a checklist, not a plan: an app's phases are its own.

## What Counts as an App

An app has its own name, logo and icons, its own data model, a UX concept and a backup concept. It may be released as open source. Usually
it is a web app you can install (a PWA). A container or a script that only runs on your server is a service: it needs a page on how to
run it, not this standard.

## Where Things Live

| What | Where |
|---|---|
| Code, data model, tests, screens (`design/`), docs | the app's own repo on GitHub, private until you release it. Never inside another app's repo |
| Milestones, issues, decisions | the same repo |
| What the server needs: service file, proxy entry, backup job | your repo for infrastructure, if you have one. The app's README links to it, because the app's repo alone does not show how it is run and backed up |
| The app page, with links and [deviations](deviations.md) | `wiki/apps/<app>-app.md` |
| The plan before there is a repo, and the story behind it | `wiki/projects/<app>.md` |
| The roles' documents | `roles/<role>/<app>/` |

Every app runs twice, as test and as production. A change reaches production only after the owner has approved it on test.

Version numbers and release notes are on GitHub and nowhere else. A copy goes stale.

## The Stages

| # | Stage | Done when |
|---|---|---|
| 1 | [Idea and spec](idea-spec.md) | the plan is approved, and the README links to the spec |
| 2 | [Identity and design](identity-design.md) | logo, icon, tokens, components and every screen are approved in writing, in `design/` |
| 3 | [Stack and data model](stack-data-model.md) | the stack is decided, the data model is written down, every change of the database has a version |
| 4 | [Repo and checks](repo-checks.md) | `scripts/check.sh` passes from a fresh clone and is the repo's check in `scripts/repo-registry.toml` |
| 5 | [Deploy and monitoring](deploy-monitoring.md) | test and production run, `/health` answers, the monitor is green |
| 6 | [Backup and recovery](backup-recovery.md) | every place with data is backed up, and one restore was tried and written down |
| 7 | [UX concept](ux-concept.md) | the black-and-white wireframes are approved; the list of screens and the offline rules are written |
| 8 | [Open-source release](oss-release.md), optional | licence, check before publishing, public repo |
| 9 | [Maintenance](maintenance.md) | the version is in `/health`, there is a changelog, and new versions of what you depend on are noticed |
| 10 | [Marketing](marketing.md), optional, with [Website](website.md) and [Search](seo.md) | the plan is data, posts go out in order, and a dated review checks your measure |
| 11 | [Code refactor](code-refactor.md), optional | a round the owner started: every package is merged, or closed with its reason |

**The order in practice** differs from the numbers. The idea and spec come first. Then the wireframes (7), before the stack (3). The design
(2) follows when a small version works. Repo and checks (4) start with the first commit. Deploy and backup (5 and 6) are both done before the
app goes live. Maintenance (9) starts that day.

## Pages for Every Stage

- [The life of an app](app-development-guideline.md): the whole way from idea to retirement, and who does what
- [Planning on GitHub](planning.md): milestones, issues, labels
- [GitHub](github.md): pull requests, decisions, design reviews
- [Test standard](test-standard.md): which tests, and when they run
- [Who writes and reviews code](coding-delegation.md)
- [Documentation](app-docs-standard.md), for [developers](app-docs-developer.md) and [users](app-docs-user.md), with
  [screenshots](app-docs-screenshots.md)
- [Deviations](deviations.md): how an app differs, on purpose

## What Is Checked by Itself

`python3 scripts/repo-status.py` looks at every repo with `kind = "app"` in `scripts/repo-registry.toml`. It blocks the end of a session when
`scripts/check.sh` is not the repo's check, when `CHANGELOG.md` is missing, or when a placeholder of the template is left over.

Four gaps are the most common in apps that started without a standard: no single check, versions that are not pinned, a restore nobody has
tried, and a design that cannot be built again from the repo. Look for these first.
