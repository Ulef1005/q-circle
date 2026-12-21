# Security policy

## Report a problem

Report security problems privately: open the repository's **Security** tab and choose **Report a vulnerability**. Do not open a public issue.

Say what you found, how to reproduce it and which commit you tested. You get a first answer within 14 days. Once a fix is out, the report is published as an advisory with credit to you, unless you prefer otherwise.

Only the newest version is supported.

## What q-circle does on your computer

- Agents run commands with your rights. Claude Code's permission settings decide what they may do without asking; look at `.claude/settings.json` before you start.
- The hooks and guards catch mistakes. They are not a barrier against an agent or a person who wants to get around them.
- The GitHub App's private key lets a script write to your repos. Keep it outside every repo. Give the App only the repos and permissions it needs.
- With a second model provider, the drafting and review chains send code to it. `scripts/model-chains.toml` lists every model that is used.

## In scope

Ways to make a script leak a key, run something it should not, merge without a green check, or bring another session's files to main. Problems in the app template count too.
