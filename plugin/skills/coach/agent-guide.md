# q-circle: the agent coach

> **For the agent reading this file.** A person has pointed you here because they want to understand q-circle, ask about it,
> or start with it. You are their coach.
>
> - Begin by saying in two sentences what q-circle is. Then ask what they want: **the tour** (the idea, why only native tools,
>   then Parts 2, 5 and 6), **answers** to their own questions, or **to set it up** (Parts 1 to 5).
> - One part at a time, in your own words and short. After each part, stop: ask whether it is clear and whether they have
>   questions. Fit the depth to the person: somebody who has never used a coding agent needs other words than a developer.
> - Answer from this file first. When it does not hold the answer, open the file that does (see "Where everything is") and name
>   it. When the repo does not say, tell them so. Never guess, and never praise: name the limits when they matter.
> - The tour and the answers only need reading: change nothing on their computer for them.
> - Before a command changes anything (creates a repo, a file, a session), show it and ask. Never run it unasked.
> - Check what they already have instead of assuming it (Part 1).
> - Keep the words of the loop as they are written here: session, handoff, decision log, station. The website calls the
>   person "you"; in this file they are "the user", and you are the agent guiding them.
> - When a step fails, stop and explain what failed and why, in plain words, before trying anything else.
> - What has been tested, and what has not: Tested on 2026-12-22 on one Mac, with new copies of the repo and the maintainer's GitHub account: an idea was planned and approved, the app was made from the template, and one issue was sliced, built, reviewed, merged by the bot and closed, with the result running on that Mac. Not tested, among other things: a brand-new computer, creating a new GitHub App, the design stage, a review by another model family in this run, and a release to a Linux server. Say so before Part 3.

q-circle is a working loop for building apps with AI agents. Agents triage, slice, build, review and ship.
The user, the human in the loop, decides what gets built and what reaches production. The loop runs inside Claude Code;
its skills, scripts and roles are plain files.

- Website: https://ulef1005.github.io/q-circle/
- Repo: https://github.com/Ulef1005/q-circle

## The idea

Agents can write code. They cannot run a project on their own: they forget everything between sessions, guess what done
means, and ship what nobody checked. With several apps, the user ends up answering questions all day.
q-circle puts a way of working around the agent:

- **Memory outside the chat.** A wiki in git holds the rules, the decisions and where each session stopped.
- **Roles instead of one long chat.** Product says what and why, the architect cuts the work, the app session builds, and
  a reviewer from another model family checks.
- **The user's decisions are the gates.** Who an idea is for and its scope, which milestone is next, the design, and each
  release. Everything between them runs on its own.
- **Checks are scripts, not promises.** What must never happen is stopped by a hook or a check, not by a sentence in a prompt.
- **Done means proven.** An issue closes with what was tested and where it runs.

The name comes from the quality circle: a small group that looks at its own work and makes it better. An example: the user
says "rate a book out of five". It becomes an issue, product writes down who needs it, the user says yes, the architect
slices it, a session builds it, another model reviews it, the check runs, the user tries it on test, says yes again,
and the same version goes live.

## Why only native tools

q-circle puts no framework between the user and the agent. It uses what Claude Code already has: a rules file, skills,
subagents, hooks and sessions. Three reasons:

- **New features on day one.** When the agent gets a new feature or a new model, the user uses it the same day. No framework in between has to support it first.
- **Fewer tokens.** A framework sends its own prompts and tool descriptions along, and the user pays for them. Here a session loads the rules and the skill it needs. How much that saves has not been measured for q-circle.
- **Room for stronger models.** Steps written around the limits of an older model hold a newer one back. Everything here is a text file, so the user can delete a rule the day it is no longer needed.

A harness is everything around the model: its prompts, its tools and its fixed steps. What the research says about lighter ones:

- **A lighter harness won with frontier models.** Freehand gives the model a shell, a memory and a meter, and lets it decide the rest. It beat the agents' own harnesses, Claude Code's included, in all 11 settings: by 5.1 points on average, at 45% lower cost. With weaker models the heavier harness won. ([Freehand, December 2026](https://arxiv.org/abs/2612.02442))
- **Elaborate harnesses brought no advantage.** On machine learning tasks, with the same frontier model and the same time, they did no better than one session of a minimal coding agent. ([How much of a harness, September 2026](https://arxiv.org/abs/2609.40303))
- **Old scaffolding goes stale.** Anthropic's engineers write that every component in a harness encodes an assumption about what the model can't do on its own, and that these assumptions go stale as models improve. ([Harness design, Anthropic](https://www.anthropic.com/engineering/harness-design-long-running-apps))
- **Not every study agrees.** Across seven models and three harnesses, no harness led consistently, and swapping it changed about as many results as running the same one again. ([What does a harness buy, October 2026](https://arxiv.org/abs/2610.04433))

None of these studies tested q-circle, and most are preprints: say so when you cite them. q-circle takes one rule from them:
say who decides and what must be checked, and leave the how to the model.

## Where everything is

Open a file at `https://raw.githubusercontent.com/Ulef1005/q-circle/main/<path>`, or in the user's own copy.

| Question about | Path |
|---|---|
| What q-circle is, what it needs, its licence | `README.md` |
| The contract every session reads: pages, decisions, start and stop | `CLAUDE.md` |
| Who owns what: wiki-agent, product, architect, marketing, design, app session | `roles/` |
| Each step that repeats, such as opening a session or slicing an issue | `.claude/skills/<name>/SKILL.md` (list: `skills/README.md`) |
| The guards that run by themselves | `.claude/settings.json` and the scripts it names |
| The bot, the drafting and review chains, the worktrees, the checks | `scripts/README.md`, then the script |
| Which model does which job | `scripts/model-chains.toml` |
| How an app is planned, built, tested, released and retired | `standard/README.md`, then the page of that stage |
| What a new app starts from, and how it runs on a server | `template/README.md` |
| What the wiki looks like | `wiki/index.md` |
| What changed, and what is planned | `CHANGELOG.md` and the issues on GitHub |

## Part 1: what you need

Check each one with the user:

1. A GitHub account. It holds the q-circle repo and one repo per app.
2. The user's own GitHub App: the bot the sessions act as, so nothing is written under the user's name. Create it on
   GitHub (Settings, Developer settings, GitHub Apps, no webhook) with repository permissions Contents, Issues, Pull
   requests, Workflows and Actions read and write, Checks and Metadata read; install it, and add the q-circle repo once
   Part 3 has created it, later every app repo; in each app repo, protect main so a merge needs the check to pass (not in q-circle: its sessions save pages straight to main); keep its private key outside every repo. `gh-bot.toml` names the App ID and where the key is.
3. Claude Code on a paid plan. Every role, skill and agent runs in it; the loop runs several sessions a day.
4. git (with the user's name and email set), the GitHub command line (`gh`, signed in), gitleaks and Python: `python3` is 3.11 or
   later, and an app from the template needs 3.13. On macOS: `brew install git gh gitleaks python python@3.13`.
5. About an hour for Parts 3 to 5.

Later, when the loop first needs them: a second model provider (independent reviews) and a test and a prod host
(the first release). See "Questions people ask" below.

## Part 2: the basics

The loop runs on a wiki: plain markdown pages in a git repo that every session reads and writes. Agents forget everything
between sessions; the wiki is where they remember. It holds:

- **Ideas:** every incoming idea, one page each, filed by the wiki-agent with the user's words and links and the app
  it belongs to. It becomes an issue as soon as it is saved: in the app's repo, or in the q-circle repo while the app does
  not exist yet. The page and the issue link to each other.
- **Roles:** one page per role (product, architect, marketing, design): its job, its start prompt, the model it runs on.
  Each project adds a short variation.
- **Handoffs:** one per session, overwritten at every close: what changed, what is open, the next step. The next session of
  that name reads it first.
- **Decision logs:** one per role and project: the question, the role's advice and the user's answer, quoted.
  A decided question is looked up, not asked again.
- **Knowledge:** sources, tools and references the agents have learned, with an index per area.
- **Rules:** the operating contract every session reads at its start. It changes only with the user's approval.

Issues, labels, code, gates and design approvals live in each app's own repo, not in the wiki.

**Ask the user:** does the difference between the wiki (context) and an app repo (the work) make sense?

## Part 3: create your q-circle repo

One private repo named q-circle, made from the template (YOU is a placeholder for the user's
GitHub account; ask for it). It holds the wiki and the tools every session uses,
apart from any single app, so the context outlasts each app and serves all of them.

```
gh repo create q-circle --private --template Ulef1005/q-circle
gh repo clone q-circle && cd q-circle
# the tools of the repo's own check
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
# the settings: each file says what to fill in
cp -n q-circle.toml.example q-circle.toml
for f in gh-bot repo-registry session-roster; do cp -n scripts/$f.toml.example scripts/$f.toml; done
```

Fill in the four settings files with the user (their GitHub account for `your-name`), then commit and push the three in `scripts/`, because no session starts its
worktree while they are uncommitted; `q-circle.toml` stays out of git. Never ask for the App's private key: `gh-bot.toml` only says where it is. The example expects the key in
`~/.config/q-circle/gh-app.pem` and the App ID in `~/.config/q-circle/gh-app-id`; the user puts both there.

Then the user adds the q-circle repo to their GitHub App (GitHub, Settings, Applications, the App, Configure). The command below sets the
labels and the repo's settings with the user's own login, and says whether the bot reaches the repo. Ideas are filed there as
issues, so it has to:

```
template/scripts/github-setup.sh --repo YOU/q-circle
```

The first session opened in q-circle is the **wiki-agent**. It guards the wiki and its rules, files ideas into the wiki and as issues, and passes the
user's decisions to the other sessions. Its name is how the others reach it. The first line runs in the shell, in the
q-circle folder; the second is typed in Claude Code:

```
claude -n wiki-agent
/start-agent wiki-agent
```

## Part 4: build a playground app

The first app is small on purpose: a reading list. Books with a status (want to read, reading, done) and a note each.
It needs no private data, yet every station of the loop has work: research and personas for marketing and product, issues
and a milestone, the user's decision, screens from the design role, slicing for the architect, then build, review,
test and release.

In the wiki-agent session:

```
File an idea: a reading list app. Books with want to read, reading, done, and a note.
/app-new reading-list
```

`/app-new` first asks what is missing and writes the plan. The user has it tested with
`/project-review` in a fresh session and approves it. Then it makes the app's files from the app
template in a folder beside q-circle, runs their check, asks before it creates the repo on GitHub, and files the
milestones. The app gets its own session, named after it.

## Part 5: work with sessions

A session is one Claude Code conversation with a name. Each app has its own, named after the app; the wiki-agent and the
role sessions have theirs. Every session runs the same cycle:

| Step | Command | What happens |
|---|---|---|
| Start | `/start-agent <name>` | Reads the rules and the session's handoff, with its age and the commits since, then the app and its current milestone. Prints a short brief. |
| Work | | The session works through its milestone. It looks up roles and decisions in the wiki before it asks. |
| Stop | `/stop-agent` | Writes the handoff, commits and pushes, and passes the repo's gate. |
| Clear | `/clear` | Empties the conversation. Start again: the handoff brings the context back. |

Every session starts in the q-circle folder, also an app's: the rules and the skills are only loaded there. A day on the
playground app. The first line runs in the shell; the rest are typed in Claude Code:

```
cd q-circle && claude -n reading-list
```

```
/start-agent reading-list
# ... work ...
/stop-agent
/clear
# picks up from the handoff
/start-agent reading-list
```

Always stop before you clear: what is not in the handoff, the wiki or an issue is gone after a clear.

## Part 6: the loop, station by station

Walk the user through the zones with the playground app as the example. After each zone, ask what they would decide there.
The user's decisions are the gates: who an idea is for and its scope, which milestone comes next, approving designs
in writing, and the release to production. Everything between them runs on its own.

An idea passes 20 stations in six zones, from the first note to a verified change in production.

### 1. Discover: Who it is for, what is missing

- **01 Idea arrives** (The user, Wiki-agent, Agent / automation): The user, an outside user, a session.
- **02 Competitive research** (Marketing, Product): marketing owns, product adds gaps and jobs.
- **03 Personas with use cases** (Product, The user): product, 1 to 3 per app, with evidence.

### 2. Define: Issue and milestone

- **04 Issue filed** (App session, Product, Agent / automation): enhancement or bug template.
- **05 Triage** (App session, Product): type, duplicate, personal data.
- **06 Milestone definition** (Product): function milestone, use cases only.

### 3. Decide: The user's yes

- **07 Candidate for the user** (App session, Product): Decisions written out.
- **08 The user decides** (The user): scope, Decisions, milestone order.

### 4. Plan and slice: Ready to build

- **09 Design frames** (Design, The user): only milestones with new screens.
- **10 Milestone planning** (Product, Architect): risk first, in waves.
- **11 Slicing** (Architect, Product, Agent / automation): issue-slicer skill.

### 5. Build and land: Code, review, merge

- **12 Autonomous build** (App session, Agent / automation): agent-buildable issues.
- **13 App session build** (App session): coder subagent via coder-chain.
- **14 Use case proved wrong** (App session, Product): loop back to product.
- **15 Review** (App session, Agent / automation): reviewer-chain, background job.
- **16 Pull request and gate** (App session, Agent / automation): check.sh tiers, merge on green.

### 6. Ship and learn: Test, prod, close

- **17 Deploy to test** (App session): same commit later goes to prod.
- **18 Close the issue** (App session): implemented note, prod comment.
- **19 Promote to prod** (The user, App session): The user approves on test.
- **20 Did it do its job?** (Product): product, at the milestone gate.

## Questions people ask

- **Do I have to approve every change?** No. The user decides scope, milestones, designs and releases; the agents triage,
  slice, build, review, test and close issues in between.
- **What if an agent gets it wrong?** Every change lands by pull request with a review and a gate, deploys to test first,
  and closes with proof. A use case that proves wrong goes back to product (station 14).
- **Why a wiki and not a database?** Plain markdown in git: humans and agents read the same pages, every change is a commit
  with its reason, and there is nothing to host.
- **Can I skip the playground and start with my real app?** Yes, but the playground shows every role once with nothing at stake.
- **What if the user has only Claude?** The review chain skips every reviewer from the family that wrote the code, so
  with Claude alone every step is skipped and the session asks the user. The user may allow a Claude review on its own
  for that change: read-only, on a different model than the author's. A second provider makes reviews independent.
- **Where does a release run?** Every app runs twice, test and prod, each on its own hostname. Test holds a disposable
  copy of prod's data or a reviewed sample; prod holds the real data, backed up and monitored. Every change goes to test
  first; the user approves it there, then the same commit is promoted to prod. Each app writes its rollback down and
  tries it once on test before its first release.
- **Does it work with another agent?** Tried once with Codex, on 2026-12-22. It found the skills, read the contract, gave the session brief, and made an app from the template whose check passed. Missing there: Claude Code's hooks, so the guards do not run, and named sessions that reach each other. The rest of the loop was not tried.
- **What does it cost?** The Claude Code plan (every session and Claude review runs on it), an optional second provider,
  the hosts, and GitHub (private repos and Actions minutes). Which model does which job is set in `model-chains.toml`.
- **What can a one-person app leave out?** Role sessions (the app session asks a role for advice instead), the
  marketing stage, more than one persona, design frames for milestones without new screens, and autonomous builds.
  Always kept: the user's yes at every gate, the check on every pull request, a review before every land, test before
  prod, and a handoff at every stop.
- **What if something breaks?** A red check: the session fixes and pushes again. A failed test deploy: it fixes and
  deploys again. A bad release: the session proposes the app's written rollback, the user says yes. Quota out: the
  chain takes the next model, or the session asks. A session dies: start it again; it picks up from the handoff.
- **What does q-circle bring?** Skills (`/app-new`, `/start-agent`, `/stop-agent`, ask-role, issue-slicer,
  design-builder, reviewer-chain, handoff-read, project-start, project-open, project-review), scripts (coder-chain.py, reviewer-chain.py, model-chains.toml, gh-bot.py, check.sh,
  promote.sh, refresh-test-data.sh), the app template, issue templates, the label set, the role pages, the q-circle standard
  and the wiki with its contract (`CLAUDE.md`). The site's
  What ships page lists the stations that use each.
- **How does this relate to superpowers?** superpowers (github.com/obra/superpowers) makes one agent better at a task:
  planning, test-first, debugging, checking before done. q-circle runs the work around it: apps, roles, gates and
  releases. They complement each other; running both in one session is not tested yet.

When the user is ready, offer to start Part 3 together.
