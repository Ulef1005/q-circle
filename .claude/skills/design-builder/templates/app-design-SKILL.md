---
name: <app>-design
description: "<App>'s design system. Use for any visual work on <App>: a new or changed screen, a component, a style, or a check of UI changes. Use on 'design a <App> screen', 'change the <App> UI', 'restyle <App>', 'check the <App> design', '/<app>-design'."
license: MIT
---

# <App> Design

Build every screen of <App> from the approved files in `design/`, and from nothing else. This skill holds no copies: it says
where things are.

| What | Where |
|---|---|
| Brand guide | `design/BRAND.md` |
| What the owner approved | `design/APPROVALS.md` |
| Colours, type, spacing | `design/tokens/<app>-tokens.css`, on top of `design/tokens/tokens.css` |
| Logo and app icon | `design/logo/`, `design/app-icon/` |
| Fonts | `design/fonts/` |
| Components | `design/components/` |
| Screens, and which are built | `design/screens/`, `design/screens/manifest.json` |
| The check for a pull request | `design/DESIGN-CHECK.md` |
| The scripts that draw the screens | `design/sources/` |

## Rules

- **The seven rules come first:** say one message, unify, condense, check, express, simplify, structure. How <App> meets each is in
  `design/BRAND.md`. Check every new or changed screen against all seven before the owner sees it.
- **Only what the owner approved in writing is in `design/`.** A new or changed screen goes through a review round. It moves in with
  the owner's words in `design/APPROVALS.md`.
- **The built app matches its screens.** The screenshot check in `scripts/check.sh` fails when it does not. A gap is an issue, never an
  exception written down here.
- **Function before pixel perfection.** A change that helps the user is fine. Name it in the next round.
- **Made-up content only** in every committed screen.

## <App>'s principles

<From the brand guide: the direction's principles. Link, do not copy.>
