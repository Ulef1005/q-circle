---
name: design-builder
description: "Build an app's design step by step: inspiration, black-and-white wireframes, design directions, logo, tokens and components, every screen, the brand guide and the app's own design skill. The owner approves each step in writing. Use on 'build the design for X', 'design app X', 'wireframes for X', 'mock-ups for X', 'redesign X', 'give X a logo', '/design-builder'. Not for a screen of an app that already has its own design skill: that skill builds it."
license: MIT
---

# Build an App's Design

At the end the app has a `design/` folder that the owner approved piece by piece, and a design skill of its own. From then on
that skill builds every screen, and this one is done.

Work in the app's repo, in a worktree of your own. You write design files, never app code. The files to start from are in
[templates/](templates/) and [base/](base/). q-circle's own `design/` folder was made this way, if you want to see one.

## The seven rules

They hold for everything you draw, not only for charts. They are Rolf Hichert's SUCCESS rules.

| Rule | On a screen | In a logo or component |
|---|---|---|
| **Say** | One message. The title says it, and there is one main action | One idea, one job |
| **Unify** | The same thing looks the same and has the same name everywhere | One version per meaning |
| **Condense** | The content fills the screen, not the frame around it | Nothing is lost at 16 px |
| **Check** | Nothing misleads: bars start at zero, text can be read | States can be told apart |
| **Express** | The right control, list, table or chart for the job | A switch for on and off, a choice for one of few |
| **Simplify** | Nothing that only decorates | No shadow, gradient or flourish without a job |
| **Structure** | The order of the task, on a grid | Parts in a fixed order |

Judge every item by all seven before the owner sees it. An item that breaks one goes up only with that named as an open
question. For charts, [base/charts.md](base/charts.md) adds the notation.

## Rules for every step

- **Only the owner's written words approve something.** "Change this" is not a yes. Each yes goes into `design/APPROVALS.md`
  with the words, the date and the version of the review page.
- **Only approved items are committed to `design/`.** The scripts that draw them live in `design/sources/` from the start, and
  are committed with the first yes. Drafts stay on the review page.
- **One review page,** as in [templates/review-page.md](templates/review-page.md). Every round is a new version, built again from
  `design/sources/`.
- **Open every picture yourself** before you hand it over.
- **Made-up content** in everything you commit, as long as the longest real content. Real private content goes on the review
  page only if the owner says so for this page, and never into the repo.
- **Readable for everyone:** contrast 4.5:1 for text (3:1 from 24 px) in light and dark, 44 px targets, a visible focus, sentence
  case.
- **Nothing runs off the screen** at 320 and 375 px, with the longest content.
- **Images** have a loading state and a failed state that keeps its place. Photos are never inverted in dark mode.
- **Function before pixel perfection.** When a change helps the user, make it and name it in the round. If that does not settle
  the question, ask the owner.
- **One browser for all pictures:** the Chromium of Playwright, at double resolution, with animations off and every font loaded
  before the shot.

## The steps

Every step that asks for a yes ends there. Do not start the next one without it.

### 1. Inspiration

Ask the owner what they like: screenshots, an app, a mood board, a few words. Anything will do, but never start without it.

Write it down in `design/inspiration/README.md` ([template](templates/inspiration-README.md)), with links only. It sets the mood,
not the rules. Where it clashes with the rules above, that is an open question in step 4.

### 2. Black-and-white wireframes

Draw every function and every state from the app's use cases: on [base/tokens.css](base/tokens.css) alone, black on white, system
font, no brand. Use real buttons of 44 px. Example content is in [brackets]. Labels and hints are written as they will be.

Add the list of every screen, and what works without a connection: what can be read, which changes wait, what the user sees.

**Yes:** the owner approves them as the app's UX concept. They go to `design/mockups/` ([template](templates/mockups-README.md)).

If the app already works, the owner chooses: draw its screens as they are, or skip this step. A skip is written down there with
the owner's words.

### 3. Stack and a working proof

Pause. The architect and the owner choose the stack, and the app session builds a small version that works. Go on when it runs.

### 4. Directions

Take two or three key screens of the working app. Draw them in three to five directions, each in light and dark, each with a
name and the idea behind it. At least two differ in layout. Other colours on the same layout are not another direction.

**Yes:** the owner picks one. Start `design/BRAND.md` ([template](templates/BRAND.md)) with it. Every section that is not
approved yet says so.

### 5. Logo and app icon

The mark, and how it looks on light, on dark, small and in one colour. The wordmark, the clear space, the smallest size. Then
the app icons, splash screens and favicon, made from the mark by a script and never by hand.

**Yes:** the owner approves the logo. Files: `design/logo/`, `design/app-icon/`.

If the app keeps a logo, do not redraw it. Check it on every ground the direction uses. For each version that is missing, make a
suggestion and ask.

### 6. Tokens, fonts and components

1. Copy [templates/tokens_base.py](templates/tokens_base.py) to the app's `scripts/`. Then copy the base in with it:
   `python3 scripts/tokens_base.py sync design <this skill's folder>/base/tokens.css`. Never edit the copy. The app's
   `scripts/check.sh` runs `python3 scripts/tokens_base.py check design`.
2. Write the app's own tokens into `design/tokens/<app>-tokens.css`: each colour role in light and dark, the fonts, the type
   scale, the radii. They may replace any token of the base. List each one in the round, with both values. The same tokens go
   into `design/tokens/<app>-tokens.json`, and a test keeps the two files the same.
3. Put the fonts into `design/fonts/` with their licences. Load none from another server.
4. Draw each component in every state, with one preview each: `design/components/` ([template](templates/components-README.md)).

**Yes:** the owner approves the tokens and components.

### 7. Every screen

Every function in every state: empty, loading, error, and when all is well. In light and dark, at 390 px, and wider where the
layout changes.

The owner sees two views of each screen: light at phone width, and light on a desktop. Once both are approved, the rest follows
from them without another question. What the two views leave open, you decide. Dark
and the other widths are committed with the approved views. In `design/APPROVALS.md`, name them as "derived from" the approved view.

If the function has shipped, compare every text and control of the app with your picture, in every state. List each difference
as its own question. Nothing that has shipped disappears without a yes.

**Yes:** the owner approves each screen. It goes to `design/screens/<NN>-<screen>/`, as HTML and as a picture: `light.html` and
`light.png` at phone width, `light-1440.html` and `light-1440.png` for a wider one, and the same with `dark`. The check needs an HTML file for every theme
and size in the manifest. Add it to `design/screens/manifest.json`
([template](templates/screens-manifest.json)) with `"built": false`.

### 8. The brand guide and the app's design skill

1. Finish `design/BRAND.md`. Write `design/DESIGN-CHECK.md` ([template](templates/DESIGN-CHECK.md)).
2. Write `.claude/skills/<app>-design/SKILL.md` in the app's repo ([template](templates/app-design-SKILL.md)). It points at
   `design/`, copies nothing, and lists no exceptions.
3. Set up the screenshot check below.
4. If the app had older design files, list each one that is not approved and what still uses it. Ask the owner before you
   delete any.

**Yes:** the owner approves the brand guide and the skill.

## The screenshot check

It compares the running app with its approved screens. The app session wires it in, from your brief.

1. Copy [templates/app_check.cjs](templates/app_check.cjs) and [templates/app_fixtures.cjs](templates/app_fixtures.cjs) to
   `design/sources/`. Fill in the `APP` block and the `STATES` table: how to bring the app into each state. Its header explains
   both ways to run it, with a test app or with made-up answers.
2. Run it from the app's `scripts/check.sh`. It draws the approved HTML in the same browser in the same run, and never compares
   with the stored picture. Another version of the browser draws text a little differently.
3. Up to 0.1 % of pixels may differ. Up to 2 % passes with one line in the pull request that says where. More fails, and so does
   an error on the page. A page that is up to 10 % longer or shorter passes with a note too: look at those yourself.
4. A screen gets `"built": true` when it passes. Only those can fail the check; `--all` shows the others.

It gets close to 0 % only when the app uses the same CSS and class names as the approved HTML. Generate the app's CSS from it.

If the app shows other words than the approved screen, that is not a pixel question. It goes into a review round.

## The report

After each step: the link to the review page and its version, what you ask the owner for, and what goes into `design/` after the
yes. Never call something approved without the owner's words.
