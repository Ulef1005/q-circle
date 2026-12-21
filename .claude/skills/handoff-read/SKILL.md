---
name: handoff-read
description: "Read another session's handoff, with its age and what changed since it was written. Use on '/handoff-read <session>', 'read the handoff of X', 'what did X leave', 'where did the X session stop'. Not for starting a session to work (start-agent, project-open)."
license: MIT
---

# Read a Handoff

```bash
python3 scripts/handoff.py read <session-name>
```

It prints the handoff from main on GitHub, never from a worktree. Below it come its age and the commits that have touched
the session's pages since. It ends with exit code 1 when there is no handoff.

Report the Summary, the Next Steps and every warning in a few lines. If pages changed since the handoff was written, its
State may be out of date: read those commits before you rely on it.
