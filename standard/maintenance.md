---
title: "Maintenance"
type: standard
---

# Maintenance

## Summary

Stage 9 of the [q-circle standard](app-standard.md), from go-live onward. The running version is visible, every release is recorded, dependencies are tracked, the docs are checked against the code at each release, and the criteria for retiring the app are written before they are needed.

## Rules

- **One version, visible.** The app declares a semantic version, returns it from `/health` and shows it in the UI. Every deployed change raises it.
- **`CHANGELOG.md`** has one entry per version: what changed and what was not verified.
- **Release tracking.** The app and its key dependencies are tracked, so you notice new upstream releases. A dependency update re-runs `check.sh` before it is deployed.
- **A runtime minor bump waits for wheels.** Adopt a new minor version of Python or another runtime only when every compiled dependency ships builds for it. The image, CI's version and the venv move in one commit.
- **Client inventory before a breaking API version.** Before an API version drops or changes routes, search every repo and every deployed setting (env templates, compose files, service units, skills, bot configs) for the old base path. List each client on the work item with the change it needs.
- **Documentation at each release.** Re-read the README, state table and contracts against the code and fix stale statements in the same release. The user docs are included.
- **User docs.** `docs/` holds four sections: tutorials, how-to, concepts and reference (a stub index is fine). Each metric the app shows its users gets a plain-language concept page and a reference section (definition, formula, unit, what good looks like, code location), and the code computing it links that section. Each feature or metric heading carries `*Since x.y.z.*`, because the site is built from `main`. Each page has one of four types (five for developer docs), `audience` and `verified` front matter, and a plain prose style. The page checks and a prose linter are a gate in `check.sh` ([Repo and Checks](repo-checks.md)). A page not re-verified for three minor releases is on the stale report, and the release re-read sets `verified`. Layout and style: [App Docs Standard](app-docs-standard.md), [User Docs](app-docs-user.md) and [Developer Docs](app-docs-developer.md).
- **Scheduled jobs are protected from host maintenance.** The runbook lists the app's scheduled times. Updates and reboots of the server run outside them. A job missed anyway is rerun once the host is back, and the miss is recorded.
- **Drift controls.** The repo stays clean under `repo-status.py`, which the daily job and the session close enforce.
- **Two pages in the wiki:** the app page (`wiki/apps/<slug>-app.md`, the entry point, with the app's deviations, see [Deviations](deviations.md)) and the deployment page (`<app>-deployment`, the running instance). The registry names them in `page` and `deployment`.
- **Retirement criteria** on the app page, or on the project page until it exists: what would make the app unnecessary, and what happens to its data (export, archive, or delete with the owner's approval).

## Done When

- [ ] The version is in `/health` and in the UI
- [ ] `CHANGELOG.md` is kept
- [ ] Release tracking is set up
- [ ] The docs are re-read at each release
- [ ] The user docs are current and the docs site is built from `main`
- [ ] The app page and the deployment page exist and are named in the registry
- [ ] Retirement criteria are written
- [ ] A breaking API version has its client inventory on the work item
