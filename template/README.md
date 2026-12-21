# __APP_TITLE__

What __APP_TITLE__ does and who it is for, in two sentences. (Write this before the first commit.)

Right now it is a small web app you can install on a phone: one page, one health endpoint, one SQLite database. It runs on your own
server. It was made from q-circle's app template; the file `TEMPLATE` names the version.

## Set it up

You need Python 3.13 and [gitleaks](https://github.com/gitleaks/gitleaks#installing). In this folder, which has to be a Git repo
(`git init -b main`):

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
git config core.hooksPath .githooks
scripts/check.sh
```

Every clone needs the `git config` line once. It switches on the docs check: a commit that changes the app also changes a page in
`docs/`, or ends with the line `Docs: none, <reason>`.

## Run it

```bash
APP_TOKEN_ME=choose-a-token APP_DB=./dev.db .venv/bin/python run.py
```

Open `http://127.0.0.1:9100` and enter the token.

| Setting | What it is | Without it |
|---|---|---|
| `APP_TOKEN_<CALLER>` | one token for each person or program that calls the app | nobody gets in |
| `APP_DB` | the database file | `~/.local/share/__APP_SLUG__/__APP_SLUG__.db` |
| `APP_HOST`, `APP_PORT` | where it listens | `127.0.0.1`, `9100` |

## Test and prod

The app runs twice on your server. A commit goes to test first, and to prod only after the owner's yes to exactly that commit.
[The runbook](docs/runbook.md) has every step, from the first deployment to the way back.

| | Prod | Test |
|---|---|---|
| Port | `__APP_PORT__` | `__APP_TEST_PORT__` |
| Folder on the server | `~/__APP_SLUG__` | `~/__APP_SLUG__-test` |
| Service | `__APP_SLUG__.service` | `__APP_SLUG__-test.service` |
| Settings, without secrets | `deploy/__APP_SLUG__.env.tpl` | `deploy/__APP_SLUG__-test.env.tpl` |

## Where the data is

| Where | What | Who writes it | Backup |
|---|---|---|---|
| `~/.local/share/__APP_SLUG__/__APP_SLUG__.db` on the server | everything the app knows | the app | yes: a copy made by `deploy/dump_db.py` |
| `~/.local/share/__APP_SLUG__/approvals.log` on the server | which commits the owner approved for prod | the session that records the yes | yes |
| the browser: `__APP_SLUG__-token`, `__APP_SLUG__-theme` | the token and light or dark | the web page | no: enter them again |

## The checks

`scripts/check.sh` is the one check. GitHub runs it on every pull request. The table at its top lists each step and what it catches.

- **Tests** use made-up data and cannot reach the network.
- **Docs:** `scripts/check_docs.py` checks every page, and [Vale](https://vale.sh) checks the prose. `scripts/vale.py` downloads one
  fixed version of it. Names the app no longer uses go into `scripts/docs_terms.toml`, its own words into
  `.vale/styles/config/vocabularies/App/accept.txt`.
- **Design:** `design/tokens/tokens.css` is a copy and is never edited. The app's own colours and fonts are in
  `design/tokens/__APP_SLUG__-tokens.css`. After a change there, run `.venv/bin/python scripts/docs_theme.py build`.

## Version

`__APP_PKG__/__init__.py` holds it. `/health` and the start page show it. A release also changes `CHANGELOG.md`, `docs/contract.md` and
the cache version in `web/sw.js`.

## Still to decide

- What the app is for, what it will not do (in `CONTRIBUTING.md`), and its data model
- The design: the icons and the start picture are missing ([design/app-icon](design/app-icon/README.md))
- Who can reach test and prod, and how prod is backed up and watched

More: [data model](docs/data-model.md), [API contract](docs/contract.md), [UX concept](docs/ux-concept/concept.md),
[contributing](CONTRIBUTING.md).
