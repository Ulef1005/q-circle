---
title: "Test Standard"
type: standard
---

# Test Standard

## Summary

How code is tested in every repo of the loop: apps, services and tooling. Every repo has one gate in three tiers, and a change lands only when the gate is green. Tests never touch live systems. [Repo and Checks](repo-checks.md) adds the app-specific test rules.

## No Live Data or Real Config

A test never touches the live host, the network, secrets or real config. Paths, endpoints and config files come from arguments, environment or a fixture, and fixtures use temporary directories. A test that needs data gets a small invented fixture checked in beside it, never a snapshot of a live database. A test that reads a real config file fails as soon as the config changes.

## Rules

- **Python:** pytest. Tests sit beside the code as `test_<module>.py`, or in the unit's existing `tests/` folder.
- **JavaScript:** the built-in `node --test` runner, no extra framework. Tests are `<module>.test.mjs` beside the code.
- **Shell:** shellcheck at severity `warning`.
- **Static HTML pages:** logic worth testing moves into a `.js` module with a test. Markup alone is not tested.
- **Content hashes of a database:** a hash helper that hashes the SQL text as well as the rows needs byte-identical queries on both sides of a before and after comparison (a migration rehearsal, a restore check).
- **A test that edits `sys.modules` restores it** (`monkeypatch.delitem` or a fixture that restores the dict). Otherwise a later import creates second copies of classes and an unrelated test fails depending on order.
- **A queue of writes is tested with a scripted fetch** that succeeds, fails with 500, goes offline and is refused, not only one that always throws.
- **A bug fix comes with a regression test seen failing.** The test was first seen failing on the unfixed code, and the commit or pull request says so. The fix does not weaken or rewrite that test; if the test was wrong, say why. A bug that cannot be tested says so, with the reason.
- **A test for new behaviour is seen failing without it.** Run it against the code before the change, or with the change taken back, and see it fail. A test that passes either way is repaired or removed before review.
- **"Seen failing" is checked by a script.** `scripts/red-check.py` runs the Python tests a change adds or edits against the base commit: old code, new tests. It fails when one of them passes or is skipped there; one that cannot import the new code counts as failing. It runs only when the change touches more than tests and prose. A test that cannot fail on the base carries `# red-exempt: <reason>`. A commit line `Red-check: skip <reason>` skips the whole check and is printed.
- **A lowered bar is declared.** `scripts/bar-check.py` fails when a change leaves fewer tests or assertions in the test files it touches, adds a skip or a suppression (`noqa`, `type: ignore`, `eslint-disable` and the like), or changes a number on a threshold line, unless a commit says `Bar-lowered: <what>: <why>`. It counts; it does not see an assertion made weaker in place. That is the reviewer's part.
- **A rule that must hold for every input gets a property test:** parsers, export and import again, sync states, money, time and units. Python uses Hypothesis, JavaScript fast-check, both as development tools only. The test prints its seed when it fails, and the case it found stays as an ordinary test.
- **Reviewers read the tests first.** They report every assertion that was weakened, rewritten to match new output or deleted, and every new test that would pass with the code broken.
- **Virtualenvs:** each gate creates its venv from `requirements-dev.txt` on first run. A service with its own requirements keeps its own venv.
- **A check that cannot run fails.** Nothing is skipped silently, and tool versions are pinned.

## Gates

Every repo has one gate, kept in the gate table at the top of its `scripts/check.sh`. Each row names what a check catches, the files that trigger it and the tier it runs in.

| Tier | Runs | Budget | Holds |
|---|---|---|---|
| commit | at `git commit`, on the staged files | 5 s | lint, commit-message checks |
| land | on your machine before landing, on the files changed against main | 30 s when no trigger path changed | only what CI cannot run, such as screenshot checks when a screen changed. A repo without CI runs everything here |
| ci | on GitHub, on a pull request and on every push to main | 10 min public, 4 min private | tests, builds, docs checks, one secret scan |

A draft pull request runs nothing.

**Starting gate by repo kind:**

| Repo | Default gate |
|---|---|
| no GitHub | commit: lint where there is one. land: tests of the changed units. A credential scan of staged files |
| GitHub, private | commit: the docs trailer. land: screens rendered locally, only when a screen path changed. ci: tests, validators, docs checks, the secret scan once. No local test run |
| GitHub, public | as private, plus the private-names check at every commit and before every merge (the patterns file never leaves your machine). CI may shard. `repo-status.py` warns when the gate lacks the private-names check or the workflow lacks the secret scan |

**Running it.** `scripts/check.sh` runs the checks of its tier whose trigger matches the changed paths: the staged files at commit, the files changed against `CHECK_BASE` before landing. Without `CHECK_BASE` it runs every check of the tier. It never stashes, resets or checks out files, so other sessions' edits in the same checkout stay as they are. Test and browser runs share a machine lock, one at a time, with four workers at most. The gate prints each check's time.

**Test groups** are pytest markers, split as a marker and its negation (`-m screen_gate`, `-m "not screen_gate"`), so every test is in exactly one group. A repo with three or more groups fails a test that has no group marker, by a collection check in `conftest.py`. An exclusion is a marker with a reason.

**Changing the gate needs the owner's yes.** The gate is five files: `scripts/check.sh` with its table, `scripts/pre-commit.sh`, `.github/workflows/check.yml`, and the two test-bar checkers `scripts/bar-check.py` and `scripts/red-check.py`. Any further file that decides what fails (a commit hook, a script) counts as gate too: list it under `gate_files` in `scripts/repo-registry.toml`, because `repo-status.py` watches only these five files and that list. A session proposes a change with what it catches, its trigger and its measured time. The commit carries `Gate-Approved: <date> <what was approved>`. A squash merge states the trailer in its own message, because `repo-status.py` reads main's first-parent history and does not see a trailer on the merged branch. `repo-status.py` blocks on a commit to a gate file without the trailer. Dependabot's bumps of action pins are exempt, and so is the repo's very first commit, which brings the gate.

**When the free CI minutes run out** (private repos): the switch to a local run is made by hand. `gh-bot.py`'s merge takes `--local`, after the session ran the ci tier locally, with four workers under the lock, and the merge message says so.

## What Blocks

- **A merge:** any failing CI check, a secret found, a check that was skipped, an app change with no docs change and no `Docs: none` note, a gate change without the owner's recorded yes. In a public repo also private names in a commit or pull request.
- **A release:** a fresh install from the release into an empty data folder, walked through the first-run steps. A step that needs a hand-made file or setting blocks it.

## Done When

- [ ] The repo has a gate table in `scripts/check.sh` and the three tiers
- [ ] No test reads live data, real config, the network or a secret
- [ ] Every bug fix has a regression test that was seen failing
- [ ] Every test for new behaviour was seen failing without it (`red-check.py`), and a lowered bar is declared (`bar-check.py`)
- [ ] Nothing is skipped silently and tool versions are pinned
- [ ] A gate change carries `Gate-Approved`
