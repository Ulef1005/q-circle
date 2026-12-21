# roles/

One page per role: what it owns, what it reads and writes, its limits and its start prompt.

| Page | Role |
|---|---|
| [wiki-agent](wiki-agent.md) | Guards this repo, files ideas, passes your decisions on, helps the other sessions |
| [product](product.md) | What gets built next and why: personas, milestones, issues |
| [architect](architect.md) | Guards the data model and cuts issues into slices |
| [marketing](marketing.md) | Who the app is for, what they use today, what is said and where |
| [design](design.md) | Works from a written briefing: directions, then the screens you approve |
| [app-session](app-session.md) | Builds the app, issue by issue |

**Ask a role:** "ask product whether we need an export" in any session. The `ask-role` skill starts a read-only advisor
and writes your decision down.

**Give a role its own session:** copy `wiki/templates/role-variation.md` to `roles/<role>/<app>/<role>-<app>.md`, add the
session to `scripts/session-roster.toml`, and start it with the role-session prompt in [app-session](app-session.md).

Everything about one app is in `roles/<role>/<app>/`. The pages here stay the same for every app. Text under CC BY 4.0.
