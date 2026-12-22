<picture>
  <source media="(prefers-color-scheme: dark)" srcset="design/logo/mark-on-dark.svg">
  <img src="design/logo/mark-on-light.svg" alt="" width="72">
</picture>

# q-circle

**An agentic software factory built only from your coding agent's own tools.** Today that agent is Claude Code. Agents plan, build, review and ship your apps. You decide what gets built and what goes live.

**Website:** [ulef1005.github.io/q-circle](https://ulef1005.github.io/q-circle/) explains the whole way of working, page by page.

For example: you have a reading list app and want to rate the books.

1. You say it: "File an idea: rate a book out of five." It becomes an issue.
2. The product role writes down who needs it and what is out. **You say yes.**
3. The architect cuts it into slices, each with a check that says when it is done.
4. A session builds it. One model drafts, another reviews, the repo's check runs, and your bot merges.
5. You try it on test. **You say yes**, and the same version goes live.

## Start here

**Curious?** Point your agent at the coach. It takes you through the whole repo and the ideas behind it, and answers your questions:

> Read all of https://ulef1005.github.io/q-circle/agent-guide.md (the full text, not a summary) and be my guide to q-circle.

**In Claude Code**, one command installs the coach and the set-up. Then type `/q-circle:coach` or `/q-circle:setup`. It needs Claude Code 2.1.292 or later:

```bash
claude plugin install q-circle --marketplace Ulef1005/q-circle
```

**By hand**, one command copies q-circle into a private repo of your own:

```bash
gh repo create q-circle --private --template Ulef1005/q-circle --clone
```

Then follow [Get started](https://ulef1005.github.io/q-circle/start.html).

> **Status: version 0.5.** Tested on 2026-12-22 on one Mac, with new copies of the repo and the maintainer's GitHub account: an idea was planned and approved, the app was made from the template, and one issue was sliced, built, reviewed, merged by the bot and closed, with the result running on that Mac. Not tested, among other things: a brand-new computer, creating a new GitHub App, the design stage, a review by another model family in this run, and a release to a Linux server.

## What it is made of

Text files and Python scripts in a git repo. There is no server to run and no framework to install. Every part is something Claude Code already knows: a rules file, skills, subagents, hooks and sessions, with GitHub for the state of the work. [Why only native tools, and what the research says](https://ulef1005.github.io/q-circle/#native).

| Folder | Holds |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | The contract every session reads first: what each page is for, who decides, how a session starts and stops |
| [`wiki/`](wiki/index.md) | The wiki, ready to fill: ideas, projects, apps, handoffs, knowledge, and the empty shape of each page |
| [`roles/`](roles/) | Who owns what: wiki-agent, product, architect, marketing, design, app session |
| [`skills/`](skills/) | The steps that repeat: open a session, slice an issue, ask a role, start an app, build a design |
| [`scripts/`](scripts/) | The tools: the bot, the drafting and review chains, the guards and the checks |
| [`standard/`](standard/) | The rules an app follows from the idea to its retirement |
| [`template/`](template/) | The small working app that a new app starts from |
| [`plugin/`](plugin/) | The coach and the set-up as a Claude Code plugin |
| [`site/`](site/) | The website that explains all of it |

## The loop

1. **Discover:** who it is for, and what they use today.
2. **Define:** use cases become milestones and issues, without technical detail yet.
3. **Decide:** you pick which milestones exist and their order.
4. **Plan and slice:** each issue is checked against the code and cut into slices an agent can build.
5. **Build and land:** agents build. Every change is reviewed, checked and tested.
6. **Ship and learn:** test, then prod. Afterwards, check whether the change did its job.

The name comes from the quality circle: a small group that looks at its own work and makes it better.

## What you need

- A Claude subscription with Claude Code
- A GitHub account and a GitHub App of your own, which is the bot your sessions act as ([Get started](https://ulef1005.github.io/q-circle/start.html) shows how)
- git, gh, gitleaks and Python 3.11 or later (3.13 for an app from the template), on macOS or Linux (on Windows: WSL)

A second model provider is optional. Without one, no other model family can review Claude's code, so those reviews wait for you.

q-circle is built to be portable to other agents. The daily work runs on Claude Code. Codex was tried once, on 2026-12-22: it reads the contract ([AGENTS.md](AGENTS.md)) and the skills, and made an app from the template whose check passed. Claude Code's hooks and named sessions are missing there.

## Help and contributions

- **Ideas and bugs:** [open an issue](https://github.com/Ulef1005/q-circle/issues/new/choose). There is no promise of a date.
- **Pull requests:** fixes are welcome. For anything larger, open an issue first: [CONTRIBUTING.md](CONTRIBUTING.md).
- **Security:** report it privately: [SECURITY.md](SECURITY.md).

One person maintains this repo and merges. The rules, roles, skills and scripts are cleaned copies from a private repo where they are used every day. At each release its changes come here, and what you contribute is carried back, so the next release keeps it.

## Licence

- **Code** (`.claude/`, `scripts/`, `template/` and the website's code): [MIT](LICENSE).
- **Text** (`CLAUDE.md`, `wiki/`, `standard/`, `roles/`, the website's text and every README): [CC BY 4.0](LICENSE-docs). Reuse and adapt it, also commercially, if you credit "q-circle by Ulf Weihbold" and link back.
- **By others**, each with its own licence beside it: the fonts in [`design/fonts/`](design/fonts/) and in the template, Preact and htm in `template/web/vendor/`, the Vale styles in `template/.vale/styles/`. The [Code of Conduct](CODE_OF_CONDUCT.md) is the Contributor Covenant (CC BY-SA 4.0).

q-circle is an independent project and not affiliated with Anthropic or GitHub.
