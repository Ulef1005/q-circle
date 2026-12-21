"""Tests for clearance.py (pytest; also runnable as `python3 scripts/test_clearance.py`)."""
import importlib.util
import subprocess
import sys
import tempfile
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("cl", Path(__file__).with_name("clearance.py"))
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)

SC = ["wiki/handoffs/x-handoff.md", "roles/product/x/**", "wiki/log/skill-usage.jsonl", "wiki/handoffs/history/x-*"]
ROSTER = """
[[session]]
name = "reading-list"
scope = ["wiki/apps/reading-list-app.md", "wiki/handoffs/reading-list-handoff.md"]

[[session]]
name = "my-app"
scope = ["wiki/handoffs/my-app-handoff.md"]
"""


def test_scope_exact_and_globs():
    assert cl.outside_scope(["wiki/handoffs/x-handoff.md"], SC) == []
    assert cl.outside_scope(["roles/product/x/a/b.md"], SC) == []
    assert cl.outside_scope(["wiki/handoffs/history/x-a/b.md"], SC) == ["wiki/handoffs/history/x-a/b.md"]
    assert cl.outside_scope(["wiki/handoffs/y-handoff.md", "CLAUDE.md"], SC) == ["CLAUDE.md", "wiki/handoffs/y-handoff.md"]
    assert cl.outside_scope(["wiki/handoffs/x-handoff.md.bak"], SC) != []
    assert cl.outside_scope(["roles/product/x/café.md"], SC) == []   # non-ASCII names match (git diff -z)


def test_roster_parses_and_comes_from_origin():
    r = cl.parse_roster(ROSTER)
    assert "reading-list" in r and "my-app" in r
    assert cl.load_roster_origin(lambda *a: (1, "fatal")) is None          # unreadable: fail closed
    assert cl.load_roster_origin(lambda *a: (0, "not toml [[")) is None
    assert "reading-list" in cl.load_roster_origin(lambda *a: (0, ROSTER))


def test_lock_is_exclusive_and_expires():
    st = Path(tempfile.mkdtemp())
    assert cl.acquire("k", "a", state=st) is None
    assert cl.acquire("k", "b", state=st) == "a"            # second asker is told who holds it
    assert cl.acquire("k", "a", state=st) == "a"            # a second run of the same session is told it is held
    assert cl.acquire("k", "a", state=st, reentrant=True) is None   # check-deploy asked again is fine
    assert cl.acquire("k", "b", now=time.time() + cl.LOCK_TTL + 5, state=st) is None   # stale lock replaced
    assert cl.release("k", "a", state=st) is False          # no longer a's
    assert cl.release("k", "b", state=st) is True
    assert cl.release("k", "b", state=st) is False          # nothing left to release


def test_half_written_lock_blocks_until_old():
    st = Path(tempfile.mkdtemp())
    cl.lock_path("k", st).write_text("{")                   # truncated file
    assert cl.acquire("k", "a", state=st) == "someone"


def test_release_reports_a_mismatch():
    st = Path(tempfile.mkdtemp())
    cl.acquire("deploy-o_r", "a", state=st)
    assert cl.release("o/r", "a", state=st) is False        # wrong key does not "release"


FULL = "a" * 40


def api(routes):
    def f(path):
        for k, v in routes.items():
            if path.startswith(k):
                return v
        raise RuntimeError("no route " + path)
    return f


def routes(head=FULL, merged=True, runs=None):
    return {
        f"repos/{R}/commits/main": {"sha": head},
        f"repos/{R}/commits/{FULL}/pulls": [{"merged_at": "2026-01-01T00:00:00Z" if merged else None}],
        f"repos/{R}/commits/{FULL[:8]}": {"sha": FULL},
        f"repos/{R}/actions/workflows/check.yml/runs": {"workflow_runs": runs if runs is not None else [{"run_number": 1, "status": "completed", "conclusion": "success"}]},
    }


R = "your-name/reading-list"
DEPLOYS = {R: "scripts/test-deploy.sh"}


def verdict(**kw):
    return cl.deploy_verdict(R, FULL[:8], api(routes(**kw)), scripts=DEPLOYS)


def test_deploy_clear_when_head_merged_and_push_run_green():
    assert verdict()[0] is True


def test_deploy_waits_on_each_failure():
    ok, why = verdict(head="b" * 40); assert not ok and "not the head" in why
    ok, why = verdict(merged=False); assert not ok and "merged pull request" in why
    ok, why = verdict(runs=[{"run_number": 1, "status": "completed", "conclusion": "failure"}]); assert not ok and "PR run is not enough" in why
    ok, why = verdict(runs=[{"run_number": 1, "status": "in_progress", "conclusion": None}]); assert not ok and "in_progress" in why
    assert verdict(runs=[])[0] is False


def test_latest_run_counts():
    assert verdict(runs=[{"run_number": 1, "status": "completed", "conclusion": "failure"}, {"run_number": 2, "status": "completed", "conclusion": "success"}])[0]


def test_run_query_filters_branch_main():
    seen = []

    def spy(path):
        seen.append(path)
        return api(routes())(path)
    cl.deploy_verdict(R, FULL[:8], spy, scripts=DEPLOYS)
    assert any("event=push&branch=main" in p for p in seen)


def test_bad_input_and_unknown_repo_refused():
    assert not cl.deploy_verdict("o; rm", "xyz", api(routes()))[0]
    ok, why = cl.deploy_verdict("someone/else", FULL[:8], api(routes()))
    assert not ok and "has no test_deploy in repo-registry.toml" in why


def test_every_repo_waits_without_a_test_deploy():
    ok, why = cl.deploy_verdict(R, FULL[:8], api(routes()), scripts={})
    assert not ok and why == f"{R} has no test_deploy in repo-registry.toml"


def test_deploy_scripts_come_from_the_registry():
    d = Path(tempfile.mkdtemp())
    reg = d / "repo-registry.toml"
    reg.write_text('[[managed]]\nname = "reading-list"\ntest_deploy = "scripts/test-deploy.sh"\n\n'
                   '[[managed]]\nname = "my-app"\n')
    old = cl.loopconfig.GITHUB_OWNER
    cl.loopconfig.GITHUB_OWNER = "your-name"
    try:
        assert cl.load_deploy_scripts(reg) == {"your-name/reading-list": "scripts/test-deploy.sh"}
        assert cl.load_deploy_scripts(d / "missing.toml") == {}
        reg.write_text("not toml [[")
        assert cl.load_deploy_scripts(reg) == {}
    finally:
        cl.loopconfig.GITHUB_OWNER = old


def test_session_worktree_accepts_the_arguments_clearance_passes():
    """session-worktree.py takes the session as its only positional; clearance passes exactly that."""
    sw = Path(cl.ROOT / "scripts" / "session-worktree.py")
    if not sw.exists():
        import pytest
        pytest.skip("scripts/session-worktree.py is not in this checkout")
    # `--repo no-such-repo-xyz` makes it stop at the registry lookup: with the default repo it would take the real
    # session-worktree lock, and this test runs inside the gate that a consolidation holds that lock for (deadlock).
    r = subprocess.run([sys.executable, str(sw), "consolidate", "no-such-session-xyz", "--repo", "no-such-repo-xyz", "--dry-run"],
                       capture_output=True, text=True, timeout=30)
    assert "unrecognized arguments" not in r.stderr and r.returncode != 2, r.stderr


def test_scope_check_reads_every_commit_not_the_net_diff(monkeypatch=None):
    """A commit that touches an out-of-scope file and a later one that reverts it: the net diff is clean, the log is not."""
    roster = {"s": {"scope": ["wiki/ok/**"]}}
    calls = {}

    def fake_git(*a, **k):
        if a[0] == "fetch": return 0, ""
        if a[0] == "rev-parse": return 0, "tip1"
        if a[0] == "log": return 0, "wiki/ok/a.md\0\0CLAUDE.md\0wiki/ok/a.md\0"
        return 1, "unexpected " + " ".join(a)
    old_git, old_roster = cl.git_out, cl.load_roster_origin
    cl.git_out, cl.load_roster_origin = fake_git, lambda run=None: roster
    try:
        ok, why, tip, n = cl.scope_check("s")
        assert not ok and "CLAUDE.md" in why and tip == "tip1"
    finally:
        cl.git_out, cl.load_roster_origin = old_git, old_roster


def test_scope_check_clear_and_empty():
    roster = {"s": {"scope": ["wiki/ok/**"]}}
    state = {"log": "wiki/ok/a.md\0wiki/ok/b/c.md\0"}

    def fake_git(*a, **k):
        if a[0] == "fetch": return 0, ""
        if a[0] == "rev-parse": return 0, "tip1"
        if a[0] == "log": return 0, state["log"]
        return 1, ""
    old_git, old_roster = cl.git_out, cl.load_roster_origin
    cl.git_out, cl.load_roster_origin = fake_git, lambda run=None: roster
    try:
        ok, why, tip, n = cl.scope_check("s")
        assert ok and n == 2
        state["log"] = ""
        ok, why, tip, n = cl.scope_check("s")
        assert ok and n == 0 and "nothing" in why
        assert cl.scope_check("unknown")[0] is False
    finally:
        cl.git_out, cl.load_roster_origin = old_git, old_roster


def test_lock_serialises_concurrent_askers():
    import threading
    st = Path(tempfile.mkdtemp())
    results = []

    def ask(who):
        results.append((who, cl.acquire("race", who, state=st)))
    ts = [threading.Thread(target=ask, args=(f"s{i}",)) for i in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sum(1 for _, r in results if r is None) == 1   # exactly one winner


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
