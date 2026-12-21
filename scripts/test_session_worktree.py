#!/usr/bin/env python3
"""Acceptance tests for session-worktree.py.

    python3 scripts/test_session_worktree.py           # everything in a throwaway temp directory
    python3 scripts/test_session_worktree.py --keep    # keep the temp directory for inspection

Builds a canonical clone with a local bare repo as origin, a temp registry whose checks command is a stub
(`sh scripts/check.sh`) and a temp worktrees folder (Q_CIRCLE_WORKTREES). A .gitattributes with the union
merge for the append-only wiki/log/log.md is written in. Tests run in order
and build on each other's state.
"""
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = Path(os.environ.get("SESSION_TEST_WS") or tempfile.mkdtemp(prefix="session-wt-test-")).resolve()
PASS, FAIL = [], []
IDENT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
         "GIT_CONFIG_NOSYSTEM": "1"}
ENV = {"Q_CIRCLE_CONFIG": str(WS / "none.toml"), "REPO_REGISTRY": str(WS / "registry.toml"), "Q_CIRCLE_WORKTREES": str(WS / "_worktrees"),
       "GATE_ENV_OUT": str(WS / "gate-env.txt"), **IDENT}
REPO = WS / "demo"
PAGE = "wiki/page.md"
LOG = "wiki/log/log.md"


def sh(*cmd, cwd=None, env=None, check=True):
    p = subprocess.run(list(map(str, cmd)), cwd=cwd, env={**os.environ, **IDENT, **(env or {})},
                       capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"{cmd} -> {p.returncode}: {p.stderr or p.stdout}")
    return p


def g(cwd, *a, **kw):
    # A bare repo is named with --git-dir: with safe.bareRepository=explicit git refuses to find it from the folder.
    if str(cwd).endswith(".git"):
        a = ("--git-dir", cwd, *a)
    return sh("git", *a, cwd=cwd, **kw)


def head(ref, cwd=REPO):
    return g(cwd, "rev-parse", ref).stdout.strip()


def sw(*a, cwd=None):
    return sh(sys.executable, HERE / "session-worktree.py", *a, cwd=cwd, env=ENV, check=False)


def wt(name):
    return WS / "_worktrees" / f"session--demo--{name}"


def meta(name):
    return WS / "_worktrees" / ".meta" / f"session--demo--{name}.json"


def page(lines):
    return "".join(f"{l}\n" for l in lines)


BASE_PAGE = [f"line {i}" for i in range(1, 11)]


def setup():
    (WS / "remote.git").mkdir(parents=True)
    sh("git", "init", "-q", "--bare", "-b", "main", WS / "remote.git")
    sh("git", "clone", "-q", WS / "remote.git", REPO)
    g(REPO, "checkout", "-q", "-b", "main")
    (REPO / "wiki" / "log").mkdir(parents=True)
    (REPO / "scripts").mkdir()
    (REPO / PAGE).write_text(page(BASE_PAGE))
    (REPO / LOG).write_text("# Log\n\n## [2030-10-01] create | first\nseed entry\n")
    (REPO / "wiki" / "other.md").write_text("other\n")
    (REPO / "wiki" / "two.md").write_text("a\n")
    (REPO / "wiki" / "three.md").write_text("x\n")
    # Stub gate: records APP_VENV, fails while wiki/FAIL exists, and simulates a
    # session that commits (wiki/COMMIT_IN_GATE) or edits (wiki/EDIT_IN_GATE) in its worktree during the gate.
    (REPO / "scripts" / "check.sh").write_text(textwrap.dedent("""\
        [ -z "$GATE_ENV_OUT" ] || echo "${APP_VENV:-unset}" > "$GATE_ENV_OUT"
        if [ -e wiki/COMMIT_IN_GATE ]; then
          echo late > wiki/late.md; git add wiki/late.md; git commit -q -m 'late commit' -- wiki/late.md
          echo 'lint: 1 error'; exit 1
        fi
        if [ -e wiki/EDIT_IN_GATE ]; then echo wip > wiki/wip.md; echo 'lint: 1 error'; exit 1; fi
        [ ! -e wiki/FAIL ] || { echo 'lint: 1 error'; exit 1; }
        echo ok
        """))
    (REPO / ".gitattributes").write_text("wiki/log/log.md merge=union\nwiki/log/skill-usage.jsonl merge=union\n")
    g(REPO, "add", "-A")
    g(REPO, "commit", "-q", "-m", "init")
    g(REPO, "push", "-q", "-u", "origin", "main")
    (WS / "registry.toml").write_text(textwrap.dedent(f"""
        [[managed]]
        name = "demo"
        path = "{REPO}"
        remote = "{WS}/remote.git"
        integration = "main"
        live = false
        checks = "sh scripts/check.sh"
    """))


def commit(where, rel, text, msg, append=False):
    f = where / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text((f.read_text() if append and f.exists() else "") + text)
    g(where, "add", "--", rel)
    g(where, "commit", "-q", "-m", msg, "--", rel)
    return head("HEAD", where)


def edit_line(where, n, text, msg):
    lines = (where / PAGE).read_text().splitlines()
    lines[n - 1] = text
    return commit(where, PAGE, page(lines), msg)


TESTS = []


def t(name):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


def out(p):
    return (p.stdout + p.stderr).strip()


# ---------------------------------------------------------------- start
@t("start refuses an invalid name (exit 1) and an unknown repo")
def _():
    p = sw("start", "Bad_Name", "--repo", "demo")
    expect(p.returncode == 1 and "name" in p.stderr, out(p))
    p = sw("start", "ok", "--repo", "nope")
    expect(p.returncode == 1 and "not a managed repo" in p.stderr, out(p))
    p = sw("start")
    expect(p.returncode == 2, "missing name must be a usage error: " + out(p))


@t("start refuses a dirty canonical checkout and leaves nothing behind")
def _():
    (REPO / "scratch.txt").write_text("x")
    p = sw("start", "alpha", "--repo", "demo")
    (REPO / "scratch.txt").unlink()
    expect(p.returncode == 1 and "dirty" in p.stderr, out(p))
    expect(not wt("alpha").exists() and not meta("alpha").exists(), "state left behind")
    expect(g(REPO, "show-ref", "--verify", "refs/heads/session/alpha", check=False).returncode, "branch left behind")


@t("start refuses a canonical checkout on the wrong branch")
def _():
    g(REPO, "checkout", "-q", "-b", "side")
    p = sw("start", "alpha", "--repo", "demo")
    g(REPO, "checkout", "-q", "main")
    g(REPO, "branch", "-q", "-D", "side")
    expect(p.returncode == 1 and "not 'main'" in p.stderr, out(p))


@t("start creates worktree, branch session/<name> and contract metadata off the fetched integration tip")
def _():
    # origin is one commit ahead of the canonical checkout: start must fetch and fast-forward first.
    other = WS / "other-clone"
    sh("git", "clone", "-q", WS / "remote.git", other)
    commit(other, "wiki/remote.md", "remote\n", "remote commit")
    g(other, "push", "-q", "origin", "main")
    for name in ("alpha", "beta"):
        p = sw("start", name, "--repo", "demo")
        expect(p.returncode == 0, out(p))
        expect(wt(name).is_dir(), "no worktree")
        expect(g(wt(name), "branch", "--show-current").stdout.strip() == f"session/{name}", "wrong branch")
        m = json.loads(meta(name).read_text())
        expect(set(m) == {"repo", "name", "base", "created", "kind"}, f"keys {sorted(m)}")
        expect(m["repo"] == "demo" and m["name"] == name and m["kind"] == "session", m)
        expect(m["base"] == head("main") == head("origin/main"), "base is not the fetched integration tip")
        expect(not (WS / "_worktrees" / ".objects").exists(), "a session must not get a private object store")
    expect((REPO / "wiki" / "remote.md").exists(), "canonical not fast-forwarded")


@t("start refuses an existing session name")
def _():
    p = sw("start", "alpha", "--repo", "demo")
    expect(p.returncode == 1 and "already exists" in p.stderr, out(p))


@t("start waits for the per-repo lock held by another process")
def _():
    lock = open(REPO / ".git" / "session-worktree.lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        pr = subprocess.Popen([sys.executable, HERE / "session-worktree.py", "start", "locky", "--repo", "demo"],
                              env={**os.environ, **ENV}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1.5)
        expect(pr.poll() is None, "start did not wait for the lock")
        expect(not wt("locky").exists(), "start acted while the lock was held")
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
    so, se = pr.communicate(timeout=30)
    expect(pr.returncode == 0 and "waiting for the session lock" in se, so + se)
    expect(sw("remove", "locky", "--repo", "demo").returncode == 0, "cleanup failed")


# ---------------------------------------------------------------- overlapping work
@t("two sessions: overlapping edits on one page and different appends to wiki/log/log.md")
def _():
    edit_line(wt("alpha"), 2, "line 2 (alpha)", "alpha edits page")
    commit(wt("alpha"), LOG, "\n## [2030-10-15] create | alpha page\nalpha entry\n", "alpha log", append=True)
    edit_line(wt("beta"), 8, "line 8 (beta)", "beta edits page")
    commit(wt("beta"), LOG, "\n## [2030-10-15] ingest | beta source\nbeta entry\n", "beta log", append=True)


@t("status lists both sessions with ahead/behind, dirty paths and last commit")
def _():
    (wt("beta") / "wiki" / "draft.md").write_text("wip\n")
    p = sw("status", "--repo", "demo")
    (wt("beta") / "wiki" / "draft.md").unlink()
    s = p.stdout
    expect(p.returncode == 0, out(p))
    expect("session--demo--alpha" in s and "session--demo--beta" in s, s)
    expect("2 ahead, 0 behind" in s and "alpha log" in s and "beta log" in s, s)
    expect("wiki/draft.md" in s and "clean" in s, s)
    p = sw("status", "nobody")
    expect(p.returncode == 1 and "no session" in p.stderr, out(p))


@t("consolidate refuses a dirty session worktree")
def _():
    (wt("alpha") / "wiki" / "draft.md").write_text("wip\n")
    p = sw("consolidate", "alpha", "--repo", "demo")
    (wt("alpha") / "wiki" / "draft.md").unlink()
    expect(p.returncode == 1 and "dirty" in p.stderr, out(p))


@t("consolidate --dry-run reports and changes nothing")
def _():
    before = (head("main"), head("session/alpha"), head("main", WS / "remote.git"))
    p = sw("consolidate", "alpha", "--repo", "demo", "--dry-run")
    expect(p.returncode == 0 and "would rebase 2 commit(s)" in p.stdout, out(p))
    expect((head("main"), head("session/alpha"), head("main", WS / "remote.git")) == before, "dry run changed refs")


@t("consolidate alpha: rebased, gated, main fast-forwarded and pushed, session left in place")
def _():
    p = sw("consolidate", "alpha", "--repo", "demo")
    expect(p.returncode == 0 and "consolidated 2 commit(s)" in p.stdout and "gate" in p.stdout, out(p))
    expect(head("main") == head("session/alpha") == head("main", WS / "remote.git"), "main/session/remote differ")
    expect(wt("alpha").is_dir() and meta("alpha").exists(), "session removed")
    expect("line 2 (alpha)" in (REPO / PAGE).read_text(), "alpha edit missing on main")
    expect(not g(REPO, "status", "--porcelain").stdout.strip(), "canonical left dirty")


@t("consolidate after a failed push: the next run pushes, a dry run does not")
def _():
    good = g(REPO, "rev-parse", "main~1").stdout.strip()
    g(WS / "remote.git", "update-ref", "refs/heads/main", good)
    p = sw("consolidate", "alpha", "--repo", "demo", "--dry-run")
    expect(p.returncode == 0 and head("main", WS / "remote.git") == good, out(p))
    p = sw("consolidate", "alpha", "--repo", "demo")
    expect(p.returncode == 0 and "pushed main" in p.stdout and "gate in" in p.stdout, out(p))
    expect(head("main") == head("main", WS / "remote.git"), "not pushed")
    p = sw("consolidate", "alpha", "--repo", "demo")
    expect(p.returncode == 0 and "nothing to consolidate" in p.stdout, out(p))


@t("consolidate beta in turn: overlapping page edits combine, union merge keeps both log appends")
def _():
    old = g(REPO, "rev-list", "main..session/beta").stdout.split()
    p = sw("consolidate", "beta", "--repo", "demo")
    expect(p.returncode == 0 and "consolidated 2 commit(s)" in p.stdout, out(p))
    text = (REPO / PAGE).read_text()
    expect("line 2 (alpha)" in text and "line 8 (beta)" in text, text)
    log = (REPO / LOG).read_text()
    expect("alpha entry" in log and "beta entry" in log and "<<<<<<<" not in log, log)
    expect(log.count("seed entry") == 1, "union duplicated the shared part")
    # The page commit keeps its patch id; the log append does not (its context now includes alpha's entry), which
    # is why the check pairs it through range-diff. Both commits must be on main exactly once.
    cherry = dict(reversed(l.split()) for l in g(REPO, "cherry", "main", old[0]).stdout.splitlines())
    expect(len(old) == 2 and cherry[old[1]] == "-" and cherry[old[0]] == "+", f"patch ids: {cherry}")
    subjects = g(REPO, "log", "--format=%s", "main").stdout.splitlines()
    expect(subjects.count("beta log") == 1 and subjects.count("beta edits page") == 1, subjects)
    expect(head("main") == head("main", WS / "remote.git"), "not pushed")


@t("control: without the union attribute the same log appends conflict")
def _():
    scratch = WS / "control"
    sh("git", "init", "-q", "-b", "main", scratch)
    commit(scratch, "log.md", "# Log\nseed\n", "seed")
    g(scratch, "checkout", "-q", "-b", "a")
    commit(scratch, "log.md", "a entry\n", "a", append=True)
    g(scratch, "checkout", "-q", "main")
    commit(scratch, "log.md", "b entry\n", "b", append=True)
    plain = g(scratch, "merge-tree", "--write-tree", "main", "a", check=False)
    (scratch / ".gitattributes").write_text("log.md merge=union\n")
    commit(scratch, ".gitattributes", "log.md merge=union\n", "attrs")
    union = g(scratch, "merge-tree", "--write-tree", "main", "a", check=False)
    expect(plain.returncode == 1 and union.returncode == 0, f"plain {plain.returncode}, union {union.returncode}")
    attr = g(REPO, "check-attr", "merge", "--", LOG).stdout
    expect(attr.strip().endswith("merge: union"), attr)


@t("a second consolidation with no new commits is a no-op that exits 0")
def _():
    before = head("main")
    p = sw("consolidate", "beta", "--repo", "demo")
    expect(p.returncode == 0 and "nothing to consolidate" in p.stdout, out(p))
    expect(head("main") == before, "main moved")
    p = sw("consolidate", "alpha", "--repo", "demo")  # alpha is behind main now, but has nothing new
    expect(p.returncode == 0 and "nothing to consolidate" in p.stdout, out(p))


# ---------------------------------------------------------------- conflicts
@t("a conflicting edit exits 3, names the path and leaves the session branch untouched")
def _():
    tip = edit_line(wt("alpha"), 8, "line 8 (alpha disagrees)", "alpha conflicting edit")
    main_before = head("main")
    p = sw("consolidate", "alpha", "--repo", "demo")
    expect(p.returncode == 3 and PAGE in p.stderr, out(p))
    expect(head("session/alpha") == tip, "session branch moved")
    expect(g(wt("alpha"), "branch", "--show-current").stdout.strip() == "session/alpha", "worktree left detached")
    expect(not g(wt("alpha"), "status", "--porcelain").stdout.strip(), "session worktree left dirty")
    gd = REPO / ".git" / "worktrees" / "session--demo--alpha"
    expect(not (gd / "rebase-merge").exists() and not (gd / "rebase-apply").exists(), "rebase left in progress")
    expect(head("main") == main_before, "main moved")
    p = sw("consolidate", "alpha", "--repo", "demo", "--dry-run")
    expect(p.returncode == 3 and PAGE in p.stdout, "dry run did not predict the conflict: " + out(p))


@t("sync from inside the session worktree: conflict exits 3 untouched; clean rebase onto main")
def _():
    tip = head("session/alpha")
    p = sw("sync", cwd=wt("alpha") / "wiki")
    expect(p.returncode == 3 and PAGE in p.stderr, out(p))
    expect(head("session/alpha") == tip, "sync moved the branch on conflict")
    g(wt("alpha"), "reset", "-q", "--hard", "HEAD~1")  # alpha drops its conflicting edit
    commit(wt("alpha"), "wiki/alpha2.md", "more\n", "alpha more")
    p = sw("sync", "alpha", "--repo", "demo")
    expect(p.returncode == 0 and "1 commit(s) ahead" in p.stdout, out(p))
    expect(g(REPO, "merge-base", "--is-ancestor", "main", "session/alpha", check=False).returncode == 0, "not on main")


# ---------------------------------------------------------------- patch equivalence
@t("a session commit identical to one already on main: rebase drops it, check passes, consolidation succeeds")
def _():
    # Expected result: the duplicate has a patch-equivalent commit on main, so nothing is lost; it is reported
    # as dropped, exactly one copy of the change lands, and the other commit consolidates normally.
    expect(sw("start", "gamma", "--repo", "demo").returncode == 0, "start gamma")
    commit(REPO, "wiki/other.md", "other\nshared fix\n", "shared fix (main)")
    g(REPO, "push", "-q", "origin", "main")
    commit(wt("gamma"), "wiki/other.md", "other\nshared fix\n", "shared fix (gamma)")
    commit(wt("gamma"), "wiki/gamma.md", "gamma\n", "gamma own")
    p = sw("consolidate", "gamma", "--repo", "demo")
    expect(p.returncode == 0 and "dropped by the rebase" in p.stdout and "shared fix (gamma)" in p.stdout, out(p))
    expect("consolidated 1 commit(s)" in p.stdout, out(p))
    expect((REPO / "wiki" / "other.md").read_text().count("shared fix") == 1, "duplicate content")
    expect(g(REPO, "log", "--format=%s", "-3").stdout.split("\n")[0] == "gamma own", "wrong tip")


@t("the patch-equivalence check catches a commit the rebase dropped without an equivalent (exit 1, restored)")
def _():
    # main changes two.md a->b together with three.md; the session changes only two.md a->b. Rebasing makes the
    # session commit empty and git drops it, but no patch-equivalent commit exists: the check must fail.
    commit(REPO, "wiki/two.md", "b\n", "two and three (main)")
    (REPO / "wiki" / "three.md").write_text("y\n")
    g(REPO, "add", "--", "wiki/three.md")
    g(REPO, "commit", "-q", "--amend", "--no-edit", "--", "wiki/two.md", "wiki/three.md")
    g(REPO, "push", "-q", "origin", "main")
    tip = commit(wt("gamma"), "wiki/two.md", "b\n", "two only (gamma)")
    main_before = head("main")
    p = sw("consolidate", "gamma", "--repo", "demo")
    expect(p.returncode == 1 and "patch-equivalence check FAILED" in p.stderr and "two only" in p.stderr, out(p))
    expect(head("session/gamma") == tip, "session branch not restored")
    expect(head("main") == main_before and head("main", WS / "remote.git") == main_before, "main moved")


@t("a failing gate (the stub check) exits 1, restores the session branch, leaves main alone")
def _():
    g(wt("gamma"), "reset", "-q", "--hard", "HEAD~1")
    tip = commit(wt("gamma"), "wiki/FAIL", "x\n", "breaks lint")
    main_before = head("main")
    p = sw("consolidate", "gamma", "--repo", "demo")
    expect(p.returncode == 1 and "lint: 1 error" in p.stderr, out(p))
    expect(head("session/gamma") == tip and head("main") == main_before, "state changed")


@t("a '!' range-diff pair whose added lines changed is counted as lost (union merge absorbs shared lines)")
def _():
    # The session appends a three-line entry to the log; main meanwhile commits, under the same subject, an entry
    # that shares the first two lines. The union merge factors out the shared lines, so the rebased session commit
    # adds only its last line: same subject, a '!' pair, two added lines no longer in it. The rule flags them,
    # although both lines are still in the final file (main's commit added them): a conservative alarm.
    expect(sw("start", "delta", "--repo", "demo").returncode == 0, "start delta")
    entry = "\n## [2030-10-15] create | shared page\nshared detail\n"
    commit(REPO, LOG, entry + "main only line\n", "log entry", append=True)
    g(REPO, "push", "-q", "origin", "main")
    tip = commit(wt("delta"), LOG, entry + "delta only line\n", "log entry", append=True)
    main_before = head("main")
    p = sw("consolidate", "delta", "--repo", "demo")
    expect(p.returncode == 1 and "patch-equivalence check FAILED" in p.stderr, out(p))
    missing = p.stderr.split("no longer adds or removes", 1)[-1]
    expect("wiki/log/log.md: added ## [2030-10-15] create | shared page" in missing
           and "wiki/log/log.md: added shared detail" in missing and "delta only line" not in missing, out(p))
    expect(head("session/delta") == tip and head("main") == main_before, "state changed")
    p = sw("sync", "delta", "--repo", "demo")
    expect(p.returncode == 1 and "shared detail" in p.stderr and head("session/delta") == tip, out(p))
    g(wt("delta"), "reset", "-q", "--hard", "HEAD~1")


@t("the union-merge log case still passes the tightened rule ('!' pair, only a blank line missing)")
def _():
    # Same shape as the alpha/beta consolidation, run again after the rule change on a fresh pair of sessions.
    for s in ("eps", "zeta"):
        expect(sw("start", s, "--repo", "demo").returncode == 0, f"start {s}")
        commit(wt(s), LOG, f"\n## [2030-10-15] create | {s} page\n{s} entry\n", f"{s} log", append=True)
    for s in ("eps", "zeta"):
        p = sw("consolidate", s, "--repo", "demo")
        expect(p.returncode == 0 and "consolidated 1 commit(s)" in p.stdout, out(p))
    log = (REPO / LOG).read_text()
    expect("eps entry" in log and "zeta entry" in log and "<<<<<<<" not in log, log)


# ---------------------------------------------------------------- review round 2
def main_commit(rel, text, msg):
    sha = commit(REPO, rel, text, msg)
    g(REPO, "push", "-q", "origin", "main")
    return sha


def reset_and_remove(name):
    for f in ("wiki/wip.md",):
        (wt(name) / f).unlink(missing_ok=True)
    g(wt(name), "reset", "-q", "--hard", "main")
    p = sw("remove", name, "--repo", "demo")
    expect(p.returncode == 0, "cleanup: " + out(p))


@t("consolidate refuses a merge that holds a conflict solved by hand, and changes nothing")
def _():
    expect(sw("start", "mu", "--repo", "demo").returncode == 0, "start mu")
    commit(wt("mu"), "wiki/mu.md", "session\n", "mu writes")
    main_commit("wiki/mu.md", "main\n", "main writes the same file")
    expect(g(wt("mu"), "merge", "-q", "main", check=False).returncode != 0, "the merge should conflict")
    (wt("mu") / "wiki/mu.md").write_text("main\nsession, joined by hand\n")
    g(wt("mu"), "add", "wiki/mu.md")
    g(wt("mu"), "commit", "-q", "--no-edit")
    tip, main_before = head("session/mu"), head("main")
    p = sw("consolidate", "mu", "--repo", "demo")
    expect(p.returncode == 1 and "solved by hand" in p.stderr, out(p))
    main_commit("wiki/mu-2.md", "m\n", "main moves (mu)")
    main_before = head("main")
    for args in (("sync", "mu"), ("consolidate", "mu", "--dry-run")):
        p = sw(*args, "--repo", "demo")
        expect(p.returncode == 1 and "solved by hand" in p.stderr, out(p))
    expect(head("session/mu") == tip and head("main") == main_before, "something moved")
    g(wt("mu"), "reset", "-q", "--soft", g(wt("mu"), "merge-base", "HEAD", "main").stdout.strip())   # the way out the message names
    g(wt("mu"), "commit", "-q", "-m", "mu as one commit")
    p = sw("consolidate", "mu", "--repo", "demo")
    expect(p.returncode == 0 and "joined by hand" in (REPO / "wiki/mu.md").read_text(), out(p))
    expect((REPO / "wiki/mu-2.md").exists(), "main's own file was lost")
    reset_and_remove("mu")


@t("a commit made in the session worktree during a failing gate is not reset away (exit 1, manual command)")
def _():
    expect(sw("start", "eta", "--repo", "demo").returncode == 0, "start eta")
    old = commit(wt("eta"), "wiki/COMMIT_IN_GATE", "x\n", "eta triggers a commit in the gate")
    main_commit("wiki/main-eta.md", "m\n", "main moves (eta)")
    main_before = head("main")
    p = sw("consolidate", "eta", "--repo", "demo")
    expect(p.returncode == 1 and "NOT restored" in p.stderr and "late commit" in p.stderr, out(p))
    expect(f"git -C {wt('eta')} reset --hard {old}" in p.stderr, "no manual restore command: " + out(p))
    expect(g(wt("eta"), "log", "-1", "--format=%s").stdout.strip() == "late commit", "the session's commit was reset away")
    expect(g(REPO, "merge-base", "--is-ancestor", "main", "session/eta", check=False).returncode == 0, "not left rebased")
    expect(head("main") == main_before, "main moved")
    reset_and_remove("eta")


@t("an uncommitted edit made during a failing gate is not reset away (exit 1, path named)")
def _():
    expect(sw("start", "theta", "--repo", "demo").returncode == 0, "start theta")
    commit(wt("theta"), "wiki/EDIT_IN_GATE", "x\n", "theta triggers an edit in the gate")
    main_commit("wiki/main-theta.md", "m\n", "main moves (theta)")
    rebased_parent = head("main")
    p = sw("consolidate", "theta", "--repo", "demo")
    expect(p.returncode == 1 and "NOT restored" in p.stderr and "uncommitted paths: wiki/wip.md" in p.stderr, out(p))
    expect((wt("theta") / "wiki" / "wip.md").read_text() == "wip\n", "edit lost")
    expect(head("session/theta~1") == rebased_parent, "branch is not the rebased one")
    reset_and_remove("theta")


@t("removed lines, plain page: the session replaces a line and adds one while main rewrote the region")
def _():
    # Observed and asserted: on a file without the union driver this is an ordinary rebase conflict (exit 3,
    # branch untouched), so the removed-line rule is never reached.
    expect(sw("start", "iota", "--repo", "demo").returncode == 0, "start iota")
    lines = (wt("iota") / PAGE).read_text().splitlines()
    i = lines.index("line 5")
    tip = commit(wt("iota"), PAGE, page(lines[:i] + ["line 5 (iota)", "extra iota"] + lines[i + 1:]), "iota rewrites line 5")
    main_commit(PAGE, page(lines[:i] + ["line 5 (main)"] + lines[i + 1:]), "main rewrites line 5")
    p = sw("consolidate", "iota", "--repo", "demo")
    expect(p.returncode == 3 and PAGE in p.stderr and head("session/iota") == tip, out(p))
    reset_and_remove("iota")


@t("removed lines, union log: a removal the rebase reverted is counted as lost (exit 1, file and line named)")
def _():
    # Session replaces "seed entry" and adds a line; main replaced the same line differently. The union driver
    # keeps both replacements, so the rebased commit removes nothing: the old commit's removal of "seed entry"
    # is missing from its pair. Observed and asserted: exit 1, restored. Conservative: "seed entry" is gone from
    # the final file anyway (main removed it), but the union result also holds both rewrites, which a human
    # should look at.
    expect(sw("start", "kappa", "--repo", "demo").returncode == 0, "start kappa")
    text = (wt("kappa") / LOG).read_text()
    expect(text.count("seed entry\n") == 1, "fixture")
    tip = commit(wt("kappa"), LOG, text.replace("seed entry\n", "seed entry (kappa)\nkappa extra\n"), "kappa rewrites seed")
    main_commit(LOG, text.replace("seed entry\n", "seed entry (main)\n"), "main rewrites seed")
    p = sw("consolidate", "kappa", "--repo", "demo")
    expect(p.returncode == 1 and "wiki/log/log.md: removed seed entry" in p.stderr, out(p))
    expect("restored to" in p.stderr and head("session/kappa") == tip, out(p))
    reset_and_remove("kappa")


@t("a commit whose added lines main already holds (a ledger append pushed by another session) is dropped, not lost")
def _():
    # Two sessions appended the same ledger lines; the second consolidation failed although nothing was lost. The rebase empties the session's harvest commit; its lines are all on main.
    expect(sw("start", "lambda", "--repo", "demo").returncode == 0, "start lambda")
    usage = "wiki/log/skill-usage.jsonl"
    lines = '{"skill": "a", "id": "toolu_1"}\n{"skill": "b", "id": "toolu_2"}\n'
    commit(wt("lambda"), PAGE, (wt("lambda") / PAGE).read_text() + "lambda handoff\n", "lambda handoff")
    commit(wt("lambda"), usage, lines, "lambda harvest")
    main_commit(usage, lines, "other session harvest")
    p = sw("consolidate", "lambda", "--repo", "demo")
    expect(p.returncode == 0 and "consolidated" in p.stdout, out(p))
    expect("lambda handoff" in (REPO / PAGE).read_text(), "handoff missing on main")
    expect((REPO / usage).read_text().count("toolu_1") == 1, "harvest duplicated")
    reset_and_remove("lambda")


@t("start on an existing session answers at once, even while another run holds the session lock")
def _():
    expect(sw("start", "mu", "--repo", "demo").returncode == 0, "start mu")
    lock = REPO / ".git" / "session-worktree.lock"
    with open(lock, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        t0 = time.time()
        p = sw("start", "mu", "--repo", "demo")
        took = time.time() - t0
    expect(p.returncode == 1 and "already exists" in p.stderr and took < 10, f"{took:.1f}s " + out(p))
    reset_and_remove("mu")


@t("a rebase that fails without unmerged paths exits 1 with git's error, not 3")
def _():
    expect(sw("start", "lam", "--repo", "demo").returncode == 0, "start lam")
    tip = commit(wt("lam"), "wiki/lam.md", "lam\n", "lam work")
    main_commit("wiki/main-lam.md", "m\n", "main moves (lam)")
    lock = REPO / ".git" / "worktrees" / "session--demo--lam" / "index.lock"
    lock.write_text("")
    try:
        p = sw("sync", "lam", "--repo", "demo")
    finally:
        lock.unlink()
    expect(p.returncode == 1 and "failed without a conflict" in p.stderr and "index.lock" in p.stderr, out(p))
    expect(head("session/lam") == tip, "branch moved")


@t("sync from inside a session worktree refuses a --repo that names another repo")
def _():
    p = sw("sync", "--repo", "other", cwd=wt("lam"))
    expect(p.returncode == 1 and "but --repo is 'other'" in p.stderr, out(p))
    p = sw("sync", "--repo", "demo", cwd=wt("lam"))
    expect(p.returncode == 0 and "rebased onto main" in p.stdout, out(p))


@t("dry run: a git merge-tree error is 'could not predict' (exit 1), not 'no conflicts'")
def _():
    fake = WS / "fakebin"
    fake.mkdir(exist_ok=True)
    (fake / "git").write_text(textwrap.dedent(f"""\
        #!/bin/sh
        for a in "$@"; do [ "$a" = merge-tree ] && {{ echo "fatal: simulated merge-tree failure" >&2; exit 128; }}; done
        exec {shutil.which("git")} "$@"
        """))
    (fake / "git").chmod(0o755)
    p = sh(sys.executable, HERE / "session-worktree.py", "consolidate", "lam", "--repo", "demo", "--dry-run",
           env={**ENV, "PATH": f"{fake}:{os.environ['PATH']}"}, check=False)
    expect(p.returncode == 1 and "could not predict" in p.stderr and "simulated merge-tree failure" in p.stderr, out(p))
    expect("no conflicts predicted" not in p.stdout, out(p))


@t("the gate sees APP_VENV = the canonical .venv when it has bin/python, unset otherwise")
def _():
    record = WS / "gate-env.txt"
    expect(record.read_text().strip() == "unset", "earlier gates should have run without APP_VENV: " + record.read_text())
    venv = REPO / ".venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").write_text("#!/bin/sh\n")
    (venv / "bin" / "python").chmod(0o755)
    with open(REPO / ".git" / "info" / "exclude", "a") as f:
        f.write("/.venv/\n")
    try:
        p = sw("consolidate", "lam", "--repo", "demo")
    finally:
        shutil.rmtree(venv)
    expect(p.returncode == 0 and f"APP_VENV={venv}" in p.stdout, out(p))
    expect(record.read_text().strip() == str(venv), record.read_text())


# ---------------------------------------------------------------- remove
@t("remove refuses a session with unconsolidated commits")
def _():
    p = sw("remove", "gamma", "--repo", "demo")
    expect(p.returncode == 1 and "consolidate first" in p.stderr and "breaks lint" in p.stderr, out(p))
    expect(wt("gamma").is_dir() and meta("gamma").exists(), "removed anyway")


@t("remove refuses a dirty session worktree")
def _():
    (wt("beta") / "wiki" / "draft.md").write_text("wip\n")
    p = sw("remove", "beta", "--repo", "demo")
    (wt("beta") / "wiki" / "draft.md").unlink()
    expect(p.returncode == 1 and "dirty" in p.stderr, out(p))
    expect(wt("beta").is_dir(), "removed anyway")


@t("remove deletes worktree, branch and metadata of a consolidated session (behind main is fine)")
def _():
    p = sw("remove", "beta", "--repo", "demo")
    expect(p.returncode == 0, out(p))
    expect(not wt("beta").exists() and not meta("beta").exists(), "leftovers")
    expect(g(REPO, "show-ref", "--verify", "refs/heads/session/beta", check=False).returncode, "branch left")
    p = sw("remove", "beta", "--repo", "demo")
    expect(p.returncode == 1 and "no session" in p.stderr, out(p))


def run_all():
    try:
        setup()
        for name, fn in TESTS:
            try:
                fn()
                PASS.append(name)
                print(f"PASS  {name}")
            except Exception as e:  # noqa: BLE001
                FAIL.append(name)
                print(f"FAIL  {name}: {e}")
    finally:
        print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
        if "--keep" in sys.argv:
            print(f"kept {WS}")
        elif WS.name.startswith("session-wt-test-"):  # only a directory this run created
            shutil.rmtree(WS, ignore_errors=True)
    return FAIL


def test_session_worktree():
    """pytest entry: the scenarios build on each other, so they run in order as one test."""
    assert run_all() == []


def main():
    sys.exit(1 if run_all() else 0)


if __name__ == "__main__":
    main()
