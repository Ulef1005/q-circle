#!/usr/bin/env python3
"""Tests for git-output-hint.py: python3 -m pytest scripts/test_git_output_hint.py. No network, no git."""
import json, os, subprocess, sys
from pathlib import Path

HOOK = Path(__file__).resolve().parent / "git-output-hint.py"
BIG = "x" * 7000


def run(tmp_path, cmd, out=BIG, sid="s1", tool="Bash", raw=None):
    env = dict(os.environ, HOME=str(tmp_path))
    data = raw if raw is not None else json.dumps({"session_id": sid, "tool_name": tool, "tool_input": {"command": cmd},
                                                   "tool_response": {"stdout": out, "stderr": ""}})
    r = subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, text=True, env=env)
    assert r.returncode == 0 and r.stderr == ""
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else None


def test_large_git_show_gets_the_stat_hint(tmp_path):
    hint = run(tmp_path, "git -C /repo show abc123")
    assert hint.startswith("Output-size hint (shown once)") and "git show --stat" in hint


def test_each_kind_once_per_session(tmp_path):
    assert run(tmp_path, "git diff HEAD~1") is not None
    assert run(tmp_path, "git diff HEAD~2") is None              # same kind, same session
    assert run(tmp_path, "git log -n 300") is not None           # another kind
    assert run(tmp_path, "git diff HEAD~1", sid="s2") is not None  # another session


def test_small_output_stays_quiet(tmp_path):
    assert run(tmp_path, "git show abc", out="x" * 100) is None


def test_narrow_forms_stay_quiet(tmp_path):
    for cmd in ["git show --stat abc", "git show abc:path/f.py", "git diff --stat", "git diff --name-only main...",
                "git log --oneline -n 400", "gh issue view 5 --json title,body", "gh api repos/o/r/issues --jq '.[].title'",
                "gh pr diff 7 --name-only"]:
        assert run(tmp_path, cmd) is None, cmd


def test_gh_forms_hint(tmp_path):
    assert "--json title,body" in run(tmp_path, "python3 scripts/gh-bot.py --repo o/r -- issue view 51")
    assert "--jq" in run(tmp_path, "gh api repos/o/r/pulls/3/comments")
    assert "--name-only" in run(tmp_path, "gh pr diff 12")


def test_chain_scripts_and_other_tools_are_skipped(tmp_path):
    assert run(tmp_path, "python3 ~/code/my-loop/scripts/reviewer-chain.py --author claude . staged && git show HEAD") is None
    assert run(tmp_path, "git diff -- scripts/coder-chain.py") is not None    # names a chain script, does not run one
    assert run(tmp_path, "git show abc", tool="Read") is None
    assert run(tmp_path, "pytest -q") is None


def test_options_before_the_verb_and_rest_of_command(tmp_path):
    assert run(tmp_path, "git --no-pager diff HEAD~1") is not None
    assert run(tmp_path, "git -c core.pager=cat show HEAD") is not None
    assert run(tmp_path, "git diff && git diff --stat", sid="s8") is not None          # the --stat belongs to the second command
    assert run(tmp_path, "git show HEAD | grep 'a:b'", sid="s9") is not None


def test_plumbing_and_mentions_stay_quiet(tmp_path):
    for cmd in ["git show-ref", "git show-branch", "git diff-tree -r HEAD", 'grep -rn "git show" scripts/',
                'grep -n "gh api" docs/api.md']:
        assert run(tmp_path, cmd) is None, cmd
    assert "--oneline" in run(tmp_path, 'git log --grep="git show"')


def test_stderr_counts_and_odd_state_recovers(tmp_path):
    data = json.dumps({"session_id": "e", "tool_name": "Bash", "tool_input": {"command": "git show x"},
                       "tool_response": {"stdout": "", "stderr": BIG}})
    assert run(tmp_path, "", raw=data) is not None
    state = tmp_path / ".cache" / "claude-git-hint"
    (state / "n.json").write_text("null")
    assert run(tmp_path, "git show x", sid="n") is not None
    assert run(tmp_path, "git show x", sid="../x/y") is not None
    assert {p.name for p in state.iterdir()} == {"e.json", "n.json", "xy.json"}


def test_bad_input_fails_open(tmp_path):
    assert run(tmp_path, "", raw="not json") is None
    assert run(tmp_path, "git show abc", sid="") is None
    assert run(tmp_path, "", raw=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git show x"},
                                             "tool_response": "y" * 7000, "session_id": "s"})) is not None
