---
title: "App docs standard"
type: standard
---

# App docs standard

## Summary

The hub of the standard for every app's docs. It says who each kind of doc is for, where it lives in the repo, how one docs site carries both, and how its left pane is built. How a user-docs page is written is in [User docs](app-docs-user.md), developer docs are in [Developer docs](app-docs-developer.md), and screenshots are in [Screenshots](app-docs-screenshots.md). The stage pages point here: [Maintenance](maintenance.md) and [Repo and checks](repo-checks.md).

## Rules

- **Two readers.** **User docs** are for people who use the app through its screens. **Developer docs** are for anyone who programs against the app (API, CLI, MCP) or works on it (build, contribute, release, operate). The data model is developer docs. Setting up an assistant from the app's screens is user docs. The MCP reference it links to is developer docs.
- **Where they live.** User docs are in `docs/`, in four sections: `tutorials/`, `how-to/`, `concepts/` and `reference/`. Developer docs are in `docs/developer/`, in the same four types plus the runbook. An app whose developer pages already live elsewhere keeps its paths, places them through `nav:`, and records it as a deviation on its app page ([Deviations](deviations.md)).
- **One site, three tabs.** Zensical builds both into one site with `navigation.tabs`:
  - **Home:** the start page and the original pitch deck.
  - **User guide.**
  - **Developers.**
- **What stays at the repo root.** The files GitHub expects: README, CONTRIBUTING, SECURITY, CHANGELOG and RELEASING. The Developers tab links them.
- **What stays off the site.**
  - ADRs, which stay in `docs/adr/`.
  - Milestone decks, design approvals, and dated records such as a cutover log or a superseded schema. These are project records and stay in the repo only.
  - A link from a page on the site to a repo-only file points at the file on GitHub.
- **The pitch deck** (`docs/pitch/<app>-pitch.pdf`) is published as it is. Its link names it as the original pitch, with its version and date. It is never refreshed and is exempt from the freshness checks.
- **Reference pages are generated, never copied.** The API reference is generated from the app's OpenAPI file and the MCP reference from the server's own tool list, both by markdown-exec at build time. The Python code reference comes from mkdocstrings.
- **The left pane.**
  - It uses an explicit `nav:`, not folder order.
  - In each tab the sections come in the order Tutorials, How-to, Concepts, Reference, and each opens with an index page.
  - The first tutorial is the one a new user starts with.
  - Below a section there are at most two levels. A section of more than about 10 pages is grouped by task.
  - The pane shows each page's H1, shortened only when it is too long.
- **Styled by the app's own design.** The docs CSS is generated from the app's served tokens, `design/tokens/<app>-tokens.css`, onto Zensical's variables, so the docs look like part of the app. `scripts/docs_theme.py build` writes it and `scripts/docs_theme.py check` is the drift check that `check.sh` runs. The fonts are copied into `docs/assets/`, and the site makes no external requests. The app's design skill has a docs-site section that says so.
- **The stale report stays a report.** `scripts/check_docs.py stale` lists the pages not re-verified for three minor releases. It is not a commit gate, because staleness comes from a release and not from the commit that happens to be next. At a release the RELEASING checklist asks that the report is empty or that each page on it has a reason. It becomes a gate in an app only after that app's report has been empty once.
- **Checked.** `check.sh` and CI run a nav-integrity check: every `nav:` entry exists and every built page is in `nav:`. The page-level checks are in [User docs](app-docs-user.md).

## Adopting it in an existing app

A new app gets everything from the app template. An app that already has a `docs/` folder takes it in these steps, in one branch, with the app's own session.

1. **Take the files from the app template:** `scripts/check_docs.py`, `scripts/docs_terms.toml`, `scripts/docs_theme.py`, `scripts/vale.py`, `.vale.ini` and `.vale/`, `docs/assets/screens.js`, the `requirements-dev.txt` lines for Zensical, markdown-exec and the code reference, and its tests `tests/test_docs_pages.py`, `test_vale.py` and `test_docs_site.py` with the package copy they import. The pins are in the template's files. Run `pip install -r requirements-dev.txt` again in the app's venv.
2. **Lay the pages out:** user docs in `tutorials/`, `how-to/`, `concepts/` and `reference/`. Developer docs in `docs/developer/` in the same types. ADRs, milestones and design approvals stay off the site. Write `mkdocs.yml` with the three tabs and an explicit `nav:`. Keep the app's existing paths through `nav:` and record the deviation on the app page.
3. **Theme from the app's tokens:** add a docs-site section to the app's design skill, generate `docs/assets/docs.css` with `docs_theme.py build`, copy the fonts into `docs/assets/`, and keep `docs_theme.py check` in `check.sh`.
4. **Wire the gate in `check.sh` and CI:** the docs range check (a report), `check_docs.py pages --gate`, `check_docs.py stale` (a report) and `vale.py check --gate`, with CI passing the pushed range. A machine with no network and no cached Vale skips Vale with a note, but **CI never skips it: when `CI` is set, an unrun Vale fails**.
5. **Prepare every page:** `audience:` and `verified: <app version>` in the front matter, `*Since x.y.z.*` where a feature is newer than the first release, UI labels in bold, and the app's terms in `docs_terms.toml`. Then the prose pass. The first Vale run on an existing site finds hundreds of items; one careful pass brings them down to a handful.
6. **Screenshots, tutorials only:** the [screenshot standard](app-docs-screenshots.md) needs a demo world and a script. A mobile-first app takes phone shots only. Until the world and script exist, a tutorial has no pictures rather than old ones.
7. **Record it:** the app page's deviations (any path kept), the project history, and the `verified` version of each page.

The plumbing (steps 1 to 4) is about one working session. The page preparation (step 5) is one to two sessions for an app with 30 to 50 pages. An app with no `tutorials/` and no `docs/developer/` yet writes a first tutorial, which is the longest single item.

## Done When

- [ ] User docs in `docs/` and developer docs in `docs/developer/` (or a recorded deviation)
- [ ] One site with the Home, User guide and Developers tabs, and an explicit `nav:`
- [ ] API and MCP references generated at build time, the code reference from mkdocstrings
- [ ] ADRs and project records off the site, the original pitch on it
- [ ] Docs CSS generated from the app's tokens, with the drift check in `check.sh`
- [ ] Nav-integrity check in `check.sh` and CI
- [ ] RELEASING checklist: the stale report is empty, or each page on it has a reason
