---
name: __APP_SLUG__-design
description: "__APP_TITLE__'s design system. Use for any visual work on __APP_TITLE__: a new or changed screen, a component, a style, or a check of UI changes. Use on 'design a __APP_TITLE__ screen', 'change the __APP_TITLE__ UI', 'restyle __APP_TITLE__', 'check the __APP_TITLE__ design', '/__APP_SLUG__-design'."
license: MIT
---

# __APP_TITLE__ Design

Build every screen of __APP_TITLE__ from the approved files in `design/`, and from nothing else. This skill holds no copies: it says
where things are.

| What | Where |
|---|---|
| Brand guide | `design/BRAND.md` |
| What the owner approved | `design/APPROVALS.md` |
| Colours, type, spacing | `design/tokens/__APP_SLUG__-tokens.css`, on top of `design/tokens/tokens.css` |
| Logo and app icon | `design/logo/`, `design/app-icon/` |
| Fonts | `design/fonts/` |
| Components | `design/components/` |
| Screens, and which are built | `design/screens/`, `design/screens/manifest.json` |
| The check for a pull request | `design/DESIGN-CHECK.md` |
| The scripts that draw the screens | `design/sources/` |

## Rules

- **The seven rules come first:** say one message, unify, condense, check, express, simplify, structure. How __APP_TITLE__ meets each is in
  `design/BRAND.md`. Check every new or changed screen against all seven before the owner sees it.
- **Only what the owner approved in writing is in `design/`.** A new or changed screen goes through a review round. It moves in with
  the owner's words in `design/APPROVALS.md`.
- **The built app matches its screens.** The screenshot check in `scripts/check.sh` fails when it does not. A gap is an issue, never an
  exception written down here.
- **Function before pixel perfection.** A change that helps the user is fine. Name it in the next round.
- **Made-up content only** in every committed screen.

## __APP_TITLE__'s principles

<From the brand guide: the direction's principles. Link, do not copy.>
