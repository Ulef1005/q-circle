---
title: "App docs: user docs"
type: standard
---

# App docs: user docs

## Summary

How a page of an app's user docs is built and written. It names the four page types with a template each, the tone and voice (Microsoft Writing Style Guide), the tie-break list against Google's guide, one name per thing, `Since` labels, length, what a change must update and how Vale checks the mechanical parts. Where the docs live and how the site is laid out is in the hub, [App docs standard](app-docs-standard.md). Screenshots are in [Screenshots](app-docs-screenshots.md) and developer docs in [Developer docs](app-docs-developer.md).

## Page types

Each page is exactly one type, in its own folder under `docs/`. A page that needs two types is two pages.

| Type | Folder | Reader's question | Shape |
|---|---|---|---|
| Tutorial | `tutorials/` | "Teach me, from nothing, with a result." | One path, start to finish, on an invented collection. Every step works as written; no choices. |
| How-to | `how-to/` | "How do I do X?" | One task for someone who knows the app. Steps, then what changed. |
| Concept | `concepts/` | "What is this and why does it work this way?" | Plain-language explanation. No steps. |
| Reference | `reference/` | "What exactly does X do?" | Complete, dry, in a fixed order. Generated where a source exists. |

**Templates.** Headings come in this order. A heading with nothing to say is left out, never filled.

- **Tutorial:** H1 (the result, for example "Your first book, start to finish") → a one-paragraph intro (what you do, how long it takes, that the pictures show a demo world) → `## Before you start` → numbered sections, one per stage, each a numbered list → `## What next` (links to how-tos and concepts).
- **How-to:** H1 (a verb phrase, for example "Check a book's details") → `*Since x.y.z.*` → one sentence on when to do it and what must be true first → `## <the task>` with numbered steps → one section per variant → `## What the task changes` when it writes data → `## What next`.
- **Concept:** H1 (a noun phrase) → what it is in two sentences → how to read it → what changes it → links to the how-tos that use it. A number the app calculates and shows gets a concept page. Its exact formula is on the reference page.
- **Reference:** H1 → one sentence on what it covers → the fixed layout for its kind (a setting: name, values, default, effect; a screen: areas, controls; a metric: definition, formula, unit, what good looks like). Generated pages are not edited by hand.

## Tone and voice

The guide is the [Microsoft Writing Style Guide](https://learn.microsoft.com/en-us/style-guide/welcome/). This page records only what the app's docs add or decide.

- Speak to the reader as **you**, in the present tense and the active voice. Steps are imperatives.
- One idea per sentence, short. The Vale check flags a sentence of more than 30 words.
- Contractions are allowed where they read naturally. No *please*, no *e.g.* or *i.e.*, and no *we*, except "we recommend" where the alternative is awkward.
- Headings are in sentence case. A heading is a task or a thing, never a question.
- UI labels are written exactly as the UI shows them, in **bold**, without "button" or "checkbox" unless that adds clarity. A menu path is **Library → Book details**, with spaces around the arrow.
- Words typed by the reader are in bold. Placeholders are in italics. Code, commands, file names and values are in code font.
- A step names where before what: "In **Shelf**, select **New book**."
- A procedure of several steps is a numbered list. A procedure of one step is a bullet. Optional steps start with "Optional:".
- Notes and warnings use four admonitions: Note, Caution, Warning, Success. Use them sparingly, and never put a required step inside one.
- Spell out the numbers zero to nine and use numerals from 10. Dates in prose are spelled out. A numeric date is `YYYY-MM-DD`, unless the app's own date display is quoted.
- The serial comma is used. Link text says where the link goes, never "click here".
- Alt text describes what the picture shows for this step, ends with a full stop and never starts with "Image of".

## Tie-break list

Where the Microsoft guide and [Google's developer documentation style guide](https://developers.google.com/style/) differ, **user docs follow Microsoft, developer docs follow Google, and the app's own terms win over both.** The points where they differ:

| Point | Microsoft (user docs) | Google (developer docs) |
|---|---|---|
| UI action verb | **select** for everything, including keys; *choose* for a preference; never *click* | **click**, **tap** on a sure touch device, **press** for keys; *select* for options |
| Keys | **bold** names, no spaces around `+`, verb *select*; shortcuts only when they are the likely way | `<kbd>`, modifiers spelled out, `MODIFIER+KEY`, verb *press* |
| Naming the element type | leave out "button" and "checkbox" unless clearer | name it: "the **Label** checkbox" |
| Text the user types | **bold** | code font |
| Placeholders | *italic* | `UPPER_SNAKE_CASE`, explained on first use ("Replace the following:") |
| Numeric date | spelled out in prose; slashes only where the UI formats them | words; if numeric, `YYYY-MM-DD` only |
| Ranges | "to" in prose, en dash in listings | hyphen, no spaces, never an en dash |
| *vs.* | *vs.* in headings | write *versus* |
| *etc.* | acceptable where space is short | avoid |
| Allow and block lists | *allow list*, *block list* (two words) | *allowlist*; *blocklist* or *denylist* |
| List end punctuation | period only for full sentences; none for UI labels or items of up to three words | period by default; none for a single word, code or link text |

Microsoft's guide has no rule for **notes and warnings** or for **optional steps**, so Google's forms apply in both: four admonition types, and "Optional:" at the start of the step. Neither guide has a rule for `Since` labels, so the rule below applies. Where the two agree (sentence-case headings, you and active voice, serial comma, descriptive links, numerals from 10, inclusive language, no *e.g.*), nothing is decided here.

## One name per thing

Each app keeps a terms list in `docs/reference/`: the name of every screen, setting, object and metric as the UI shows it. A page uses a term exactly as listed. A renamed term is renamed in every page in the same change. The first line of a page may say "X (was Y)" for one release. The retired name goes into the Vale substitution rules so it cannot return. The app's terms win over both style guides.

## `Since` labels, length, freshness

- A page, or a section of it, that describes a feature added after the app's first public release starts with `*Since x.y.z.*` on its own line. The number is the release that shipped the feature. GitHub holds the release list, so a page names no other version and no release date.
- Length: a tutorial up to about 1,500 words, a how-to up to about 800, a concept up to about 800. Past that the page is split by task, not trimmed. A reference page has no limit.
- Freshness comes from the change, not the calendar: a page carries no "last reviewed" date. A change a user can see lands with its docs change in the same commit, or the commit says `Docs: none, <reason>` (the commit-time check, [Repo and checks](repo-checks.md)). Screens in a page are regenerated by the screenshot script, never edited by hand.

## What a change must update

| Change | The docs change in the same commit |
|---|---|
| A screen or flow changes | The tutorials and how-tos that walk it; their screenshots, regenerated; the screen's reference page; a concept page if the idea changed |
| A setting is added, renamed or removed | The settings reference (name, values, default, effect); the how-tos that mention it |
| A term is renamed | The terms list, every page that uses it, the Vale substitution rule |
| A calculated number or metric changes | Its reference section (formula) and its concept page |
| The API changes | The OpenAPI file; the reference is generated from it. A breaking change also needs the CHANGELOG entry and the upgrade page |
| The CLI changes | The CLI reference and the how-tos using the command |
| An MCP tool changes | Nothing by hand: the reference is generated from the server's tool list. A how-to that names the tool is updated |
| A migration or upgrade step is added | The upgrade or migrate how-to and the CHANGELOG |
| Nothing a user can see changes | The commit says `Docs: none, <reason>` |

## Vale

[Vale](https://vale.sh/) checks what is mechanical: the Microsoft style's rules that apply to the docs, the 30-word sentence limit, *please*, *e.g.*, *click*, spelling against the app's terms, and the retired-name substitutions.

- **Install.** The app template ships `.vale.ini` and the rule styles. `scripts/vale.py` downloads one pinned Vale release (exact version, checksum) into a cache. `check.sh` and the `check` workflow both call it, so local and CI agree.
- **Owner.** Moving the pin is a deliberate change to the template and to each app that took it.
- **Not Vale's job:** the types, the templates, the tie-break choices and the quality of the wording. A person reviews those.

## Done When

- [ ] Every page is one of the four types, in its folder, built from its template
- [ ] Second person, present tense, active voice, steps as imperatives; no *please*, *e.g.*, *we*
- [ ] UI labels in bold, exactly as the UI shows them; menu paths with an arrow
- [ ] The tie-break list is followed: user docs in Microsoft's forms, the app's terms over both
- [ ] The terms list is current; no retired name appears
- [ ] `*Since x.y.z.*` where a feature is newer than the first release; no other version or date
- [ ] Length within the page type's limit
- [ ] Alt text on every picture; screenshots from the script
- [ ] The change that touched a screen, setting, term, metric, API, CLI or migration carries its docs (or `Docs: none, <reason>`)
- [ ] Vale passes
