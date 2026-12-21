# __APP_TITLE__ brand guide

<One paragraph, written when the owner picks a direction: its name, its principles and the owner's words.>

Every file named here is approved, with its line in [APPROVALS.md](APPROVALS.md). A section whose step is not approved yet reads
"Not yet approved". How to build with this guide is in the skill `.claude/skills/__APP_SLUG__-design/SKILL.md`.

## The seven rules in __APP_TITLE__

- **Say:** <how a screen states its one message>
- **Unify:** <what always looks the same and has the same name>
- **Condense:** <what fills the screen, how thin the frame around it is>
- **Check:** <contrast, scales, honest numbers>
- **Express:** <which control, list, table or chart for which job>
- **Simplify:** <what is never used>
- **Structure:** <the grid, and the order of the content>

## 1. Logo

The mark and its versions: on light, on dark, small (below 24 px), one colour. The wordmark. Clear space, smallest size, and what
not to do with it. Files: `logo/`.

## 2. App icon

Icons from 120 to 1024 px, splash screens in light and dark, the favicon. Files: `app-icon/`, made from `logo/` by a script.

## 3. Colour

Each role in light and dark, with the contrast of every text on its ground. Files: `tokens/__APP_SLUG__-tokens.css` and
`tokens/__APP_SLUG__-tokens.json`, on top of the base copy `tokens/tokens.css`.

## 4. Type

The fonts with their licences, the scale, the smallest size, how numbers line up. Files: `fonts/`.

## 5. Layout

The grid, the gutters, the spacing, the safe areas, 44 px targets, the column on wide screens.

## 6. Components

Each component and when to use it. Files: `components/`.

## 7. Screens

Every function and state. Files: `screens/`, listed in `screens/manifest.json` with what is built.

## 8. Icons

Stroke, size, and where each icon is used.

## 9. Wording

The voice, the labels (sentence case), what empty states and errors say.

## 10. Data and charts

How actual, earlier, planned and expected values look in this app's colours. Leave this out if the app shows no numbers.
