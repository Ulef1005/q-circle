---
title: "Deviations"
type: standard
---

# Deviations

## Summary

An app may differ from the standard. Then it says so, with the reason and the owner's yes. A deviation that is written down is a
decision; one that is not is a gap. Each app's deviations are on its app page. This page says how to write them.

## Where and How

In `wiki/apps/<app>-app.md`, under `## Deviations`:

| # | What differs from the standard | Why | Approved |
|---|---|---|---|
| R1 | Stage 6: no backup of the test data | It is made new from a script in a minute | "fine, skip it", 2030-01-15 |
| R2 | Stage 4: no check for accessibility yet | The tool does not run on our stack. Issue 12 | "until the release", 2030-01-20 |

- **The number** starts with a letter for the app and is never used twice.
- **What differs** names the stage or the page of the standard.
- **Approved** quotes the owner's words, with the date. Without them it is a gap, not a deviation.
- **A limit in time** belongs into the row: a date, a milestone or an issue that ends it.

## Rules

- **Fix or accept.** For every difference, say which one you recommend and why. The owner decides. A fix is an issue in the app's repo.
- **Sessions read them at the start.** A deviation changes the rules for this app, and only for this app.
- **When one ends,** remove the row and move its text to the app page's history page.
- **When several apps have the same one,** the standard may be wrong. Tell the wiki-agent. It proposes the change, the owner decides.
- **An app that is brought into the loop** gets its list first: go through the stages, note each difference, and let the owner decide
  row by row. Mark it as `kind = "app"` in `scripts/repo-registry.toml` when nothing on the list would block it.
