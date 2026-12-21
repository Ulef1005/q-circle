#!/usr/bin/env python3
"""Claude Code hook: makes a session read its start page before it writes anything.

A session that starts work without reading CLAUDE.md and without running the start-agent (or
project-open) skill misses the rules and the handoff. One script serves five hook events (stdin JSON):

  SessionStart      writes <state dir>/start-guard/<session_id>.json (dir 0700) with
                    {"read_start_prompt": false, "opened": false, "wiki_agent": false} (not on a
                    compaction of a session that already has state: that keeps its progress) and prints
                    additionalContext (a warning when cwd is outside this repo, the start check, and the
                    session's handoff or a first-session opener). The state dir is `paths.state` in
                    q-circle.toml.
  PostToolUse       marks progress: Read of CLAUDE.md sets read_start_prompt; a Skill in OPEN_SKILLS
                    (start-agent and the project skills) sets opened; Read of roles/wiki-agent.md sets wiki_agent. PostToolUse, not
                    PreToolUse, so a Read or Skill that failed or was denied does not count.
  UserPromptSubmit  a typed /start-agent or /project-... loads the skill without a Skill tool call: a
                    prompt that starts with the command sets opened.
  PreToolUse        blocks (exit 2, message on stderr) Edit, Write, NotebookEdit and Bash commands that
                    run `git commit` or `git push` while the state file exists and neither
                    (read_start_prompt and opened) nor wiki_agent is true. Everything else is allowed.
  PreCompact        saves the branch, the uncommitted files and the unpushed commits, and prints what the
                    summary must keep. The SessionStart after the compaction shows the saved state once.

Fails open: a missing or corrupt state file, a missing session_id, or any exception allows.
CLAUDE_START_GUARD=off allows everything. Subagents share the parent's session_id, so a subagent
is blocked exactly when its parent is (a parent that read the page with sed in Bash, which no hook
sees, is blocked too; the message says so).

State updates take an flock on a sidecar <session_id>.json.lock and replace the file atomically
(temp file in the same dir, os.replace), so concurrent hooks lose no progress and a reader never
sees a half-written file. Git detection reuses commit-guard.py's tokenizer. A Read of CLAUDE.md
counts only when it covers the whole file, or the "Start Prompt" heading and its block when the file has one.
"""
import fcntl
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if sys.version_info < (3, 11):   # say it and stop: a guard that only crashes would let everything through
    print("q-circle's guards need Python 3.11 or newer as python3. This one is " + sys.version.split()[0] + ".", file=sys.stderr)
    event = sys.stdin.read()   # block the tools, but not the owner's prompts
    sys.exit(1 if any(f'"{e}"' in event for e in ("SessionStart", "UserPromptSubmit", "PostToolUse")) else 2)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import loopconfig  # noqa: E402
except SystemExit as e:   # a broken q-circle.toml must not switch this guard off: go on with the defaults
    print(f"{e}; this guard uses the default settings until the file is fixed", file=sys.stderr)
    os.environ["Q_CIRCLE_DEFAULTS"] = "1"
    import loopconfig  # noqa: E402

WIKI_ROOT = str(loopconfig.REPO)
STATE_DIR = loopconfig.STATE / "start-guard"
SESSION_PAGE = "CLAUDE.md"
AGENT_PAGE = "roles/wiki-agent.md"
WRITE_TOOLS = {"Edit", "Write", "NotebookEdit"}
GIT_WRITE_LOOSE = re.compile(r"\bgit\b.*\b(?:commit|push)(?![\w-])", re.S)

START_CHECK = ("Start check: before any write, a session reads CLAUDE.md and runs the start-agent skill "
               "(an app session) or a project skill (project-start, project-open, project-review); the wiki-agent reads "
               "roles/wiki-agent.md.")
CWD_WARNING = ("Warning: this session started outside " + WIKI_ROOT + ". Sessions must "
               "start there; restart the session in that directory.")


HANDOFF_DIR = "wiki/handoffs"
CONTEXT_CAP = 10000  # Claude Code cuts additionalContext at 10,000 characters
HANDOFF_CAP = 9000  # the longest part of a handoff that is shown
NO_HANDOFF_ROLES = {"wiki-agent"}


def project_handoffs():
    try:
        return sorted({p.name[:-len("-handoff.md")]
                       for p in (Path(WIKI_ROOT) / HANDOFF_DIR).glob("*-handoff.md")
                       if p.name != "wiki-agent-handoff.md"})
    except OSError:
        return []


def read_handoff(name):
    """Handoff text from origin/main (fresh fetch, 5 s cap), else the checkout's copy; None when absent."""
    rel = HANDOFF_DIR + "/" + name + "-handoff.md"
    try:
        subprocess.run(["git", "-C", WIKI_ROOT, "fetch", "-q", "origin"], timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r = subprocess.run(["git", "-C", WIKI_ROOT, "show", "origin/main:" + rel], timeout=5,
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        return (Path(WIKI_ROOT) / rel).read_text()
    except OSError:
        return None


def first_session_context(name):
    """Start text for a known session that has no handoff yet (its first start), else None.

    Known: a role session (`<app>-<role>`), an app or alias (start-agent), or an open project
    (project-open), checked against handoff.py's names. A first start needs no hand-pasted prompt and
    no project question. Any error falls back to the PROJECT UNKNOWN text."""
    role_session = False
    try:
        spec = importlib.util.spec_from_file_location("handoff", Path(__file__).resolve().parent / "handoff.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        root = Path(WIKI_ROOT)
        wiki = root / "wiki"
        if name not in mod.known_sessions(root):
            return None
        roles = mod.role_sessions(root)
        app_session = (name in roles or name in mod.SESSION_ALIASES
                       or (wiki / "apps" / (name + "-app.md")).is_file())
        role_session = name in roles
        # project-open resolves an open project; a closed one gets no opener.
        project_session = (wiki / "projects" / (name + ".md")).is_file()
        if not (app_session or project_session):
            return None
    except Exception:
        return None
    opener = "/start-agent " + name if app_session else "/project-open " + name
    start_prompt = ("the role page in roles/ (§ Start Prompt); the opening skill supplies the role line"
                    if role_session else
                    "CLAUDE.md; the opening skill supplies the role sentence")
    return ("FIRST SESSION: '" + name + "' is a known session with no handoff yet (" + HANDOFF_DIR + "/" + name
            + "-handoff.md is absent on origin/main). Do not ask which project this is: open with `" + opener
            + "` and follow " + start_prompt + ". "
            "Its first close writes the handoff.")


def handoff_context(event, room=CONTEXT_CAP):
    """Start text for a project session: its handoff, or the instruction to ask which project.

    The session name is the project slug. A resume keeps its context, so it gets nothing; the
    wiki-agent gets nothing (its start differs).
    """
    if event.get("source") == "resume":
        return None
    name = str(event.get("session_title") or event.get("session_name") or "").strip().lower()
    if name in NO_HANDOFF_ROLES:
        return None
    valid = bool(re.fullmatch(r"[a-z0-9][a-z0-9-]*", name))
    text = read_handoff(name) if valid else None
    if text is None and valid:
        first = first_session_context(name)
        if first:
            return first
    owner = loopconfig.OWNER
    if text is None:
        known = ", ".join(project_handoffs()) or "none found"
        return ("PROJECT UNKNOWN: this session's name (" + (name or "none") + ") matches no project handoff. "
                "Before any other work, ask " + owner + " which project this session is for with AskUserQuestion "
                "(options: " + known + "; they can type another name), then read that project's handoff: "
                "git fetch -q origin && git show origin/main:" + HANDOFF_DIR + "/<project>-handoff.md. "
                "Skip the question if " + owner + " starts a new project or an app, or is clearly not starting project work.")
    head = ("Handoff for project '" + name + "' (injected from origin/main; do not read it again; "
            "its Read First list still applies):\n\n")
    tail = ("\n\nVerify: this handoff was chosen from the session name '" + name + "'. If ListAgents names this "
            "session differently, or " + owner + " says it is another project, discard this handoff and ask "
            + owner + " which project this is before any other work (a /clear or /rename can leave a stale name).")
    # The cut leaves room for the text before it and the Verify line, so the 10,000 cap never drops them.
    # Counted in UTF-8 bytes, the strictest unit Claude Code could use.
    cap = max(0, min(HANDOFF_CAP, room - len(head.encode()) - len(tail.encode()) - 120))
    if len(text.encode()) > cap:
        text = (text.encode()[:cap].decode(errors="ignore")
                + "\n[handoff cut at " + str(cap) + " bytes; read the rest from origin/main]")
    return head + text + tail


def log_start_event(event):
    """Append the name fields of each SessionStart to events.jsonl (evidence for a wrong injection)."""
    try:
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "session_id": event.get("session_id"),
               "source": event.get("source"), "session_title": event.get("session_title"),
               "session_name": event.get("session_name")}
        log = STATE_DIR / "events.jsonl"
        if log.exists() and log.stat().st_size > 200000:
            lines = log.read_text().splitlines()[-500:]
            log.write_text("\n".join(lines) + "\n")
        with open(log, "a") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:
        pass


def state_path(session_id):
    if (not isinstance(session_id, str) or session_id.startswith(".")
            or not re.fullmatch(r"[A-Za-z0-9._-]+", session_id)):
        return None
    return STATE_DIR / (session_id + ".json")


def write_state(path, state):
    """Atomic replace: readers see the old or the new file, never a truncated one."""
    fd, tmp = tempfile.mkstemp(dir=str(STATE_DIR), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(state))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_state(path):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def on_session_start(event):
    path = state_path(event.get("session_id"))
    if path is None:
        return 0
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(STATE_DIR, 0o700)
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        # A compaction keeps the session's progress: otherwise a running session is blocked mid-work. A new
        # session, /clear and a resume still start from nothing, and so does a compaction with no state file yet.
        if not (event.get("source") == "compact" and load_state(path) is not None):
            write_state(path, {"read_start_prompt": False, "opened": False, "wiki_agent": False})
    log_start_event(event)
    cwd = event.get("cwd") or ""
    parts = []
    if cwd != WIKI_ROOT and not cwd.startswith(WIKI_ROOT + "/"):
        parts.append(CWD_WARNING)
    parts.append(START_CHECK)
    try:
        after = compact_context(event)   # before the handoff: the cap cuts from the end
    except Exception:
        after = None
    if after:
        parts.append(after)
    try:
        extra = handoff_context(event, CONTEXT_CAP - len("\n".join(parts).encode()) - 1)
    except Exception:
        extra = None
    if extra:
        parts.append(extra)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                             "additionalContext": "\n".join(parts)}}), flush=True)
    if SERVE_AFTER_PRINT:
        try:   # shown once; the file stays readable until the next PreCompact replaces it
            write_state(SERVE_AFTER_PRINT[0], dict(SERVE_AFTER_PRINT[1], served=True))
        except OSError:
            pass
    return 0


def start_prompt_span(file_path):
    """(heading line, last line of its block) in the file, or None when unreadable or absent."""
    try:
        lines = Path(file_path).read_text().splitlines()
    except (OSError, ValueError):
        return None
    for n, line in enumerate(lines, 1):
        m = re.match(r"(#+)\s+Start Prompt\b", line)
        if m:
            level = len(m.group(1))
            end = len(lines)
            for k in range(n + 1, len(lines) + 1):
                m2 = re.match(r"(#+)\s", lines[k - 1])
                if m2 and len(m2.group(1)) <= level:
                    end = k - 1
                    break
            return n, end
    return None


def covers_start_prompt(inp):
    """True when the Read shows the Start Prompt: whole file, or a range over heading and block."""
    def num(v):
        return v if isinstance(v, int) and not isinstance(v, bool) else None
    offset, limit = num(inp.get("offset")), num(inp.get("limit"))
    start = max(offset or 1, 1)
    span = start_prompt_span(str(inp.get("file_path") or ""))
    if span is None:  # heading not found: count only a Read without a limit from the top
        return limit is None and start <= 1
    heading, last = span
    end = start + limit - 1 if limit is not None else float("inf")
    return start <= heading and end >= last


def is_start_page(fp):
    """This repo's CLAUDE.md, in the main checkout or a worktree of it; not an app repo's CLAUDE.md."""
    p = Path(fp)
    return p.name == SESSION_PAGE and (p.parent / "scripts" / "session-start-guard.py").exists()


def on_post_tool_use(event):
    path = state_path(event.get("session_id"))
    if path is None or not path.exists():
        return 0
    tool, inp = event.get("tool_name"), event.get("tool_input") or {}
    key = None
    if tool == "Read":
        fp = str(inp.get("file_path") or "")
        if is_start_page(fp):
            key = "read_start_prompt" if covers_start_prompt(inp) else None
        elif fp.endswith(AGENT_PAGE):
            key = "wiki_agent"
    elif tool == "Skill" and inp.get("skill") in OPEN_SKILLS:
        key = "opened"
    if key is None:
        return 0
    mark(path, key)
    return 0


def mark(path, key):
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = load_state(path)
        if state is not None and not state.get(key):
            state[key] = True
            write_state(path, state)


# start-agent opens an app session, project-open a project session. project-start and project-review run in a
# fresh session that has nothing to open yet, so they count too; each of them reads CLAUDE.md first.
OPEN_SKILLS = {"project-open", "project-review", "project-start", "start-agent"}
OPEN_COMMAND = re.compile(r"^\s*(?:<command-name>\s*)?/?(?:" + "|".join(sorted(OPEN_SKILLS)) + r")(?![\w-])")


def on_user_prompt_submit(event):
    """A user-typed /project-open loads the skill without a Skill tool call, so PostToolUse never sees it.
    Only a prompt that STARTS with the command counts: a pasted text that mentions it does not."""
    path = state_path(event.get("session_id"))
    if path is None or not path.exists():
        return 0
    if OPEN_COMMAND.match(str(event.get("prompt") or "")):
        mark(path, "opened")
    return 0


_COMMIT_GUARD = None


def commit_guard():
    global _COMMIT_GUARD
    if _COMMIT_GUARD is None:
        spec = importlib.util.spec_from_file_location(
            "commit_guard", Path(__file__).resolve().parent / "commit-guard.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _COMMIT_GUARD = mod
    return _COMMIT_GUARD


def _segments_of(cg, cmd):
    """Token lists of the whole command, plus of each physical line on its own.

    shlex drops the newline that ends a comment, so `git status # x` newline `git push` would hide
    the push; tokenizing each line separately restores that boundary. A line that does not parse
    on its own (inside a quoted multi-line string) is skipped; the whole-command pass covers it.
    """
    out = list(cg.segments(cmd))  # may raise ValueError: the caller falls back
    if "\n" in cmd:
        for line in cmd.split("\n"):
            try:
                out.extend(cg.segments(line))
            except ValueError:
                pass
    return out


def _nested_command(rest):
    """The string after a shell's -c flag (also -lc, -ec ...), or None."""
    for j, tok in enumerate(rest):
        if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", tok):
            return rest[j + 1] if j + 1 < len(rest) else None
    return None


def _git_write_in(cg, cmd, depth):
    for seg in _segments_of(cg, cmd):
        idx, prog = cg.program(seg)
        if idx is None:
            continue
        rest = seg[idx + 1:]
        if prog == "git":
            sub, _ = cg.git_subcommand(rest)
            if sub in ("commit", "push"):
                return True
        elif prog in cg.SHELLS and depth < 3:
            inner = _nested_command(rest)
            if inner is not None and _git_write_in(cg, inner, depth + 1):
                return True
    return False


def runs_git_write(cmd):
    """True when the command runs a git commit or push, also inside bash -c (commit-guard's parser)."""
    try:
        return _git_write_in(commit_guard(), cmd, 0)
    except Exception:  # unparseable, or commit-guard unavailable: loose match, err towards blocking
        return bool(GIT_WRITE_LOOSE.search(cmd))


def is_write(tool, inp):
    if tool in WRITE_TOOLS:
        return True
    return tool == "Bash" and runs_git_write(str(inp.get("command") or ""))


def on_pre_tool_use(event):
    tool, inp = event.get("tool_name"), event.get("tool_input") or {}
    if not is_write(tool, inp):
        return 0
    path = state_path(event.get("session_id"))
    if path is None or not path.exists():
        return 0
    state = load_state(path)
    if state is None or state.get("wiki_agent") is True:
        return 0
    missing = []
    if not state.get("read_start_prompt"):
        missing.append("read " + SESSION_PAGE + " with the Read tool, the whole file"
                       " (a Read with offset/limit counts only when it covers the whole Start Prompt section)")
    if not state.get("opened"):
        missing.append("run the start-agent skill (an app session) or a project skill (project-start, project-open, project-review)")
    if not missing:
        return 0
    sys.stderr.write("Blocked by session-start-guard (covers Edit, Write, NotebookEdit, git commit and git push; "
                     "not gh-bot GitHub writes): before writing, " + " and ".join(missing)
                     + ". (The wiki-agent instead reads " + AGENT_PAGE
                     + ".) Only a Read-tool read counts: cat, sed or head in Bash do not. A subagent"
                     + " shares its parent's state, so the parent satisfies the check before it"
                     + " delegates. Set CLAUDE_START_GUARD=off to disable.\n")
    return 2


SERVE_AFTER_PRINT = None   # (path, snapshot) of the state the start text shows
COMPACT_KEEP = ("Keep in the summary, verbatim where quoted: the session name and its role; every question put to the owner "
                "that is still open, and each of the owner's answers word for word; every running background task, "
                "subagent or agent with its id and what it waits on; branches, worktrees and commits not yet "
                "pushed or merged (unpushed), and uncommitted files; review rounds used per branch; the next action.")
COMPACT_FRESH = 1800   # seconds: a snapshot older than this is not from the compaction just finished


def _git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=10, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def precompact_path(session_id):
    path = state_path(session_id)
    return path.with_name(path.stem + "-precompact.json") if path else None


def _lines(out):
    """Lines of a git query's output, or None when the query failed (unknown, never "clean")."""
    return None if out is None else [ln for ln in out.splitlines() if ln.strip()]


def on_pre_compact(event):
    """Save the session's git state before a compaction and print what the summary must keep. Never blocks.
    An earlier snapshot is removed first, so a save that fails leaves none rather than a stale one."""
    print(COMPACT_KEEP, flush=True)
    path = precompact_path(event.get("session_id"))
    if path is None:
        return 0
    try:
        path.unlink()
    except OSError:
        pass
    cwd = event.get("cwd") if isinstance(event.get("cwd"), str) else ""
    name = str(event.get("session_title") or event.get("session_name") or "").strip() or None
    if cwd:
        head = _git(cwd, "branch", "--show-current")
        branch = None if head is None else (head.strip() or "detached HEAD")
        status = _lines(_git(cwd, "status", "--porcelain"))
        dirty = None if status is None else [ln[3:].split(" -> ")[-1] for ln in status if len(ln) > 3]
        if _git(cwd, "rev-parse", "--abbrev-ref", "@{upstream}") is not None:
            unpushed = _lines(_git(cwd, "log", "--oneline", "@{upstream}..HEAD"))
        else:   # no upstream: every commit that is on no remote
            unpushed = _lines(_git(cwd, "log", "--oneline", "HEAD", "--not", "--remotes"))
        trees = _lines(_git(cwd, "worktree", "list"))
    else:
        branch, dirty, unpushed, trees = None, None, None, None
    snap = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "at": time.time(), "trigger": event.get("trigger"), "session": name,
            "cwd": cwd, "branch": branch, "dirty": dirty, "unpushed": unpushed, "worktrees": trees}
    try:
        STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_state(path, snap)
    except OSError:
        pass
    return 0


def compact_context(event):
    """After a compaction: the state saved just before it (kept for the session to read; the next PreCompact
    replaces it), or None when there is none from this compaction."""
    if event.get("source") != "compact":
        return None
    path = precompact_path(event.get("session_id"))
    snap = load_state(path) if path else None
    if not isinstance(snap, dict) or snap.get("served"):
        return None   # served: it belonged to an earlier compaction, whose start already showed it
    at = snap.get("at")
    if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0 <= time.time() - at <= COMPACT_FRESH:
        return None   # not from this compaction: its PreCompact save failed, and an old file could not be removed
    dirty, unpushed = snap.get("dirty"), snap.get("unpushed")
    if isinstance(dirty, list):
        dirty_text = (", ".join(str(d)[:120] for d in dirty[:10]) or "none") + (" and more" if len(dirty) > 10 else "")
    else:
        dirty_text = "unknown"
    pushed_text = (str(len(unpushed)) + " unpushed commit(s)") if isinstance(unpushed, list) else "unpushed: unknown"
    global SERVE_AFTER_PRINT
    SERVE_AFTER_PRINT = (path, snap)   # marked served only once the start text is written (on_session_start)
    return ("Compacted. State saved before the compaction (" + str(snap.get("ts")) + ", " + str(path) + "): branch "
            + str(snap.get("branch") or "unknown")[:120] + "; uncommitted: " + dirty_text + "; " + pushed_text
            + ". Check the summary against it and against git before relying on it.")


HANDLERS = {"SessionStart": on_session_start, "PostToolUse": on_post_tool_use,
            "PreToolUse": on_pre_tool_use, "UserPromptSubmit": on_user_prompt_submit,
            "PreCompact": on_pre_compact}


def main():
    if os.environ.get("CLAUDE_START_GUARD") == "off":
        return 0
    try:
        event = json.load(sys.stdin)
        handler = HANDLERS.get(event.get("hook_event_name"))
        return handler(event) if handler else 0
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
