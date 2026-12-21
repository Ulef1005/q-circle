---
title: "Repo and Checks"
type: standard
---

# Repo and Checks

## Summary

Stage 4 of the [q-circle standard](app-standard.md). An app repo has one layout and one check entry point, `scripts/check.sh`. It is the repo's registered check: every landing runs it. On GitHub the same gate runs in an Action, so a pull request cannot merge on a red check. The tiers and the gate rules are in the [Test Standard](test-standard.md). Start this stage with the first commit.

## Layout

```
README.md          purpose, spec link, where the data is, set-up
CHANGELOG.md
LICENSE            and CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md
.github/           ISSUE_TEMPLATE/, workflows/ (check), dependabot.yml
scripts/check.sh   the one check entry point
.githooks/         commit-msg, post-commit (the docs check)
design/            identity and design system (stage 2)
deploy/            server files: services, settings without secrets, proxy entry, promote, test data
docs/              data model, contracts, UX concept, runbook, adr/, user and developer docs
tests/
```

The test-deploy script (stage 5) and the app's design skill live in the repo too. The app template brings this layout.

## Rules

### The gate

- **`scripts/check.sh` runs the checks of its tier.** The gate table at the top of the file lists each check, what triggers it and its tier ([Test Standard](test-standard.md)). It exits non-zero on failure and works from a fresh clone after the documented set-up.
- **It runs every check and lists the failed ones at the end,** so a failing test cannot hide a later check. It covers every tracked file and every untracked file that is not ignored, so a new file is checked before its first commit.
- **Register it.** The app's entry in `scripts/repo-registry.toml` sets `checks = "scripts/check.sh"`. Then `repo-status.py` gates the session close on it, and a session runs it before it brings work to main.
- **It runs in any worktree.** `check.sh` picks `$APP_VENV`, then `./.venv`, then the main checkout's `.venv`, so a session worktree needs no environment of its own.
- **One secret scan, in CI.** On GitHub the scan is a gitleaks action, once per run. A later step sets `GATE_SECRET_SCAN=done` only when it passed, and `check.sh` fails on GitHub without it. The action scans the pull request's commits, so a finding fails its own pull request and blocks no other. Do not push a branch with a finding.
- **A check that is skipped or cannot run fails.** If a check finds nothing to check because its input is missing, it exits non-zero unless a named opt-out variable is set on purpose. A set-up script stops on a failed step. Tool versions in `check.sh` and its helpers are pinned.
- **Rendered tests never skip silently.** If the browser tool is missing, `check.sh` installs it into the app's documented cache folder. A rendered or screenshot test that still cannot run fails the gate, unless `<APP>_SKIP_RENDERED=1` is set (CI that cannot render sets it). The summary then names each skipped test.
- **Binary files are scanned as text.** Every tracked SQLite file is dumped as text (`sqlite3 <file> .dump`), and the dump goes through the repo's name check and the secret scan like any text file. SQLite is recognised by its file header, not its name. Another binary format gets the same treatment from a text extraction, or is listed in the gate with the reason it can hold no private data. File types the secret scanner skips (such as `.svg`) still go through the name check. A file the gate cannot read fails it.
- **A public app checks for private names** at every commit and before every merge: names of people, hosts and paths that must not reach public history. The patterns file stays on the owner's machine and never goes into CI. Test fixtures use invented names. When the file grows, run the new patterns over the whole tracked tree before the merge, and fix old text with invented names, never an exemption.
- **CI time.** A pull request check should finish in about 10 minutes. Run tests in parallel, give a docs-only change a fast path that skips the app tests, and measure the first check and record the number on the app page. If one runner is still too slow, run the check as N shards plus a final job named `check` that passes only when all shards pass. Anything that reads the check's status reads the job named `check`.

### Docs with the code

- **User docs change with the feature.** A commit that touches app source without a user-docs change carries the trailer `Docs: none, <reason>`. A user doc is any `docs/**/*.md` except `docs/adr/` and `docs/milestones/`. `.githooks/commit-msg` blocks the commit otherwise; the set-up enables it with `git config core.hooksPath .githooks`.
- **An amended commit is checked as a whole.** `commit-msg` sees only newly staged changes, so `.githooks/post-commit` re-checks the finished commit against its parent and warns. It cannot block, so fix the commit before landing.
- **A squash merge states the trailers in its own message.** `Docs: none` and `Rendered: passed` are read from the merge commit.
- **Page checks and a prose linter are a gate** when `docs/` changed: front matter (`audience`, `verified`), one H1, alt text, light and dark picture pairs, forbidden and retired terms. The stale-page report stays a report. See [Maintenance](maintenance.md) and [App Docs Standard](app-docs-standard.md).
- **The README is checked against reality** at each release ([Maintenance](maintenance.md)).

### Tests

- **Tests never touch production.** A fixture blocks the network and redirects every store to a temporary folder before collection, and fails loudly if it cannot. More in the [Test Standard](test-standard.md).
- **Key-shaped test values are made at run time** (`secrets.token_hex`), not written as literals, so the secret scan never sees one and needs no allow-list entry.
- **Tests against growing data compare with the source,** never a fixed count. A test that reads a content repo or a catalogue asserts what the source holds (every file imported, counts derived from the files), not a number frozen when the test was written.
- **Golden-output tests mask release strings.** A test that pins output hashes masks the app version and other release-specific strings, and checks that the masked hashes stay identical across versions. It pins every clock the compared code reads, module-level "today" helpers included, and is run once with the system date shifted by a few days to prove it. Volatile parts (cache-busting parameters, CSRF tokens, seeded ids) are normalised, so an intended change shows up as exactly the expected hashes. No test compares a fixed fixture date with the real clock.
- **A shared template change leaves other pages byte-identical.** A change to a base template or shared partial for one feature is written so that pages without the feature render exactly as before. The golden-output test proves it: only the feature's pages change.
- **A write command refuses the prod store unless told so.** Every command that writes the app's store refuses the prod path unless `--prod` is given. A rehearsal checks its store path before any write. An env template that sets a store path wins over a variable exported outside it.
- **The shipped install reaches a working first run.** Each setting a first-run step needs is set or generated by the install. Before a release, run a fresh install from the release artifact into an empty data folder and walk the first-run steps. A step that needs a hand-made file or setting blocks the release.
- **No endpoint takes a parameter that can name a file.** An alias for a moved file is a redirect or a whitelisted name, never a handler with a path-like argument. A test sends file parameters and expects only the redirect or a 404.
- **A performance change comes with proof:** an offline bench on a generated store of realistic size, and a test that hashes the outputs, made from the base code, so "no behaviour change" is checked byte for byte. Prove the test once by breaking it on purpose. A migration that changes stored data regenerates the reference hashes in the same pull request.
- **A test that reads data CI cannot see** counts only if the private data's own gate also runs it, against the pinned app commit.
- **Text written by a model is tested in four steps,** on pinned fixtures, so a failure names its step: the facts selected, numbers that match the source (a deterministic validator), a takeaway that follows from the facts, then tone and length. Keep the results per model and version.

### Screen gate

- **Session independence.** Run the screen gate as its own step after the parallel tests, in one browser session, unless captures are proven independent of the session. A capture script is independent only when it clears cache and storage per capture, waits for every font face to load, and forces a re-layout before the shot (a control laid out before its webfont arrives keeps the fallback metrics, one pixel off). A one-process and a four-process render must agree byte for byte on the platform that decides.
- **Lazy pictures.** The capture script waits for every `loading="lazy"` image of a state before the shot. The gate builds all thumbnails before any capture, or the first capture that shows a picture differs from every later one.
- **Whether a change replaces approved baselines** is read from the real check job's screen diff, never from a job that only renders unapproved states and copies the approved images through.
- **Under parallel load,** give the browser start 30 seconds, not 5, and give each site build its own cache folder.
- **Avoid stacked pull requests** ([GitHub](github.md)). If there is one, retarget it before the base merges. The base branch is deleted only afterwards, because deleting it closes the stacked pull request.

### Working in the repo

- **`.gitignore`** covers the virtualenv, databases with their WAL files, caches and `.env`.
- **A session builds in its own worktree,** never on a branch in the main checkout. After a merge the main checkout is fast-forwarded, because a stale one blocks the repo gate.
- **Commit-hook habits.** The hooks refuse staging and committing in one command, a bare commit without paths, and a heredoc next to a git call. Stage, show the index, commit with paths, and write long messages through a file.
- **One full gate at a time** per machine, as a background job. Check its log for the exit line and repeat the run if it was cut off. Do not restart a gate that the system stopped for memory without asking. Test and browser steps share a lock so that a second run waits, and local tests use four workers at most.
- **A squash-merged branch** looks "not pushed" in repo status. Remove merged worktrees and their branches in housekeeping instead of listing them as exceptions.
- **A GitHub-side merge ignores `merge=union`.** The attribute helps local merges only. When two open pull requests both add to the changelog, merge `main` into the second locally and push before it merges.

## Done When

- [ ] The layout above is in place
- [ ] `scripts/check.sh` passes from a fresh clone and is the registered check
- [ ] It runs every check of its tier, lists the failed ones and covers untracked files
- [ ] The test set-up blocks the network and production data
- [ ] `.gitignore` is complete
- [ ] A fresh install from the release reaches a working first run with no manual step
- [ ] `docs/` has its sections, and the `commit-msg` hook is enabled
- [ ] Page checks and the prose linter pass
