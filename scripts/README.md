# scripts/

The tooling the skills and sessions call. MIT. Python 3.11 or newer, standard library only; the tests need pytest
(`pip install -r requirements-dev.txt`). Every script prints its usage with `--help` or in its first lines.

## Set up

1. Copy `q-circle.toml.example` (repo root) to `q-circle.toml` and fill in your GitHub account, your folders and how keys are read. `python3 scripts/loopconfig.py` prints the settings in effect.
2. Copy `gh-bot.toml.example`, `repo-registry.toml.example` and `session-roster.toml.example` to the same names without `.example`: the bot, the list of your repos, and the sessions with the files each may change. `session-worktree.py` needs the second, `clearance.py` the second and third. Commit the copies in your own private repo; they hold references, never a key.
   `check.sh` can also search for your own list of private names. That list is for a repo you publish: if you have one, leave the names in these files (your GitHub account, your apps) out of it, or give this repo a list of its own in `Q_CIRCLE_PRIVATE_PATTERN`.
3. The guards are switched on in `.claude/settings.json`. Claude Code asks once whether you trust the folder; they run after that.

4. The repo's own check needs pytest and [gitleaks](https://github.com/gitleaks/gitleaks#installing): `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt` in the repo's folder. `session-worktree.py consolidate` uses that `.venv`. For a change that touches only pages in `wiki/` and `roles/` the check skips the tests and the design steps.

## What is here

| Group | Files |
|---|---|
| Settings and keys | `loopconfig.py` (reads `q-circle.toml`), `secret.py` (a key from an environment variable, a file or your password manager) |
| GitHub | `gh-bot.py` (runs `gh` as your GitHub App; merges only on a green check, unless you pass `--local`) |
| Issues | `file-subissues.py` (one sub-issue per slice of a sliced issue) |
| Models | `model-chains.toml` (which models, in which order), `coder-chain.py` (drafts code as a diff), `reviewer-chain.py` (read-only review), `claude-review.py`, `opencode-review.py` (needs the profile in `opencode-reviewer.md.example`), `model_chain.py`, `review_common.py` |
| Sessions | `session-worktree.py` (one worktree and branch per session), `handoff.py`, `project-brief.py`, `relations.py`, `clearance.py` (checks before a test deploy or a merge into main), `gcommit.py` (commits only the named paths) |
| Guards | `commit-guard.py` (path-limited commits, no push that deletes a branch, GitHub writes through the bot), `session-start-guard.py` (read the rules first; keep the state over a compaction), `image-reread-guard.py` and `git-output-hint.py` (save context); all four are switched on in `.claude/settings.json`. `pre-commit.sh` (for a repo whose `check.sh` has a commit tier; this repo's has none) |
| Tests | `red-check.py` (a new test fails without the change), `bar-check.py` (a lowered test bar is declared). Both take `--base <commit>`; call them from your own gate |
| Repos and apps | `repo-status.py` (what is unfinished in every repo), `repolib.py`, `app-new.py` (renders the app template) |
| Marketing | `marketing-tables.py` (plan tables), `deck-pdf.py` (a slide deck as PDF) |
| This repo's gate | `check.sh`: required files, private details, the scripts' tests, design tokens, frames, secret scan. Run it before a pull request; CI runs it on every pull request marked ready and every push to main. |
