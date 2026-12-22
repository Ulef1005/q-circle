# Instructions for Codex and other agents

Read [CLAUDE.md](CLAUDE.md) in full before anything else: it is the contract every session of this repo works under, whichever
agent runs it. The skills are in `.claude/skills/`; `.agents/skills` points to the same folder.

The guards in `.claude/settings.json` run only in Claude Code. In another agent, keep their rules yourself: read the rules before
the first change, commit only the files you name, and write to GitHub only through `scripts/gh-bot.py`.
