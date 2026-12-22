# Changelog

## Unreleased

- A question template and a pull request template, and CONTRIBUTING says what happens with a first pull request.
- A social preview for the repo.
- The homepage calls q-circle a way of working, no longer a framework.
- The test standard names all five gate files.

## 0.5.0 (2026-12-22)

The first release.

- The agent coach: point your agent at `agent-guide.md` and it explains q-circle, shows where everything is and answers questions. It stands at the top of the homepage, and in your own copy it is the `coach` skill.
- A Claude Code plugin with the coach and the set-up: `claude plugin install q-circle --marketplace Ulef1005/q-circle`.
- Why only native tools, with what the research says for and against it, on the homepage.
- `AGENTS.md` and `.agents/skills`, so Codex finds the rules and the skills. The site says what worked there and what is missing.
- The story as a silent video of 90 seconds.
- Get started was followed step by step with a new copy. The instructions that were wrong or missing on the way are corrected. The status line says what was tested and what was not.
- `RELEASING.md`: how a release is made.
- The contract and the skills agree on how work reaches main in this repo and in an app's repo.
- The project is called q-circle, after the quality circle. New logo: a ring with an X in it, one stroke of it a pencil that makes the Q.
- The website explains the whole way of working: new pages on a session from start to stop, the roles and how code lands, one example on the homepage, and a reading order. `scripts/build-site.py` builds it for a web host, and a workflow publishes it to GitHub Pages once the repo is public.
- README, contribution guide, security policy, code of conduct, issue forms for bugs, enhancements and ideas, and Dependabot.
- The scripts, hooks, skills and roles are up to date with the private repo they come from.
- The site matches the files: What ships opens each file, and Get started shows the commands as they are.
- An idea becomes an issue as soon as it is saved. The planning page, the roles and the site say how.
- The app template in `template/`: a small working app with its check, its docs, its issue forms and labels, and the files that run it on your server as test and prod.
- The q-circle standard: 24 pages in `standard/`, from the idea to the retirement of an app.
- The skills that build an app: `app-new`, `issue-slicer`, `design-builder` with its templates, and `reviewer-chain`, and the `coder` agent.
- The session and project skills: `start-agent`, `stop-agent`, `handoff-read`, `project-start`, `project-open` and `project-review`. `.claude/settings.json` switches the two guards on.
- The repo check reports nothing blocking in a new repo: its very first commit needs no `Gate-Approved` line, and the scripts' own folders are no strays.
- The roles: wiki-agent, product, architect, marketing, design and the app session, with the `ask-role` skill and its read-only advisor.
- The wiki contract (`CLAUDE.md`) and the wiki, ready to fill, with the empty shape of every page.
- The scripts: settings in `q-circle.toml`, keys from an environment variable, a file or a password manager, the GitHub App wrapper, the coder and reviewer chains (Claude, and OpenCode with OpenRouter), session worktrees, handoffs, the two guards and the repo check, with their tests.
- The gate runs the scripts' tests and reads your own list of private names from outside the repo.
- The repo's gate: `scripts/check.sh` runs the required files, the private-detail search, the design tokens, the frame check and a secret scan; the check workflow runs it on every pull request marked ready and every push to main.
- The website: homepage with the build board, Basics, The loop (follow one issue), Get started, How it came about, What ships and Labels, q-circle and superpowers, Research and personas, How design works, The q-circle standard, Testing and Run your app.
- The design system: tokens, components, icons, the approved frames and the q-circle-design skill.
