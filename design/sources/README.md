# Design sources

Generators for q-circle's design review rounds. Rounds are rebuilt from here, never from a copied script.

- `stations.json`: the 20 stations, zones and roles, taken from the App Idea Lifecycle page.
- `directions.py <out>`: writes the step 3 direction frames (A, B, C × line, station, gaps × 390, 1280) and prints the contrast table.
- `shoot.py <dir> [chromium]`: shoots every frame with Playwright's Chromium at its `frame-size`, scale 2, light, all font faces loaded.
- `review.py <dir>`: writes the round's review page.
- `screens.py <out> <design>`: the step 6 screens 01-09 (`screens_review.py <dir>` writes their round page).
- `home.py <out> <design>`: the homepage (frame 10 and the live `site/index.html`); `walk.py <out> <design>`: the loop, follow one issue (frame 11 and `site/loop.html`). With `<out>` = `design/screens` they write the committed layout; anything else is a scratch round with `live-*.htm` pages beside the still frames. `iconset.py <out> <design>`: the icon set (with `<out>` = `design/icons`, the SVGs and the preview frames `icons-<theme>[-1280].html`). `walk_review.py <dir>` writes the latest website round page (`home_review.py` the homepage rounds).
- `basics.py <out> <design>`: the Basics page (frame 12 and `site/basics.html`).
- `start.py <out> <design>`: the Get started page (frame 13 and `site/start.html`).
- `story.py <out> <design>`: How it came about (frame 14 and `site/story.html`).
- `video.py`: the story as a silent video, `site/story.mp4`; run by hand, needs Playwright and ffmpeg.
- `compare.py <out> <design>`: q-circle and superpowers (frame 15 and `site/compare.html`).
- `ships.py <out> <design>`: What ships, and the Uses row of each station (frame 16 and `site/ships.html`).
- `labels.py <out> <design>`: Labels, a subpage of What ships (frame 17 and `site/labels.html`).
- `textpage.py`: the shared builder of the text pages below (hero, numbered steps, sections); each page module gives its name, frame and content.
- `research.py <out> <design>`: Research and personas, a subpage of the loop (frame 18 and `site/research.html`).
- `design.py <out> <design>`: How design works, a subpage of the loop (frame 19 and `site/design.html`).
- `testing.py <out> <design>`: Testing (frame 20 and `site/testing.html`); `run.py <out> <design>`: Run your app (frame 21 and `site/run.html`).
- `standard.py <out> <design>`: The q-circle standard, the stages and the parts no other page covers (frame 22 and `site/standard.html`).
- `session.py`, `rolespage.py`, `landing.py <out> <design>`: A session, start to stop, Roles, How code lands (frames 23 to 25 and `site/session.html`, `roles.html`, `landing.html`); `notfound.py`: the 404 page (frame 26 and `site/404.html`).
- `logo.py files <design>`: the mark's SVG files; `icons.py` draws the app icons from the same shapes.
- `diagrams.py`: the SVG diagrams the homepage, the loop, Basics and Labels embed (no own output).
- `live_shots.py <dir> [chromium]`: shots of the running pages (lanes after 0, 4, 9 s; the loop at stations 1, 8, 9, 19 in light and 10 in dark), failing on any page error.
- Python 3.8 or later; Playwright for the shots, Pillow for the homepage crops in live_shots.py (skipped with a note when missing).

Fonts are self-hosted in `design/fonts/`.
- `guide.py`: `site/agent-guide.md`, the agent coach anybody can point their agent at, with a copy in `plugin/`; written by `home.py`, stations from `stations.json`.
- `social.py <design> [--png]`: the repo's social preview, `social/preview.html` and the picture `social/preview.png`.
- `frames_check.py [repo]`: rebuilds every frame, icon, component preview and site page in a temporary copy and compares them byte for byte with the committed files; CI runs it on every PR. A difference means: rebuild, or take the change to a review round.
