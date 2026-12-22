# The q-circle plugin

Two skills for Claude Code, so you can ask about q-circle and set it up before you have a copy of the repo:

```bash
claude plugin install q-circle --marketplace Ulef1005/q-circle
```

| Skill | What it does |
|---|---|
| `/q-circle:coach` | Explains q-circle, one part at a time, and answers your questions |
| `/q-circle:setup` | Makes your own private copy with you, step by step, and asks before each one |

The loop itself is not in the plugin. Its skills, scripts, roles and wiki work together in one repo, and that repo is yours:
the set-up makes it from the template.

`skills/coach/agent-guide.md` is a copy of [`site/agent-guide.md`](../site/agent-guide.md), written by `design/sources/home.py`.
The version in `.claude-plugin/plugin.json` goes up with each release; without that, nobody gets the update. MIT.
