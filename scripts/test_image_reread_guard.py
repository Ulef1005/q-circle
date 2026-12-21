#!/usr/bin/env python3
"""Tests for image-reread-guard.py: python3 -m pytest scripts/test_image_reread_guard.py. No network."""
import json, os, subprocess, sys, time
from pathlib import Path

HOOK = Path(__file__).resolve().parent / "image-reread-guard.py"


def call(tmp_path, event, path="", sid="s1", agent=None, source=None, tool="Read", raw=None):
    ev = {"session_id": sid, "hook_event_name": event, "tool_name": tool, "tool_input": {"file_path": str(path)}}
    if agent:
        ev["agent_id"] = agent
    if source:
        ev["source"] = source
    r = subprocess.run([sys.executable, str(HOOK)], input=raw if raw is not None else json.dumps(ev),
                       capture_output=True, text=True, env=dict(os.environ, HOME=str(tmp_path)))
    assert r.returncode == 0 and r.stderr == ""
    return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None


def read(tmp_path, path, **kw):
    """A Read as Claude Code runs it: PreToolUse, and PostToolUse only when it was allowed. True if allowed."""
    out = call(tmp_path, "PreToolUse", path, **kw)
    if out and out.get("permissionDecision") == "deny":
        return False
    call(tmp_path, "PostToolUse", path, **kw)
    return True


def pic(tmp_path, name="a.png", data=b"one"):
    p = tmp_path / name
    p.write_bytes(data)
    return p


def test_second_read_of_an_unchanged_picture_is_denied(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    out = call(tmp_path, "PreToolUse", p)
    assert out["permissionDecision"] == "deny" and "still in your context" in out["permissionDecisionReason"]


def test_a_second_try_after_a_deny_goes_through(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    assert not read(tmp_path, p)          # denied once
    assert read(tmp_path, p)              # the picture may have left the context: allowed
    assert not read(tmp_path, p)          # and the next plain repeat is denied again


def test_a_file_rewritten_during_the_read_is_not_marked_seen(tmp_path):
    p = pic(tmp_path)
    call(tmp_path, "PreToolUse", p)
    time.sleep(0.01)
    p.write_bytes(b"rewritten")           # changed between the Read and its PostToolUse
    call(tmp_path, "PostToolUse", p)
    assert read(tmp_path, p)


def test_state_is_private_and_bad_state_recovers(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    d = tmp_path / ".cache" / "claude-image-guard"
    assert (d.stat().st_mode & 0o777) == 0o700
    for bad in ("null", "[]", '{"seen": []}'):
        (d / "s1.json").write_text(bad)
        assert read(tmp_path, p)          # unreadable state allows the read
        assert not read(tmp_path, p)      # and is rebuilt


def test_compaction_leaves_a_session_with_a_similar_id_alone(tmp_path):
    p = pic(tmp_path)
    a, b = "s1", "s10"                                         # one id is a prefix of the other
    assert read(tmp_path, p, sid=a) and read(tmp_path, p, sid=b)
    call(tmp_path, "SessionStart", sid=a, source="compact")
    assert read(tmp_path, p, sid=a)
    assert not read(tmp_path, p, sid=b)


def test_a_new_capture_may_be_read(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    time.sleep(0.01)
    p.write_bytes(b"two!")
    assert read(tmp_path, p)


def test_compaction_and_clear_forget_but_resume_does_not(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    call(tmp_path, "SessionStart", source="resume")
    assert not read(tmp_path, p)
    call(tmp_path, "SessionStart", source="compact")
    assert read(tmp_path, p)
    call(tmp_path, "SessionStart", source="clear")
    assert read(tmp_path, p)


def test_subagents_and_other_sessions_keep_their_own_record(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    assert read(tmp_path, p, agent="sub1")
    assert not read(tmp_path, p, agent="sub1")
    assert read(tmp_path, p, sid="s2")
    assert read(tmp_path, p, agent="sub2")                     # read once, never denied
    call(tmp_path, "SessionStart", source="compact")          # the parent's compaction leaves subagents alone
    assert read(tmp_path, p)                                   # the parent may read again
    assert not read(tmp_path, p, agent="sub2")                 # the subagent still has it in its context


def test_compaction_clears_without_relying_on_the_second_try(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    call(tmp_path, "SessionStart", source="compact")
    assert call(tmp_path, "PreToolUse", p) is None


def test_a_deny_that_cannot_be_saved_is_not_given(tmp_path):
    p = pic(tmp_path)
    assert read(tmp_path, p)
    d = tmp_path / ".cache" / "claude-image-guard"
    d.chmod(0o500)                                            # state can no longer be written
    try:
        assert call(tmp_path, "PreToolUse", p) is None
    finally:
        d.chmod(0o700)


def test_same_file_by_another_path_counts(tmp_path):
    p = pic(tmp_path)
    (tmp_path / "link.png").symlink_to(p)
    assert read(tmp_path, p)
    assert not read(tmp_path, tmp_path / "link.png")


def test_non_pictures_and_other_tools_pass(tmp_path):
    t = pic(tmp_path, "notes.md", b"text")
    assert read(tmp_path, t) and read(tmp_path, t)
    p = pic(tmp_path)
    assert read(tmp_path, p)
    assert call(tmp_path, "PreToolUse", p, tool="Bash") is None


def test_failures_allow_the_read(tmp_path):
    assert call(tmp_path, "PreToolUse", raw="not json") is None
    assert call(tmp_path, "PreToolUse", tmp_path / "missing.png") is None
    assert call(tmp_path, "PreToolUse", pic(tmp_path), sid="") is None
