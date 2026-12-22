# Contributing to q-circle

Contributions are welcome, from a one-word fix to a step that did not work for you. One person maintains q-circle in spare time, so an answer can take a few days. This page says what helps most and what to expect.

## Ideas, bugs and questions

Open an [issue](https://github.com/Ulef1005/q-circle/issues/new/choose):

- **Question:** anything that is unclear. If it is unclear to you, the page needs a better sentence.
- **Idea:** one sentence is enough.
- **Bug:** what happened, what you expected, the steps, and your system.
- **Enhancement:** describe the job, not only the feature: *"When ___, I want to ___, so I can ___."*

The most useful report of all: you followed [Get started](https://ulef1005.github.io/q-circle/start.html), and a step did not work.

Never put personal data, keys or host names in an issue. Security problems go through [SECURITY.md](SECURITY.md).

A new issue gets the label `needs-triage`. It is `approved` once its scope is settled.

## Pull requests

- **Welcome:** fixes with a test that fails without them, clearer wording, a step that was missing.
- **Ask first:** anything larger, a new skill, role or script, and anything that changes how a page of the site looks.
- **Out of scope:** support for one company's internal tools, and a command-line program or package that has to be installed. q-circle stays files and scripts.
- One concern per pull request. Say what changed and why.
- Code written with an agent is fine. Say so, read it yourself first, and say how it was reviewed.

Most files here are cleaned copies of files the maintainer uses every day. A merged change is carried back there, so the next release keeps it.

## Set up and run the checks

You need Python 3.11 or later and [gitleaks](https://github.com/gitleaks/gitleaks#installing).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
PYTHON=.venv/bin/python bash scripts/check.sh
```

`scripts/check.sh` is the gate, the same on your computer and on GitHub. It takes a few minutes. On a first pull request, the maintainer starts the check on GitHub by hand. Work in a clone, not in the q-circle repo you use for your own apps.

**The website** is generated. Change the source in `design/sources/`, never a file in `site/`. Then run that page's generator, for example `python3 design/sources/session.py design/screens design`. The gate compares every page with its source.

**Changes to the gate** (`scripts/check.sh` and the check workflow) need the maintainer's yes in the commit message.

## Licence of contributions

By sending a contribution you agree that it is licensed like the files it changes: code under the [MIT License](LICENSE), text under [CC BY 4.0](LICENSE-docs). No sign-off or CLA is needed.

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
