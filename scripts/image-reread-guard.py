#!/usr/bin/env python3
"""Read hook: refuse reading a picture again that is unchanged and still in context.

A picture that was read is still in context, so a second read only costs tokens.

  PreToolUse Read    denies a read of a recorded picture whose size and mtime are unchanged, once: a second try
                     at the same unchanged picture goes through, for when it has left the context after all
                     (a rewind, a lost compaction event). Otherwise it notes the stamp the read will see.
  PostToolUse Read   records that stamp (taken before the read, so a file rewritten meanwhile is not marked seen).
  SessionStart       on compact or clear, forgets the session's pictures: they left the context.

Keyed by session and agent, so a subagent never inherits what its parent read. Any failure allows the read and
prints nothing: a guard that breaks a Read is worse than a wasted picture.

State: ~/.cache/claude-image-guard/<key>.json
"""
import hashlib, json, os, re, sys, tempfile
from pathlib import Path

EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def state_dir():
    return Path.home() / ".cache" / "claude-image-guard"


def sid_of(ev):
    return re.sub(r"[^A-Za-z0-9_-]", "", str(ev.get("session_id") or ""))[:80]


def key(ev):
    sid = sid_of(ev)
    if not sid:
        return None
    agent = str(ev.get("agent_id") or "")
    return sid + ("--" + hashlib.sha1(agent.encode()).hexdigest()[:12] if agent else "")


def load(d, k):
    try:
        data = json.loads((d / f"{k}.json").read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(d, k, data):
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, d / f"{k}.json")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def stamp(path):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def main():
    ev = json.load(sys.stdin)
    event = ev.get("hook_event_name")
    k = key(ev)
    if not k:
        return
    d = state_dir()
    if event == "SessionStart":
        if ev.get("source") in ("compact", "clear"):
            # Only the session's own record: a subagent has its own context, which the parent's compaction
            # does not touch.
            (d / f"{sid_of(ev)}.json").unlink(missing_ok=True)
        return
    if ev.get("tool_name") != "Read":
        return
    path = (ev.get("tool_input") or {}).get("file_path") or ""
    if not path.lower().endswith(EXTS):
        return
    path = os.path.realpath(path)
    state = load(d, k)
    seen, pending, denied = (state.get(n) if isinstance(state.get(n), dict) else {} for n in ("seen", "pending", "denied"))
    now = stamp(path)
    out = None
    if event == "PreToolUse":
        if seen.get(path) == now and denied.get(path) != now:
            denied[path] = now
            out = json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason": f"{os.path.basename(path)} is unchanged since you read it in this session "
                "and is still in your context: look at that earlier read instead. If it is no longer in your "
                "context, read it again: the next read of it goes through."}})
        else:
            denied.pop(path, None)
            pending[path] = now
    elif event == "PostToolUse":
        seen[path] = pending.pop(path, now)
    save(d, k, {"seen": seen, "pending": pending, "denied": denied})
    if out:                 # only after the save: a deny that was not recorded would repeat forever
        print(out)


if __name__ == "__main__":
    try:
        main()
    except Exception:   # fail open
        pass
    sys.exit(0)
