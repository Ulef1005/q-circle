"""Tests for handoff.py state_block with a fake command runner (pytest; also runnable directly)."""
import importlib.util
import sys
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("ho", Path(__file__).with_name("handoff.py"))
ho = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ho)


def world(fail=()):
    d = Path(tempfile.mkdtemp()).resolve()
    paths = {n: d / n for n in ("main", "a", "b", "c", "det", "gone")}
    for n, p in paths.items():
        if n != "gone":
            p.mkdir()
    wt = "\n\n".join([
        f"worktree {paths['main']}\nbranch refs/heads/main",
        f"worktree {paths['a']}\nbranch refs/heads/u/a",
        f"worktree {paths['b']}\nbranch refs/heads/u/b",
        f"worktree {paths['c']}\nbranch refs/heads/u/c",
        f"worktree {paths['det']}\ndetached",
        f"worktree {paths['gone']}\nbranch refs/heads/u/gone",
    ])

    def run(args, cwd=None):
        a = " ".join(str(x) for x in args)
        for f in fail:
            if f in a:
                return 1, ""
        if "fetch" in a: return 0, ""
        if "rev-parse --short origin/main" in a: return 0, "abc1234"
        if "origin/main..session/" in a: return 0, "2"
        if "commits/main" in a: return 0, "deadbeef"
        if "pr list" in a: return 0, "#1 One\n#2 Two (draft)"
        if "milestones" in a: return 0, "U 3/1\nN 2/0"
        if "worktree list" in a: return 0, wt
        if "u/a@{u}" in a: return 0, "1"
        if "u/b@{u}" in a: return 0, "0"
        if "u/c@{u}" in a: return 1, ""
        if "origin/main..u/c" in a: return 0, "4"
        if "status --short" in a:
            return 0, " M x" if str(cwd) in (str(paths["c"]), str(paths["det"]), str(paths["main"])) else ""
        return 1, ""
    return run, str(d / "main")


def block(**kw):
    run, co = world(**kw)
    return ho.state_block("s", run=run, roster={"s": {"github": "o/r", "checkout": co}})


def test_markers_and_main_facts():
    out = block()
    assert out.startswith(ho.STATE_BEGIN) and out.endswith(ho.STATE_END)
    assert "`abc1234`" in out and "session/s" in out and "2 commit(s)" in out
    assert "`deadbeef`" in out and "#2 Two (draft)" in out and "U 3/1, N 2/0" in out


def test_unpushed_and_dirty_worktrees():
    out = block()
    assert "`u/a` (1 unpushed)" in out
    assert "u/b" not in out                                   # pushed and clean
    assert "`u/c` (not pushed, 4 ahead of main, dirty)" in out
    assert "detached HEAD, dirty" in out                      # a detached worktree is not skipped
    assert "`main` (dirty)" in out                            # nor a dirty main
    assert "u/gone" not in out                                # a worktree whose folder is gone does not crash


def test_failures_show_as_unavailable_not_none():
    out = block(fail=("pr list", "commits/main", "milestones"))
    assert "Open PRs:** unavailable" in out and "main:** unavailable" in out and "Milestones (open/closed):** unavailable" in out
    assert "Open PRs:** none" not in out


def test_missing_checkout_is_reported():
    run, _ = world()
    out = ho.state_block("s", run=run, roster={"s": {"checkout": "/nonexistent/path"}})
    assert "unavailable (/nonexistent/path cannot be read)" in out


def test_session_without_roster_entry_still_gets_the_wiki_facts():
    run, _ = world()
    out = ho.state_block("none", run=run, roster={})
    assert "`abc1234`" in out and "Open PRs" not in out


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))


def test_a_relative_checkout_is_under_the_workspace_folder():
    assert ho.checkout_dir("reading-list") == str(ho.loopconfig.WORKSPACE / "reading-list")
    assert ho.checkout_dir("/srv/x") == "/srv/x"
    assert ho.checkout_dir("~/x") == str(Path.home() / "x")
