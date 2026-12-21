---
title: "App docs: developer docs"
type: standard
---

# App docs: developer docs

## Summary

How a page of an app's developer docs is built and written. Developer docs are for anyone who programs against the app (API, CLI, MCP) or works on it (build, contribute, release, operate). They follow the [Google developer documentation style guide](https://developers.google.com/style/) and have five page types with a template each. Everything else is shared with the user docs: the layout and navigation in [App docs standard](app-docs-standard.md), and the tie-break list, one-name-per-thing rule, `Since` labels and change mapping in [User docs](app-docs-user.md). This page records only what differs.

## Page types

The four types of the user docs, plus the runbook. All live in `docs/developer/`, one type per page.

| Type | Reader's question | Shape |
|---|---|---|
| Tutorial | "Teach me to build something with it." | One working path with code the reader runs; every command and output shown. |
| How-to | "How do I do X against the app?" | One task, for someone who knows the interface; steps, then the expected result. |
| Concept | "How is it built, and why?" | The architecture, the data model or a design decision in prose; no steps. |
| Reference | "What exactly does X accept and return?" | Complete and dry; **generated** wherever a source exists. |
| Runbook | "How do I operate it?" (deploy, back up, restore, upgrade, roll back) | Numbered steps, each with its check; a rollback. |

**Templates.** A heading with nothing to say is left out.

- **Tutorial:** H1 (the result) → intro (what is built, the version it works with, how long) → `## Before you start` (accounts, tools, a token, with how to get each) → numbered sections, each ending in what the reader should now see → `## What next`.
- **How-to:** H1 (a verb phrase) → `*Since x.y.z.*` → one sentence on when → `## Before you start` if anything is needed → numbered steps → `## Result` (the expected output) → `## Troubleshooting` for the failures the task has → `## What next`.
- **Concept:** H1 (a noun phrase) → what it is in two sentences → how it fits with its neighbours (a diagram when the structure is not obvious) → the decisions behind it, linking the ADR in the repo → links to the references.
- **Reference:** H1 → one sentence on what it covers → the fixed layout for its kind (an endpoint: method and path, parameters, request, response, errors; a CLI command: synopsis, options, exit codes, examples; a tool: name, input, output) → examples. Generated pages are never edited by hand.
- **Runbook:** H1 → `## When to use this` → `## Before you start` (access, a backup taken, the version) → numbered steps, **each with a check** ("The service shows `active`") → `## Roll back` → `## If it fails`.

## What is generated, what is written

- **API reference:** generated from the OpenAPI file by markdown-exec. The contract is the file, so a change to it is the change.
- **MCP reference:** generated from the server's own tool and resource list.
- **Code reference:** rendered by mkdocstrings from the docstrings. A public function without a docstring fails the page, so the docstring is the doc and follows the same style rules.
- **CLI reference:** one page per command group, written to the reference template. Its option tables are checked against the command's `--help` output by a test where the app has one.
- **Data model:** a concept page (the model in prose and a diagram) and a reference page (tables and columns) from the schema. A dated schema record stays off the site.
- **Not developer docs:** ADRs and project records stay in `docs/adr/` and the repo. A link from a page points at GitHub.

## Tone and voice

The Google guide governs. The points where it differs from the Microsoft guide are in the [tie-break list](app-docs-user.md#tie-break-list), in its Google column. In short:

- **click**, **tap** and **press** by device and key; *select* for options; keys in `<kbd>` with spelled-out modifiers.
- Text the reader types, commands, flags, file names, class and function names, values and error messages are in `code font`. Placeholders are `UPPER_SNAKE_CASE`, explained on first use with "Replace the following:", and never prefixed *MY_* or *YOUR_*.
- Address the reader as **you**. Use the present tense, the active voice and the imperative for steps.
- **Code samples** are complete enough to run, tested, and show the output. A long sample is a file linked from the page, not pasted. A command is in its own block with the language named. A secret is never real, and a sample token is obviously fake. A sample states the app version it was run against.
- Numbered steps say where, then what, then the expected result. Each step is one action.
- Warnings, cautions and notes follow the user-docs rule: four admonitions, used sparingly, no required step inside one.
- *Versions:* say *later*, not *newer* or *higher*. Avoid *new*, *now* and *currently* unless tied to a version.

## What a change must update

The user-docs mapping applies to the screens, settings, terms and metrics that a developer page also mentions. In addition:

| Change | The docs change in the same commit |
|---|---|
| An API endpoint, field or error changes | The OpenAPI file (the reference regenerates). A breaking change also the CHANGELOG, the upgrade page and the versioning concept page |
| An MCP tool or resource changes | The tool's description in the server (the reference regenerates); the how-to that uses it |
| A CLI command or option changes | The CLI reference and every how-to or tutorial that runs it; its `--help` text |
| The data model or a migration changes | The data-model concept and reference pages; the migration's note in the upgrade page; an ADR for a decision |
| A public function or class changes | Its docstring (the code reference regenerates) |
| A configuration key or environment variable is added | The configuration reference (name, type, default, effect) and `.env.sample` |
| Build, test or release steps change | The development how-to and `RELEASING.md` |
| Deployment, backup or restore changes | The runbook, and its checks |
| Nothing a reader can see changes | `Docs: none, <reason>` in the commit message |

A commit that changes app source carries a change under `docs/` or this trailer. **A CHANGELOG entry is not a docs change and does not satisfy it.**

## Checks

- **Vale packs per folder:** `docs/developer/` is checked against the Google style pack, every other folder against the Microsoft pack, both with the app's terms and substitutions. Install and pin are in [User docs](app-docs-user.md#vale).
- **Front matter:** `audience: developer` and `verified: <app version>` on every developer page. A page not re-verified for three minor releases is on the stale report. A generated page is exempt from `verified`.
- **Samples:** a code block marked as runnable is run by a test where the app can. An output block is compared against the real output.
- **Links and nav:** the nav-integrity check of the hub applies. The external link check is a report.

## Done When

- [ ] Every page is in `docs/developer/`, one of the five types, built from its template
- [ ] References are generated from the OpenAPI file, the MCP server, the docstrings or the schema; none is a hand copy
- [ ] Google's forms: *click*, *tap*, *press*; typed text and commands in code font; placeholders in `UPPER_SNAKE_CASE`
- [ ] Samples are complete, tested, show their output and name the version they ran against; no real secret
- [ ] A runbook step has its check and the page has a rollback
- [ ] The app's terms are used; no retired name
- [ ] `audience: developer` and `verified:` in front matter
- [ ] The change carries its docs (or `Docs: none, <reason>`)
- [ ] Vale passes with the Google pack for this folder
