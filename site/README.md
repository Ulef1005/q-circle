# site/

The website: how to build apps with q-circle, page by page. Code MIT, text CC BY 4.0. The site never names a person: the human in the loop is "you".

Every page is generated from `design/sources/`; never edit an HTML file here by hand. Change the source, run it, and the gate compares the result byte for byte.

| Page | Tells | Source |
|---|---|---|
| `index.html`, `map.html` | The homepage and the site map | `home.py` |
| `basics.html` | What the wiki holds, and why agents need one | `basics.py` |
| `session.html` | A session, start to stop: what it reads, what guards it, what it leaves behind | `session.py` |
| `roles.html` | Who owns what, and what stays yours | `rolespage.py` |
| `loop.html` | One issue through all stations | `walk.py`, `stations.json` |
| `landing.html` | How code lands: drafting, review, the check, test and production | `landing.py` |
| `research.html`, `design.html` | Research and personas; how design works | `research.py`, `design.py` |
| `start.html` | Get started, step by step | `start.py` |
| `story.html` | How it came about | `story.py` |
| `story.mp4` | The story as a silent video | `video.py`, by hand |
| `ships.html`, `labels.html` | What ships; every label explained | `ships.py`, `labels.py` |
| `standard.html`, `testing.html`, `run.html` | The rules an app follows | `standard.py`, `testing.py`, `run.py` |
| `compare.html` | q-circle and superpowers | `compare.py` |
| `404.html` | Page not found | `notfound.py` |
| `agent-guide.md` | The agent coach: point your agent at it | `guide.py` |

**Publishing.** The pages open straight from a clone. `python3 scripts/build-site.py <folder>` builds the version for a web host, and `.github/workflows/pages.yml` publishes it to GitHub Pages once the repo is public.
