---
name: app-new
description: "Start a new app: first its pages and a plan in the wiki, then, after the owner has approved the plan, its repo from the app template, its labels, its first milestones and its own session. Also brings an app that already has a repo into the loop. Use on 'new app', 'build an app for X', 'turn this idea into an app', 'create the repo for X', 'bring my app X into the loop', '/app-new'. Not for a project without code of its own (project-start) or for a release."
license: MIT
---

# Start an App

Run this in the wiki-agent session. It may change the lists of repos and sessions, and an app session may not. In a fresh
session, start with `/start-agent wiki-agent`.

An app has its own name, its own data and its own users, even if that is one person. A script or a page is not an app.

There are two parts with the owner's yes between them: **the plan**, then **the repo**. If the plan is approved, go to Part 2.
If the app has a repo already, read "An app that exists" at the end first.

## Part 1: the plan

1. **Ask what is missing,** one question at a time, with your recommendation:
   - the name, and the short name for folders and the repo: lowercase letters, digits and hyphens, 2 to 30 characters
   - who it is for, and what they can do with it that they cannot do now
   - how you can tell that it worked
   - what is not part of it
   - whether it should be public one day
2. **Look for what exists.** The idea in `wiki/ideas/`, and an app or project in `wiki/index.md` that does the same.
3. **Write the pages,** from the empty shapes in `wiki/templates/`:
   - `wiki/projects/<app>.md`: the problem, the phases and the open questions, with `status: planned`
   - `wiki/apps/<app>-app.md`, with `status: planned`. Add a relation to the project page. If there was an idea, link it
   - `roles/product/<app>/product-<app>.md`: the goal, how it is measured, and the scope. Use the owner's words. What the owner
     has not decided reads "Not set yet"
4. **Add the app page and the project page to `wiki/index.md`,** in the same commit.
5. **Stop.** Tell the owner: "Run `/project-review <app>` in a fresh session, then approve the plan." Build nothing before that.

The phases are the app's own. A good first one is the smallest version that someone can use.

## Part 2: the repo

Only when the owner has approved the plan. Write the words and the date on the project's history page, and set both pages to
`active`.

1. **Is the name free?** No folder of that name next to q-circle, no entry in `scripts/repo-registry.toml`, no repo of that name
   on GitHub.
2. **Make the files** from the app template. The new folder belongs next to your q-circle folder. If you work in a worktree, give the
   full path:

   ```bash
   python3 scripts/app-new.py render --template template --dest <folder of q-circle>/../<app> --slug <app> --title "<Name>" --port 8100 --test-port 8101
   ```

   Take two ports that no other app of yours uses. Exit 1 lists placeholders that were left over, and 2 says what is wrong with
   the call. Stop on both. Never fill in a placeholder by hand: the template is broken then.
3. **Run its check** before anything is on GitHub. In the app's folder: `git init -b main`, then set it up as its `README.md` says.
   `scripts/check.sh` must pass. If it does not, the template is broken: say so, and do not repair the new app.
4. **Create the repo.** The bot cannot do this, so it needs the owner's login. Ask first, then run
   `gh repo create <owner>/<app> --private`.
5. **The first commit.** Write into the first paragraph of the README what the app does. `git add <names>`, then
   `git commit -m "<message>" -- <names>`, with the names of the files and folders (`ls -A` shows them; not `.git` and `.venv`). Then push to the new repo. This is the app's only commit that
   goes to main without a pull request.
6. **Let the bot in.** The owner adds the new repo to the GitHub App: GitHub, Settings, Applications, the App, Configure. Add a
   block for the repo to `scripts/gh-bot.toml`, like the one in the example file. It says where the key is, and never holds it. Try it: `python3 scripts/gh-bot.py --repo <owner>/<app> -- issue list`.
7. **Labels and settings.** In the app's folder, run `scripts/github-setup.sh --repo <owner>/<app>`. It uses the owner's login, so
   ask first. If your copy of q-circle is not in a folder named `q-circle` beside the app, put `GH_BOT=<your copy>/scripts/gh-bot.py`
   in front. `--dry-run` shows what it would do.
8. **Tell q-circle about it:**
   - `scripts/repo-registry.toml`: the app block of the example file, with every line adapted
   - `scripts/session-roster.toml`: the session `<app>`, and one for each role that gets its own. The example file shows both
   - the app page: the link to the repo and to its milestones
9. **The plan goes to GitHub,** through the bot:
   - One milestone per phase. It has one goal you can check, and the way to tell that it is done. No due date
   - The issues of the first milestone: one per use case, with its done checks. Say which issue blocks which. The later
     milestones get their issues when their turn comes. They start with `enhancement` and `candidate`, and are `approved` only after
     the owner's yes to them
   - One issue `Gate: <milestone>` in each, assigned to the owner. It lists what has to be true to close it
   - Then shorten the phases on the project page to one line each, with the link. What you replace goes to the history page, word
     for word
   - If the app grew from an idea, its issue moves from the q-circle repo to the app's repo:
     [Ideas](../../../standard/planning.md#ideas) says how. Link the idea's page to it
10. **Show the owner the milestones** and ask which one is built first. That answer starts the work.

Nothing runs anywhere yet. Test and production come with the first release; the app's own docs say how.

## The end

Run `python3 scripts/repo-status.py --fetch`: the new repo is listed and blocks nothing. Commit the wiki.

Then tell the owner:

- the repo, its folder, and whether its check passed
- the milestones, with the number of issues
- how it goes on: in the q-circle folder, start `claude -n <app>`, then type `/start-agent <app>`
- what comes first: the wireframes (`design-builder`, steps 1 and 2), then the stack, then a small version that works

## An app that exists

It already has a repo, so nothing is created and nothing is overwritten.

1. Part 1, with the plan for what is still ahead. The owner approves it, as for a new app.
2. Make the files from the template in a new folder elsewhere, as in step 2 of Part 2. Compare them with the repo. Bring over
   only what the repo does not have: the check, the hooks, the labels, the issue forms, the `design/` folder. When both have a
   file, show the owner the difference and ask.
3. Before it goes to GitHub, look for real data, keys and private names in the files **and in the history**. If you find any, stop and
   ask. A new repo without the old history is often the simplest way.
4. These changes come as a pull request. Then Part 2 from step 6.

## When something goes wrong

Stop and say which steps are done and which are not. Never delete a repo or a folder to start again without the owner's yes.
