#!/usr/bin/env python3
"""PostToolUse hook (Bash): one short hint when a git or gh command printed a lot.

Git and gh output fills a session quickly. The hint names the
narrower form of the command that just ran. It fires only when the output was large (HINT_CHARS), at most once
per kind of command per session, and never for a command that runs one of the chain scripts. Any failure prints
nothing and exits 0: a hint is never worth a broken tool call.

State: ~/.cache/claude-git-hint/<session_id>.json, the kinds already hinted.
"""
import json, os, re, sys
from pathlib import Path

HINT_CHARS = 6000          # about 1,500 tokens
SKIP = re.compile(r"(?:^|[;&|(]\s*)(?:python3?\s+)?\S*(reviewer-chain|coder-chain|claude-review|opencode-review|red-check|bar-check)\.py")   # runs one, not mentions one
GIT = r"(?:^|[;&|(]\s*)git(?:\s+(?:-[Cc]\s+\S+|--[\w-]+(?:=\S+)?))*\s+"   # git at the start of a command, options before the verb
GH = r"(?:^|[;&|(]\s*)(?:gh|python3\s+\S*gh-bot\.py(?:\s+--repo\s+\S+)?\s+--)\s+"
SEG = r"[^;&|]*"      # the rest of this command, up to the next ; & or |
KINDS = [   # (kind, pattern on the command, hint)
    ("git-show", re.compile(GIT + r"show(?![\w-])(?!" + SEG + r"(--stat|--name-only|--name-status|--shortstat|--oneline|\s\S+:\S))"),
     "`git show --stat <rev>` first; then `git show <rev> -- <file>`, or `git show <rev>:<file> | sed -n 'A,Bp'` for an old version."),
    ("git-diff", re.compile(GIT + r"diff(?![\w-])(?!" + SEG + r"(--stat|--name-only|--name-status|--shortstat|--numstat))"),
     "`git diff --stat` first, then `git diff -- <file>`; `-U<n>` widens the context when one line is too little."),
    ("git-log", re.compile(GIT + r"log(?![\w-])(?!" + SEG + r"(--oneline|--format|--pretty))"),
     "`git log --oneline -n 10` (add `-- <path>` to narrow it)."),
    ("gh-view", re.compile(GH + r"(issue|pr)\s+view\b(?!" + SEG + r"--json)"),
     "`gh issue view <n> --json title,body` (or `--json comments --jq '.comments[-3:]'`) instead of the full view."),
    ("gh-api", re.compile(GH + r"api\b(?!" + SEG + r"(--jq|\s-q\s))"),
     "`gh api … --jq '<fields>'` returns only the fields you need."),
    ("gh-diff", re.compile(GH + r"pr\s+diff\b(?!" + SEG + r"--name-only)"),
     "`gh pr diff <n> --name-only` first, then the files you need."),
]


def output_size(resp):
    if isinstance(resp, dict):
        return sum(len(resp.get(k) or "") for k in ("stdout", "stderr") if isinstance(resp.get(k), str))
    return len(resp) if isinstance(resp, str) else 0


def main():
    ev = json.load(sys.stdin)
    if ev.get("tool_name") != "Bash":
        return
    cmd = (ev.get("tool_input") or {}).get("command") or ""
    if SKIP.search(cmd) or output_size(ev.get("tool_response")) < HINT_CHARS:
        return
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(ev.get("session_id") or ""))[:80]
    if not sid:
        return
    hit = next(((k, h) for k, p, h in KINDS if p.search(cmd)), None)
    if not hit:
        return
    state_dir = Path.home() / ".cache" / "claude-git-hint"
    state_dir.mkdir(parents=True, exist_ok=True)
    state_file = state_dir / f"{sid}.json"
    try:
        seen = set(json.loads(state_file.read_text()))
    except (OSError, ValueError, TypeError):
        seen = set()
    if hit[0] in seen:
        return
    seen.add(hit[0])
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": f"Output-size hint (shown once): that printed "
                                             f"over {HINT_CHARS // 4} tokens. Next time: {hit[1]}"}}), flush=True)
    state_file.write_text(json.dumps(sorted(seen)))   # after the print: a kill between loses no hint


if __name__ == "__main__":
    try:
        main()
    except Exception:   # fail open
        pass
    sys.exit(0)
