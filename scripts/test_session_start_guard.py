#!/usr/bin/env python3
"""Tests for session-start-guard.py (plain Python, no pytest needed; pytest also collects them).

Each test gets a temp folder `h`: a copy of the scripts as a stand-in repo (h/repo) and a q-circle.toml
that puts the state dir in h/state, so the real state dir and the real repo are never touched. Feeds hook
JSON on stdin via subprocess.
"""
import fcntl
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
COPIED = ("session-start-guard.py", "commit-guard.py", "handoff.py", "loopconfig.py")
SP = "{WIKI}/CLAUDE.md"
WA = "{WIKI}/roles/wiki-agent.md"
STATE_REL = "state/start-guard"


def setup(h):
    """The stand-in repo and config under h (once)."""
    repo = Path(h).resolve() / "repo"   # resolved: the guard derives the repo from its own real path
    if not repo.exists():
        (repo / "scripts").mkdir(parents=True)
        for name in COPIED:
            shutil.copy(SCRIPTS / name, repo / "scripts" / name)
        (Path(h) / "q-circle.toml").write_text(
            '[owner]\nname = "the owner"\n[paths]\nworkspace = "%s"\nstate = "%s"\n' % (h, Path(h) / "state"))
    return repo


def guard(h):
    return setup(h) / "scripts" / "session-start-guard.py"


def env_for(h, **env):
    e = dict(os.environ, Q_CIRCLE_CONFIG=str(Path(h) / "q-circle.toml"))
    e.pop("CLAUDE_START_GUARD", None)
    e.update(env)
    return e


def fill(h, obj):
    """Replace the {WIKI} placeholder in every string of an event."""
    wiki = str(setup(h))
    return json.loads(json.dumps(obj).replace("{WIKI}", wiki))


def run(h, event, **env):
    raw = event if isinstance(event, str) else json.dumps(fill(h, event))
    p = subprocess.run([sys.executable, str(guard(h))], input=raw, capture_output=True, text=True,
                       env=env_for(h, **env))
    return p.returncode, p.stdout, p.stderr


def ev(name, sid="s1", **kw):
    return dict({"hook_event_name": name, "session_id": sid, "cwd": "{WIKI}"}, **kw)


def pre(tool, sid="s1", **inp):
    return ev("PreToolUse", sid, tool_name=tool, tool_input=inp)


def post(tool, sid="s1", **inp):
    return ev("PostToolUse", sid, tool_name=tool, tool_input=inp)


def state(h, sid="s1"):
    return json.loads((Path(h) / STATE_REL / (sid + ".json")).read_text())


def start(h, sid="s1", cwd="{WIKI}"):
    return run(h, ev("SessionStart", sid, cwd=cwd))


def test_session_start_writes_state_and_context():
    with tempfile.TemporaryDirectory() as h:
        rc, out, _ = start(h)
        assert rc == 0
        assert state(h) == {"read_start_prompt": False, "opened": False, "wiki_agent": False}
        assert oct((Path(h) / STATE_REL).stat().st_mode & 0o777) == "0o700"
        ctx = json.loads(out)["hookSpecificOutput"]
        assert ctx["hookEventName"] == "SessionStart"
        assert "Start check:" in ctx["additionalContext"]
        assert "Warning" not in ctx["additionalContext"]


def test_compaction_keeps_progress_but_a_new_start_resets():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, post("Read", file_path=SP))
        run(h, post("Skill", skill="project-open"))
        rc, out, _ = run(h, ev("SessionStart", source="compact"))
        assert rc == 0 and "Start check:" in json.loads(out)["hookSpecificOutput"]["additionalContext"]
        assert state(h) == {"read_start_prompt": True, "opened": True, "wiki_agent": False}
        assert run(h, pre("Write", file_path="/x"))[0] == 0
        run(h, ev("SessionStart", source="clear"))
        assert state(h)["opened"] is False
        run(h, ev("SessionStart", sid="s9", source="compact"))  # no state yet: starts from nothing
        assert state(h, "s9") == {"read_start_prompt": False, "opened": False, "wiki_agent": False}
        assert run(h, pre("Write", sid="s9", file_path="/x"))[0] == 2


def test_cwd_outside_the_repo_warns():
    with tempfile.TemporaryDirectory() as h:
        _, out, _ = start(h, cwd="/somewhere/else")
        ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        assert "must start there" in ctx and "Start check:" in ctx
        _, out, _ = start(h, sid="s2", cwd="{WIKI}/scripts")
        assert "Warning" not in json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_write_blocked_then_allowed():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        for tool in ("Edit", "Write", "NotebookEdit"):
            rc, _, err = run(h, pre(tool, file_path="/x"))
            assert rc == 2 and "CLAUDE.md" in err and "project-open" in err and "start-agent" in err, tool
            assert "Read tool" in err and "sed" in err and "subagent" in err, tool
        run(h, post("Read", file_path=SP))
        assert state(h)["read_start_prompt"] is True
        rc, _, err = run(h, pre("Edit", file_path="/x"))
        assert rc == 2 and "project-open" in err and "read CLAUDE.md" not in err
        run(h, post("Skill", skill="project-open"))
        assert state(h)["opened"] is True
        for tool in ("Edit", "Write", "NotebookEdit"):
            assert run(h, pre(tool, file_path="/x"))[0] == 0


def test_skill_first_names_the_page_only():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, post("Skill", skill="project-open"))
        rc, _, err = run(h, pre("Write", file_path="/x"))
        assert rc == 2 and "read CLAUDE.md" in err


def test_typed_slash_command_counts_as_opened():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, ev("UserPromptSubmit", prompt="/project-open reading-list"))
        assert state(h)["opened"] is True
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, ev("UserPromptSubmit", prompt="<command-name>/project-open</command-name>"))
        assert state(h)["opened"] is True


def test_start_agent_counts_as_opened_typed_or_as_a_skill():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, ev("UserPromptSubmit", prompt="/start-agent reading-list"))
        assert state(h)["opened"] is True
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, post("Skill", skill="start-agent"))
        assert state(h)["opened"] is True
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, ev("UserPromptSubmit", prompt="/start-agents"))
        run(h, ev("UserPromptSubmit", prompt="/start-agent-x"))
        assert state(h)["opened"] is False


def test_the_project_skills_for_a_fresh_session_count_but_still_need_the_contract():
    for name in ("project-start", "project-review"):
        with tempfile.TemporaryDirectory() as h:
            start(h)
            run(h, ev("UserPromptSubmit", prompt=f"/{name} garden"))
            assert state(h)["opened"] is True, name
            assert run(h, pre("Write", file_path="/x"))[0] == 2, name
            run(h, post("Read", file_path=SP))
            assert run(h, pre("Write", file_path="/x"))[0] == 0, name
        with tempfile.TemporaryDirectory() as h:
            start(h)
            run(h, post("Skill", skill=name))
            assert state(h)["opened"] is True, name


def test_prompt_that_only_mentions_the_command_does_not_count():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, ev("UserPromptSubmit", prompt="please do not run /project-open yet"))
        run(h, ev("UserPromptSubmit", prompt="/project-opened"))
        assert state(h)["opened"] is False


def test_other_skill_and_read_do_not_count():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, post("Skill", skill="some-other-skill"))
        run(h, post("Read", file_path="{WIKI}/README.md"))
        assert state(h) == {"read_start_prompt": False, "opened": False, "wiki_agent": False}


def test_subagent_shares_the_parent_state():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        sub = dict(pre("Bash", command="git " + "commit -m x -- a"), agent_id="a1", agent_type="coder")
        assert run(h, sub)[0] == 2
        run(h, post("Read", file_path=SP))
        run(h, post("Skill", skill="project-open"))
        assert run(h, sub)[0] == 0


def test_wiki_agent_path():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        assert run(h, pre("Edit", file_path="/x"))[0] == 2
        run(h, post("Read", file_path=WA))
        assert state(h)["wiki_agent"] is True
        assert run(h, pre("Edit", file_path="/x"))[0] == 0
        assert run(h, pre("Bash", command="git push"))[0] == 0


def test_bash_git_commit_push_blocked_others_allowed():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        for cmd in ("git commit -m x -- a", "git push", "git add a && git commit -m x -- a",
                    "cd /x; git push origin main", "git -C /x commit -m y -- a"):
            assert run(h, pre("Bash", command=cmd))[0] == 2, cmd
        for cmd in ("ls", "git status", "git add a", "git log", "git commit-tree abc",
                    'echo "git commit"', "python3 scripts/lint.py", ""):
            assert run(h, pre("Bash", command=cmd))[0] == 0, cmd


def test_non_write_tools_always_allowed():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        for tool in ("Read", "Grep", "Glob", "Skill", "Agent", "WebFetch"):
            assert run(h, pre(tool, file_path="/x"))[0] == 0, tool


def test_fail_open():
    with tempfile.TemporaryDirectory() as h:
        # no state file
        assert run(h, pre("Edit", file_path="/x"))[0] == 0
        # corrupt state file
        start(h)
        sf = Path(h) / STATE_REL / "s1.json"
        sf.write_text("{not json")
        assert run(h, pre("Edit", file_path="/x"))[0] == 0
        sf.write_text("[1]")
        assert run(h, pre("Edit", file_path="/x"))[0] == 0
        # missing / odd session_id
        e = pre("Edit", file_path="/x")
        del e["session_id"]
        assert run(h, e)[0] == 0
        assert run(h, pre("Edit", sid="../s1", file_path="/x"))[0] == 0
        # garbage stdin, unknown event, null tool_input
        assert run(h, "not json")[0] == 0
        assert run(h, "")[0] == 0
        assert run(h, ev("Stop"))[0] == 0
        assert run(h, ev("PreToolUse", tool_name="Edit", tool_input=None))[0] == 0
        assert run(h, ev("SessionStart", sid=None))[0] == 0


def test_env_override():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        assert run(h, pre("Edit", file_path="/x"))[0] == 2
        assert run(h, pre("Edit", file_path="/x"), CLAUDE_START_GUARD="off")[0] == 0
        rc, out, _ = run(h, ev("SessionStart", sid="s9"), CLAUDE_START_GUARD="off")
        assert rc == 0 and out == ""
        assert not (Path(h) / STATE_REL / "s9.json").exists()


def test_git_detection_uses_commit_guard_parsing():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        for cmd in ('git -C "/path with space" push', "git --no-pager push", "   git push",
                    "\tgit commit -m x -- a", "git -c core.x=1 push origin main",
                    "FOO=1 git push", "true && git --no-pager commit -m x -- a"):
            assert run(h, pre("Bash", command=cmd))[0] == 2, cmd
        for cmd in ('git -C "/path with space" status', "git --no-pager log", "  ls"):
            assert run(h, pre("Bash", command=cmd))[0] == 0, cmd


def test_comment_does_not_hide_the_next_line_and_nested_shells_are_scanned():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        for cmd in ("git status # inspect first\ngit push", "ls # x\n  git commit -m a -- f",
                    "bash -c 'cd /repo && git push'", "sh -c \"git commit -m x -- a\"",
                    "zsh -c 'git push'", "env FOO=1 bash -c 'git push'", "bash -lc 'git push'",
                    "bash -c \"bash -c 'git push'\""):
            assert run(h, pre("Bash", command=cmd))[0] == 2, cmd
        for cmd in ("git status # git push", "bash -c 'git status'", "bash script.sh",
                    "bash -c 'echo git push'", "ls # x\ngit status"):
            assert run(h, pre("Bash", command=cmd))[0] == 0, cmd


def _page(root, extra_before=0):
    """A CLAUDE.md with a Start Prompt section; returns (path, heading line, last line of the block)."""
    f = Path(root) / "CLAUDE.md"
    (Path(root) / "scripts").mkdir(exist_ok=True)   # what marks the folder as a checkout of this repo
    (Path(root) / "scripts" / "session-start-guard.py").touch()
    lines = ["# Title"] + ["intro"] * (8 + extra_before) + ["### Start Prompt"] + ["body"] * 5 \
        + ["## Backup", "tail"]
    f.write_text("\n".join(lines) + "\n")
    heading = 10 + extra_before
    return str(f), heading, heading + 5


def test_partial_read_of_the_page_does_not_count():
    with tempfile.TemporaryDirectory() as h, tempfile.TemporaryDirectory() as r:
        fp, heading, last = _page(r)
        start(h)
        for extra in ({"offset": 1, "limit": 10}, {"limit": 5}, {"offset": heading + 1},
                      {"offset": 1, "limit": last - 1}, {"offset": heading + 1, "limit": 50}):
            run(h, post("Read", file_path=fp, **extra))
            assert state(h)["read_start_prompt"] is False, extra
        assert run(h, pre("Edit", file_path="/x"))[0] == 2
        run(h, post("Read", file_path=fp, offset=1, limit=last))
        assert state(h)["read_start_prompt"] is True


def test_full_and_covering_reads_of_the_page_count():
    for extra in ({}, {"offset": 1}, {"offset": 5}, {"limit": 2000}, {"offset": 3, "limit": 100}, {"offset": 10}):
        with tempfile.TemporaryDirectory() as h, tempfile.TemporaryDirectory() as r:
            fp, _, _ = _page(r)
            start(h)
            run(h, post("Read", file_path=fp, **extra))
            assert state(h)["read_start_prompt"] is True, extra


def test_unreadable_page_counts_only_reads_without_limit():
    p = SP   # the stand-in repo has no CLAUDE.md
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, post("Read", file_path=p, limit=50))
        run(h, post("Read", file_path=p, offset=20))
        assert state(h)["read_start_prompt"] is False
        run(h, post("Read", file_path=p))
        assert state(h)["read_start_prompt"] is True


def test_another_repos_claude_md_does_not_count():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        run(h, post("Read", file_path="/some/app/CLAUDE.md"))
        assert state(h)["read_start_prompt"] is False


def _ctx(h, **kw):
    rc, out, _ = run(h, ev("SessionStart", **kw))
    assert rc == 0
    return json.loads(out)["hookSpecificOutput"]["additionalContext"]


def _write(root, rel, text):
    f = Path(root) / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


HANDOFF = "---\ntype: handoff\n---\n# Handoff\n\n## Read First\n\n- [CLAUDE.md](../../CLAUDE.md)\n"


def test_session_start_injects_the_handoff_of_the_named_project():
    with tempfile.TemporaryDirectory() as h:
        _write(setup(h), "wiki/handoffs/reading-list-handoff.md", HANDOFF)
        c = _ctx(h, session_title="reading-list", source="startup")
        assert "Handoff for project 'reading-list'" in c and "## Read First" in c
        assert len(c) < 10000


def test_injected_handoff_ends_with_a_name_check():
    with tempfile.TemporaryDirectory() as h:
        _write(setup(h), "wiki/handoffs/reading-list-handoff.md", HANDOFF)
        c = _ctx(h, session_title="reading-list", source="clear")
        assert c.rstrip().endswith("this is before any other work (a /clear or /rename can leave a stale name).")
        assert "If ListAgents names this session differently" in c


def test_session_start_logs_the_name_fields():
    with tempfile.TemporaryDirectory() as h:
        _ctx(h, session_title="reading-list", session_name="old-name", source="clear")
        rec = json.loads((Path(h) / STATE_REL / "events.jsonl").read_text().splitlines()[-1])
        assert rec["source"] == "clear" and rec["session_title"] == "reading-list" and rec["session_name"] == "old-name"
        assert rec["session_id"] == "s1"


def test_unknown_or_missing_name_asks_for_a_project():
    with tempfile.TemporaryDirectory() as h:
        _write(setup(h), "wiki/handoffs/reading-list-handoff.md", HANDOFF)
        for kw in ({}, {"session_title": "clear"}, {"session_title": "../x"}):
            c = _ctx(h, **kw)
            assert "PROJECT UNKNOWN" in c and "AskUserQuestion" in c and "reading-list" in c


def test_known_session_without_a_handoff_gets_its_opener():
    with tempfile.TemporaryDirectory() as h:
        root = setup(h)
        _write(root, "wiki/apps/reading-list-app.md", "---\ntype: app\n---\n# app\n")
        _write(root, "roles/marketing.md", "---\ntype: role\n---\n# marketing\n")
        _write(root, "roles/marketing/reading-list/marketing-reading-list.md", "---\ntype: role\n---\n# v\n")
        c = _ctx(h, session_title="reading-list-marketing", source="startup")  # a role session
        assert "FIRST SESSION" in c and "/start-agent reading-list-marketing" in c
        c = _ctx(h, session_title="reading-list", source="startup")  # an app
        assert "FIRST SESSION" in c and "/start-agent reading-list" in c
        c = _ctx(h, session_title="no-such-session-xyz", source="startup")
        assert "PROJECT UNKNOWN" in c and "FIRST SESSION" not in c


def test_role_session_start_prompt_differs_from_app_and_project():
    with tempfile.TemporaryDirectory() as root:
        _write(root, "roles/marketing.md", "---\ntype: role\n---\n# marketing\n")
        _write(root, "roles/marketing/widget/marketing-widget.md", "---\ntype: role\n---\n# marketing widget\n")
        _write(root, "wiki/apps/widget-app.md", "---\ntype: app\n---\n# widget\n")
        _write(root, "wiki/projects/solo-project.md", "---\ntype: project\nstatus: active\n---\n# solo\n")
        g = _guard_module(root)
        c = g.first_session_context("widget-marketing")  # a role session
        assert "the role page in roles/ (§ Start Prompt)" in c
        assert "the opening skill supplies the role line" in c
        assert "supplies the role sentence" not in c
        for name, opener in (("widget", "/start-agent widget"), ("solo-project", "/project-open solo-project")):
            c = g.first_session_context(name)  # an app and a project
            assert opener in c
            assert ("follow CLAUDE.md; the opening skill supplies the role sentence. "
                    "Its first close writes the handoff.") in c
            assert "role page" not in c


def test_wiki_agent_and_resume_get_no_handoff():
    with tempfile.TemporaryDirectory() as h:
        _write(setup(h), "wiki/handoffs/reading-list-handoff.md", HANDOFF)
        assert "PROJECT UNKNOWN" not in _ctx(h, session_title="wiki-agent")
        assert "Handoff for project" not in _ctx(h, session_title="wiki-agent")
        c = _ctx(h, session_title="reading-list", source="resume")
        assert "Handoff for project" not in c and "PROJECT UNKNOWN" not in c


def test_state_update_waits_for_the_lock():
    with tempfile.TemporaryDirectory() as h:
        start(h)
        lock = open(Path(h) / STATE_REL / "s1.json.lock", "a")
        fcntl.flock(lock, fcntl.LOCK_EX)
        proc = subprocess.Popen([sys.executable, str(guard(h))], stdin=subprocess.PIPE, text=True,
                                stdout=subprocess.PIPE, env=env_for(h))
        proc.stdin.write(json.dumps(fill(h, post("Skill", skill="project-open"))))
        proc.stdin.close()
        time.sleep(1.0)
        assert proc.poll() is None and state(h)["opened"] is False
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
        proc.wait(timeout=10)
        assert state(h)["opened"] is True


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_state_is_replaced_atomically():
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg")
    with tempfile.TemporaryDirectory() as h:
        mod.STATE_DIR = Path(h)
        target = Path(h) / "s.json"
        target.write_text("{}")
        ino = target.stat().st_ino
        mod.write_state(target, {"a": True})
        assert json.loads(target.read_text()) == {"a": True}
        assert target.stat().st_ino != ino  # a new file replaced it, not an in-place truncate
        assert [f.name for f in Path(h).iterdir()] == ["s.json"]  # no temp file left behind


def test_concurrent_updates_lose_nothing():
    with tempfile.TemporaryDirectory() as h, tempfile.TemporaryDirectory() as r:
        fp, _, _ = _page(r)
        start(h)
        evs = [post("Read", file_path=fp), post("Skill", skill="project-open"),
               post("Read", file_path=WA)] * 4
        procs = []
        for x in evs:
            q = subprocess.Popen([sys.executable, str(guard(h))], stdin=subprocess.PIPE, text=True, env=env_for(h))
            q.stdin.write(json.dumps(fill(h, x)))
            q.stdin.close()
            procs.append(q)
        for q in procs:
            q.wait(timeout=30)
        assert state(h) == {"read_start_prompt": True, "opened": True, "wiki_agent": True}


def _guard_module(root):
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg_under_test")
    mod.WIKI_ROOT = str(root)
    return mod


def test_handoff_read_from_the_checkout_and_listed():
    # A temp dir with no git remote: fetch and show fail, so the checkout copy is read.
    with tempfile.TemporaryDirectory() as root:
        new = Path(root, "wiki/handoffs")
        new.mkdir(parents=True)
        (new / "alpha-handoff.md").write_text("alpha")
        (new / "beta-handoff.md").write_text("beta")
        (new / "wiki-agent-handoff.md").write_text("agent")
        g = _guard_module(root)
        assert g.read_handoff("alpha") == "alpha"
        assert g.read_handoff("gamma") is None
        assert g.project_handoffs() == ["alpha", "beta"]


def main():
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print("FAIL", name, repr(exc))
    return 1 if failed else 0


def git_repo(path):
    """A small repo at path with one commit on main and a branch session/x one commit ahead, dirty."""
    g = lambda *a: subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True, check=True)
    path.mkdir(parents=True, exist_ok=True)
    g("init", "-q", "-b", "main")
    g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    g("checkout", "-q", "-b", "session/x")
    g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "work")
    (path / "f.txt").write_text("x")
    return path


def test_pre_compact_saves_state_and_prints_instructions():
    with tempfile.TemporaryDirectory() as h:
        repo = git_repo(Path(h) / "work")
        rc, out, err = run(h, ev("PreCompact", cwd=str(repo), trigger="auto", session_title="reading-list"))
        assert rc == 0, err
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        assert snap["trigger"] == "auto" and snap["session"] == "reading-list" and snap["cwd"] == str(repo)
        assert snap["branch"] == "session/x" and snap["dirty"] == ["f.txt"]
        assert "session/x" in " ".join(snap["worktrees"])
        for word in ("session name", "owner", "background", "unpushed", "next action"):
            assert word in out, word
        assert not out.lstrip().startswith("{")   # plain text: exit-0 stdout becomes the summary instructions


def test_pre_compact_outside_a_repo_and_without_a_name_still_saves():
    with tempfile.TemporaryDirectory() as h:
        rc, out, _ = run(h, ev("PreCompact", cwd=h, trigger="manual"))
        assert rc == 0 and "session name" in out
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        assert snap["branch"] is None and snap["dirty"] is None and snap["session"] is None   # not a repo: unknown


def test_pre_compact_never_blocks():
    with tempfile.TemporaryDirectory() as h:
        assert run(h, "not json")[0] == 0
        assert run(h, ev("PreCompact", sid="../x", cwd=h))[0] == 0
        assert not (Path(h) / STATE_REL / "../x-precompact.json").exists()


def test_compact_start_points_at_the_saved_state():
    with tempfile.TemporaryDirectory() as h:
        repo = git_repo(Path(h) / "work")
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        rc, out, _ = run(h, ev("SessionStart", source="compact", cwd=str(repo)))
        ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        assert "s1-precompact.json" in ctx and "session/x" in ctx and "f.txt" in ctx
        rc, out, _ = run(h, ev("SessionStart", source="startup"))
        assert "precompact" not in json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_compact_start_without_saved_state_says_nothing_about_it():
    with tempfile.TemporaryDirectory() as h:
        rc, out, _ = run(h, ev("SessionStart", source="compact"))
        assert "precompact" not in json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_pre_compact_counts_commits_of_a_branch_without_upstream():
    with tempfile.TemporaryDirectory() as h:
        repo = git_repo(Path(h) / "work")
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        assert len(snap["unpushed"]) == 2   # no remote at all: both commits exist nowhere else
        rc, out, _ = run(h, ev("SessionStart", source="compact", cwd=str(repo)))
        assert "2 unpushed commit(s)" in json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_failed_git_query_is_unknown_not_clean():
    with tempfile.TemporaryDirectory() as h:
        run(h, ev("PreCompact", cwd=str(Path(h) / "missing"), trigger="auto"))
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        assert snap["dirty"] is None and snap["unpushed"] is None
        rc, out, _ = run(h, ev("SessionStart", source="compact"))
        ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        assert "uncommitted: unknown" in ctx and "unpushed: unknown" in ctx


def test_the_snapshot_stays_readable_and_an_old_one_is_ignored():
    with tempfile.TemporaryDirectory() as h:
        repo = git_repo(Path(h) / "work")
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        snapfile = Path(h) / STATE_REL / "s1-precompact.json"
        rc, out, _ = run(h, ev("SessionStart", source="compact", cwd=str(repo)))
        assert str(snapfile) in out and snapfile.exists()   # the session can still read the file it is pointed at
        snapfile.write_text(json.dumps({"ts": "old", "at": time.time() - 3600, "branch": "A", "dirty": [], "unpushed": []}))
        rc, out, _ = run(h, ev("SessionStart", source="compact", cwd=str(repo)))
        assert "branch A" not in out and "Compacted." not in out


def test_pre_compact_replaces_an_old_snapshot_before_saving():
    with tempfile.TemporaryDirectory() as h:
        d = Path(h) / STATE_REL
        d.mkdir(parents=True)
        (d / "s1-precompact.json").write_text(json.dumps({"at": time.time(), "branch": "A"}))
        run(h, ev("PreCompact", cwd=str(Path(h) / "missing"), trigger="auto"))
        assert json.loads((d / "s1-precompact.json").read_text())["branch"] is None


def test_unpushed_without_upstream_counts_only_commits_on_no_remote():
    with tempfile.TemporaryDirectory() as h:
        repo = git_repo(Path(h) / "work")
        bare = Path(h) / "bare.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True)
        g("remote", "add", "origin", str(bare))
        g("push", "-q", "origin", "main")   # main is on the remote; session/x has one commit beyond it, no upstream
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        assert len(snap["unpushed"]) == 1
        g("push", "-q", "-u", "origin", "session/x")
        g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "more")
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        g("push", "-q", "origin", "HEAD:other")   # "more" is now on a remote, but not on the upstream
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        snap = json.loads((Path(h) / STATE_REL / "s1-precompact.json").read_text())
        assert len(snap["unpushed"]) == 1   # with an upstream: @{upstream}..HEAD, not --not --remotes


def test_a_long_handoff_leaves_room_for_the_compact_line_and_the_name_check():
    import contextlib
    import io
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg_compact")
    with tempfile.TemporaryDirectory() as h:
        mod.STATE_DIR = Path(h)
        mod.read_handoff = lambda name: "x" * 20000
        (Path(h) / "s1-precompact.json").write_text(json.dumps(
            {"ts": "t", "at": time.time(), "branch": "b", "dirty": ["d" * 120] * 10, "unpushed": []}))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.on_session_start({"session_id": "s1", "cwd": str(SCRIPTS.parent), "source": "compact", "session_title": "reading-list"})
        ctx = json.loads(buf.getvalue())["hookSpecificOutput"]["additionalContext"]
        assert len(ctx) <= 10000, len(ctx)
        assert "Compacted." in ctx
        assert ctx.rstrip().endswith("(a /clear or /rename can leave a stale name).")


def test_a_second_compact_start_without_a_new_save_says_nothing():
    with tempfile.TemporaryDirectory() as h:
        repo = git_repo(Path(h) / "work")
        run(h, ev("PreCompact", cwd=str(repo), trigger="auto"))
        rc, out, _ = run(h, ev("SessionStart", source="compact", cwd=str(repo)))
        assert "Compacted." in out
        rc, out, _ = run(h, ev("SessionStart", source="compact", cwd=str(repo)))
        assert "Compacted." not in out   # that snapshot belonged to the compaction before


def test_a_failed_save_leaves_no_old_snapshot():
    import contextlib
    import io
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg_compact")
    with tempfile.TemporaryDirectory() as h:
        mod.STATE_DIR = Path(h)
        snapfile = Path(h) / "s1-precompact.json"
        snapfile.write_text(json.dumps({"at": time.time(), "branch": "A"}))
        def boom(*a, **k):
            raise OSError("disk full")
        mod.write_state = boom
        with contextlib.redirect_stdout(io.StringIO()):
            assert mod.on_pre_compact({"session_id": "s1", "cwd": "", "trigger": "auto"}) == 0
        assert not snapfile.exists()


def test_pre_compact_prints_before_any_git_call():
    import contextlib
    import io
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg_compact")
    with tempfile.TemporaryDirectory() as h:
        mod.STATE_DIR = Path(h)
        buf = io.StringIO()
        seen = []
        mod._git = lambda cwd, *a: seen.append(buf.getvalue()) or None
        with contextlib.redirect_stdout(buf):
            mod.on_pre_compact({"session_id": "s1", "cwd": h, "trigger": "auto"})
        assert seen and all(mod.COMPACT_KEEP in printed for printed in seen)


def test_the_budget_counts_bytes_so_a_non_ascii_handoff_keeps_its_verify_line():
    import contextlib
    import io
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg_compact")
    with tempfile.TemporaryDirectory() as h:
        mod.STATE_DIR = Path(h)
        mod.read_handoff = lambda name: "\u00e4\u20ac" * 10000
        (Path(h) / "s1-precompact.json").write_text(json.dumps(
            {"ts": "t", "at": time.time(), "branch": "b", "dirty": ["d" * 120] * 10, "unpushed": []}))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.on_session_start({"session_id": "s1", "cwd": str(SCRIPTS.parent), "source": "compact", "session_title": "reading-list"})
        ctx = json.loads(buf.getvalue())["hookSpecificOutput"]["additionalContext"]
        assert len(ctx.encode()) <= 10000, len(ctx.encode())
        assert "Compacted." in ctx and ctx.rstrip().endswith("(a /clear or /rename can leave a stale name).")


def test_pre_compact_is_registered():
    assert "on_pre_compact" in _load(SCRIPTS / "session-start-guard.py", "ssg_compact").HANDLERS["PreCompact"].__name__


def test_the_snapshot_is_marked_served_only_after_the_output_is_written():
    import contextlib
    import io
    mod = _load(SCRIPTS / "session-start-guard.py", "ssg_compact")
    with tempfile.TemporaryDirectory() as h:
        mod.STATE_DIR = Path(h)
        snapfile = Path(h) / "s1-precompact.json"
        snapfile.write_text(json.dumps({"ts": "t", "at": time.time(), "branch": "b", "dirty": [], "unpushed": []}))
        def killed(name):
            raise SystemExit(1)   # the hook stopped after compact_context, before printing
        mod.read_handoff = killed
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                mod.on_session_start({"session_id": "s1", "cwd": str(SCRIPTS.parent), "source": "compact", "session_title": "reading-list"})
            except SystemExit:
                pass
        assert "served" not in json.loads(snapfile.read_text())
        mod.read_handoff = lambda name: None
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            mod.on_session_start({"session_id": "s1", "cwd": str(SCRIPTS.parent), "source": "compact", "session_title": "reading-list"})
        assert "Compacted." in buf.getvalue() and json.loads(snapfile.read_text())["served"] is True


if __name__ == "__main__":
    sys.exit(main())
