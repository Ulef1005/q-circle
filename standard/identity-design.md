---
title: "Identity and Design"
type: standard
---

# Identity and Design

## Summary

Stage 2 of the [q-circle standard](app-standard.md). It starts after a working proof of concept. Every app gets its own design
system and its own design skill from the `design-builder` skill: a name, a logo, icons, Home Screen assets, tokens,
components and one screen per function, in light and dark. The owner approves each piece in writing. No app has a parent
design. The app owns its identity assets. The skill holds the procedure; this page holds the rules the stage must meet.

## Rules

- **Follow the design-builder steps:** inspiration, black-and-white wireframes (see [UX concept](ux-concept.md)), a proof,
  directions, logo and app icon, tokens, fonts and components, every screen, then the brand guide and the app's design
  skill. Every step is reviewed on one private review page. Only what the owner approves in writing moves into `design/`,
  with its line in `design/APPROVALS.md`. "Change this" is not an approval.
- **One word list per app.** `design/BRAND.md` § Words lists each term the user sees, what it means and the words never used for
  it, so one state does not get two names. A test fails when page text uses a ruled-out word. A new term enters the list with the
  approval of the screen that brings it.
- **Identity assets live in the app repo** under `design/`: `BRAND.md`, `APPROVALS.md`, `DESIGN-CHECK.md`, `logo/`,
  `app-icon/`, `tokens/`, `fonts/`, `components/`, `screens/` with its `manifest.json`, `sources/`, `mockups/` and
  `inspiration/` (links only).
- **The base tokens are copied with provenance.** `design/tokens/tokens.css` is a copy of the neutral base that the skill
  ships. A header names the source, and the file carries a SHA-256. `scripts/check.sh` runs `python3 scripts/tokens_base.py
  check design` and stays green while the copy is unchanged. Never edit the copy. Switching the base is its own step, with a
  comparison of the screens. The app's own tokens are `design/tokens/<app>-tokens.css` and `<app>-tokens.json`, and a test
  keeps the two the same.
- **A brand override follows the token cascade.** If the app overrides a base token (such as a danger, warning or success
  colour), the override is repeated in every selector the base redefines it in: the dark `@media` block, `.tw-light` and
  `.tw-dark`. A test counts them.
- **The brand package is served at `/brand/` with absolute paths.** The Home Screen status bar style is `default`, because
  `black-translucent` puts a white clock on a light theme. A brief that hands CSS to the app asks for CSS tested in the
  app's own cascade (light, dark and both forced themes), because brand packages that were not tested needed several wiring
  fixes.
- **A screen's sample numbers are checked by arithmetic before it is built.** Totals, line counts and gaps are summed under
  the app's own order. A screen that cannot add up goes back to design before the build starts.
- **A screen's status labels are checked against the statuses the app ships.** Every status, state or badge text on a screen
  is compared with the app's real statuses and with the build notes. A label that does not exist goes back to design before
  the build starts.
- **The app's design skill lives in its repo** at `.claude/skills/<app>-design`, beside `design/`. It ships with an
  open-source release, and every session working in the repo loads it. It is the only design authority for the app. It
  builds on the neutral base, points at `design/`, copies nothing and lists no exceptions.
- **Fonts are self-hosted** with their licences beside them, and the SHA-256 of each font file is listed beside its licence.
  No font is loaded from another server.
- **Marketing stands in for design.** While no design session runs for the app, the marketing session takes design's
  decisions and files, within design's write scope. Approvals stay the owner's, in writing.
- **Regeneration is self-contained.** A script that produces design assets reads only from the repo, never an absolute path
  into another checkout, so it runs from a fresh clone.
- **Screenshot checks compare the app with the approved screens.** The check draws the approved HTML in the same browser in
  the same run, and never compares with a stored picture. Up to 0.1 % of pixels may differ. Up to 2 % passes with a note in
  the pull request. More fails. A screen is checked only once it is marked `"built": true`.
- **Environment pixel differences are not design changes.** A difference between a render and an approved baseline that comes
  from the environment (the renderer build, fonts, sub-pixel rounding) is recorded in the design's `BUILD-NOTES`, and the
  baseline stays approved. The renderer is pinned to one build, and an unchanged image is restored from git after a rebuild.
  A baseline becomes approved again only on the owner's word.

## Done When

- [ ] Name, logo, app icon, Home Screen assets, tokens, components and one screen per function are approved in writing and in
      `design/`, each with an `APPROVALS.md` line
- [ ] `design/tokens/tokens.css` has its provenance header, `check.sh` checks it for drift, and each approved screen has a
      screenshot test
- [ ] Token overrides are repeated per theme selector and tested, and brand assets are served at `/brand/`
- [ ] `BRAND.md` has its Words section, and a test looks for the words it rules out
- [ ] The design skill `.claude/skills/<app>-design` is in the app repo
- [ ] Fonts and third-party assets are vendored with their licences
- [ ] The design scripts run from a fresh clone
