# Contributing to __APP_TITLE__

Thank you for helping. __APP_TITLE__ is maintained by one person in spare time, so this page says what helps most and what to expect.

## Report a bug or suggest a feature

- **Bugs:** open an issue with the **Bug** template. Say what happened, what you expected, the steps, and where (version, install method, device and browser).
- **Features:** open an issue with the **Enhancement** template and describe the job, not only the feature: *"When ___, I want to ___, so I can ___."* Say how you do it today.
- **Half an idea:** the **Idea** template. One sentence is enough.
- **Security problems:** do not open an issue; see [SECURITY.md](SECURITY.md).

Never put personal data in an issue: no real records, addresses, host names or keys. Use sample data in screenshots.

New issues get the `needs-triage` label. The maintainer triages them, fills the design outline below the divider, and marks them `approved` once scope and decisions are settled. The open milestones show the order.

## Contributions that are welcome

- Bug fixes with a test that fails before the fix.
- Anything larger, or anything that changes a screen: open or comment on an issue first, so the design can be agreed before you write code. Screens follow the design reference in `design/`.

Out of scope: fill in what this app will not do.

## Set up and run the checks

You need Python 3.13.

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
APP_VENV=.venv bash scripts/check.sh
```

`scripts/check.sh` is the gate. On GitHub it runs the test suite, the precache check, the check of the base tokens, the design gate, the docs site and docs checks, and the workflow runs one gitleaks scan. On your machine it runs the same checks and a gitleaks scan (the gate fails without [gitleaks](https://github.com/gitleaks/gitleaks#installing)), but leaves the test suite to the pull request's check when the repository's origin is GitHub (`APP_LOCAL_TESTS=1` runs it locally anyway). Tests use synthetic data only and block network access; never add a fixture taken from real data.

## Pull requests

- One concern per pull request: one feature, or one batch of related fixes (same issue, review round or area) with a commit per fix. Unrelated changes go in separate pull requests. With tests, `scripts/check.sh` green before the push, and the `check` run green on the latest commit before the merge.
- A draft pull request runs no check; marking it ready starts the one run.
- Schema changes go in a new forward migration, never in an edit of an old one.
- Keep `docs/contract.md` in step with any API change.
- Write commit messages that say what changed and why.
- **A squash merge keeps the trailers in its own message.** GitHub builds the squash commit from the pull request title and body, and the checks read that commit on `main`. Put every trailer the pull request's commits carry (`Docs: none, <reason>`, and an app's own trailers such as `Rendered: passed`) at the end of the squash message body when you merge, by hand if need be.

## Licence of contributions

__APP_TITLE__ is MIT-licensed. By submitting a contribution you agree that it is licensed under the same [MIT licence](LICENSE) as the project (inbound = outbound). No sign-off or CLA is required.

## Conduct

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
