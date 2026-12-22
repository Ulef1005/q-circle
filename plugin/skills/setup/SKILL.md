---
name: setup
description: Set up q-circle with the user - check what they have, make their own private copy of the repo from the template, fill in the settings and open the first session. Use on '/q-circle:setup', 'set up q-circle', 'install q-circle', 'start with q-circle'. Not for questions about q-circle (the coach skill) or for starting an app in an existing copy (its own app-new skill).
---

# Set-up

1. Read all of [agent-guide.md](../coach/agent-guide.md). Parts 1, 3 and 4 are the steps; the box at the top says how to go
   through them.
2. **Check first (Part 1).** Run only commands that read: `gh auth status`, `git --version`, `gitleaks version`,
   `python3 --version`. Say what is missing and how to get it.
3. **Ask for the place**: the GitHub account and the folder the copy goes in. If a repo named `q-circle` is already there,
   stop and say so.
4. **Go through Part 3** one command at a time. Show each command that creates or changes something, and wait for the yes.
   Creating the GitHub App and putting its key in place is the user's own step: never ask for the key or read it.
5. **End** with the command that opens the first session, and with what Part 4 does next. That session runs in the new copy.
