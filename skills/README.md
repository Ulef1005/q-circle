# skills/

The skills are in [`.claude/skills/`](../.claude/skills/), where Claude Code finds them. One folder per skill, with its
`SKILL.md`. MIT.

| Skill | What it does |
|---|---|
| `coach` | Explains q-circle and answers questions about it |
| `start-agent` | Starts a session where the last one stopped |
| `stop-agent` | Writes the handoff, pushes, checks that nothing is left |
| `handoff-read` | Shows what another session left |
| `ask-role` | Asks a role for advice |
| `project-start` | Creates a page for a project that is not an app |
| `project-open` | Opens a project, or changes its status |
| `project-review` | Tests a plan before you approve it |
| `app-new` | Plans a new app, then makes its repo, labels and first milestones |
| `issue-slicer` | Cuts an issue into steps that can be built |
| `design-builder` | Builds an app's design step by step, with your yes at each step |
| `reviewer-chain` | Has a second model review a change, then checks what it found |

The agents the skills start are in [`.claude/agents/`](../.claude/agents/): `role-advisor` answers as a role, `coder` builds
one task.
