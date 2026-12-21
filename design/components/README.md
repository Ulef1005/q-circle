# Components

Previews of the approved components, built on the token files only by `../sources/components.py` (`python3 sources/components.py components .` from `design/`). Light and dark at 1280 and 390; `components.css` is the components' CSS. Rules: [../BRAND.md](../BRAND.md) § 6. Approval: [../APPROVALS.md](../APPROVALS.md).

| Id | Component | States |
| --- | --- | --- |
| CO01 | Top bar | default |
| CO02 | Tab | default, hover, focus, active |
| CO03 | Button | default, hover, focus, primary |
| CO04 | Link | default, focus |
| CO05 | Tag | in use, new, gap, closed, the maintainer |
| CO06 | Zone bar | default |
| CO07 | Station row | default, hover, selected, focus |
| CO08 | Figure tile | default, gap |
| CO09 | Detail list | default |
| CO10 | Gap card | default |
| CO11 | Role swatch | six roles |
| CO12 | Segmented control | default, hover, selected (in `../screens/screens.css`) |
| CO13 | Menu button | closed ("Menu"), open ("Close"), hover; 390 only (in `../screens/screens.css`) |
| CO14 | Build lanes | one row per issue across the six zones: done (success green), agent at work (accent), waiting for you (role colour); animated one step a second, still with reduced motion; stacked below 820 px of lane width (in `../screens/home.css`) |
| CO15 | Issue card | the example issue, its status (at work or waiting for you), the station boxes (20) grouped by zone, done in success green (links, hover outline), the station and the labels it sets; sticky while the loop page scrolls (in `../screens/walk.css`) |
| CO18 | Toolkit | the story's pieces: a sticky list at 1280, a bar of cells at 390; added pieces filled, the current one field blue (in `../screens/story.css`) |
| CO16 | Command block | what to type: ink ground, monospace, one command per line, comments muted, wraps on narrow screens (in `../screens/start.css`) |
