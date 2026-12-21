#!/usr/bin/env python3
"""Tests for repo-status.py: session-worktree findings and the gate's own checks
(dirty canonical checkout, unpushed or stray branches and worktrees).

    python3 scripts/test_repo_status_sessions.py

Everything runs in a throwaway temp directory with a temp registry and worktree root
(REPO_REGISTRY, Q_CIRCLE_WORKTREES, Q_CIRCLE_WORKSPACE); the real $Q_CIRCLE_WORKTREES is never
read or written.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="repo-status-sessions-")).resolve()
WS = TMP / "ws"
ROOT = WS / "_worktrees"
REPO = WS / "demo"
ENV = {"REPO_REGISTRY": str(WS / "registry.toml"),
       "Q_CIRCLE_WORKTREES": str(ROOT), "Q_CIRCLE_WORKSPACE": str(WS),
       "REPO_ROSTER": str(WS / "roster.toml")}
PASS, FAIL = [], []


def sh(*cmd, cwd=None, env=None, check=True):
    p = subprocess.run(list(map(str, cmd)), cwd=cwd, env={**os.environ, **(env or {})}, capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"{cmd} -> {p.returncode}: {p.stderr or p.stdout}")
    return p


def g(cwd, *a, **kw):
    return sh("git", "-c", "user.email=t@t", "-c", "user.name=t", *a, cwd=cwd, **kw)


def setup():
    shutil.rmtree(WS, ignore_errors=True)
    WS.mkdir(parents=True)
    sh("git", "init", "-q", "--bare", "-b", "main", WS / "remote.git")
    sh("git", "clone", "-q", WS / "remote.git", REPO)
    g(REPO, "checkout", "-q", "-b", "main")
    (REPO / "page.md").write_text("one\n")
    g(REPO, "add", "page.md")
    g(REPO, "commit", "-q", "-m", "init")
    g(REPO, "push", "-q", "-u", "origin", "main")
    (WS / "registry.toml").write_text(textwrap.dedent(f"""
        [[managed]]
        name = "demo"
        path = "{REPO}"
        remote = "{WS}/remote.git"
        integration = "main"
        live = false
        checks = "true"

        [unmanaged]
        names = ["remote.git", "old"]
    """))
    (ROOT / ".meta").mkdir(parents=True)


def session(name, meta=True):
    wt = ROOT / f"session--demo--{name}"
    g(REPO, "worktree", "add", "-q", "-b", f"session/{name}", wt, "main")
    if meta:
        base = sh("git", "rev-parse", "main", cwd=REPO).stdout.strip()
        (ROOT / ".meta" / f"session--demo--{name}.json").write_text(json.dumps(
            {"repo": "demo", "name": name, "base": base, "created": "2030-01-01", "kind": "session"}))
    return wt


def status():
    p = sh(sys.executable, HERE / "repo-status.py", "--json", env=ENV, check=False)
    try:
        fs = json.loads(p.stdout)
    except ValueError:
        raise RuntimeError(f"repo-status output not JSON (rc {p.returncode}): {p.stdout}{p.stderr}")
    return p.returncode, fs


def pick(fs, item=None, level=None, needle=""):
    return [f for f in fs if (item is None or f["item"] == item) and (level is None or f["level"] == level)
            and needle in f["detail"]]


def t(name):
    def deco(fn):
        try:
            setup()
            fn()
            PASS.append(name)
            print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            FAIL.append(name)
            print(f"FAIL {name}: {e}")
        return fn
    return deco


def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


@t("clean fixture: no findings, exit 0")
def _():
    rc, fs = status()
    expect(rc == 0 and fs == [], f"rc={rc} {fs}")


@t("new session, no commits: INFO consolidated, no stray/unpushed, exit 0")
def _():
    session("alpha")
    rc, fs = status()
    expect(rc == 0, f"rc={rc} {fs}")
    expect(len(pick(fs, "session", "info", "session/alpha is fully consolidated")) == 1, fs)
    expect(not pick(fs, "stray") and not pick(fs, "unpushed") and not pick(fs, "dirty"), fs)


@t("session with 2 commits: WARN unconsolidated naming N, not a BLOCK")
def _():
    wt = session("alpha")
    for i in (1, 2):
        (wt / "page.md").write_text(f"edit {i}\n")
        g(wt, "commit", "-q", "-m", f"edit {i}", "--", "page.md")
    rc, fs = status()
    expect(rc == 0, f"rc={rc} {fs}")
    expect(pick(fs, "unconsolidated", "warn", "session/alpha is 2 commit(s) ahead of main, the orchestrator consolidates"), fs)
    expect(not [f for f in fs if f["level"] == "block"], fs)


@t("session commit patch-equivalent on main (rebased ids differ): INFO, not unconsolidated")
def _():
    wt = session("alpha")
    (wt / "new.md").write_text("x\n")
    g(wt, "add", "new.md")
    g(wt, "commit", "-q", "-m", "add new", "--", "new.md")
    sha = sh("git", "rev-parse", "HEAD", cwd=wt).stdout.strip()
    (REPO / "other.md").write_text("y\n")
    g(REPO, "add", "other.md")
    g(REPO, "commit", "-q", "-m", "other", "--", "other.md")
    g(REPO, "cherry-pick", sha)
    g(REPO, "push", "-q", "origin", "main")
    rc, fs = status()
    expect(rc == 0 and not pick(fs, "unconsolidated"), f"rc={rc} {fs}")
    expect(pick(fs, "session", "info", "session/alpha"), fs)


@t("dirty session worktree: BLOCK dirty naming the session, exit 1")
def _():
    wt = session("alpha")
    (wt / "page.md").write_text("uncommitted\n")
    (wt / "untracked.md").write_text("u\n")
    rc, fs = status()
    expect(rc == 1, f"rc={rc} {fs}")
    expect(pick(fs, "dirty", "block", "session alpha (session--demo--alpha): 2 uncommitted path(s)"), fs)


@t("session worktree without metadata: WARN stray, not a BLOCK")
def _():
    session("alpha", meta=False)
    rc, fs = status()
    expect(rc == 0, f"rc={rc} {fs}")
    expect(pick(fs, "stray", "warn", "has no session metadata"), fs)


@t("metadata for a session whose worktree is gone: WARN session")
def _():
    (ROOT / ".meta" / "session--demo--ghost.json").write_text(json.dumps({"repo": "demo", "name": "ghost", "kind": "session"}))
    rc, fs = status()
    expect(rc == 0, f"rc={rc} {fs}")
    expect(pick(fs, "session", "warn", "session ghost: metadata session--demo--ghost.json but its worktree is gone"), fs)


@t("session dir for an unknown repo, and an unregistered session dir: BLOCK stray")
def _():
    (ROOT / "session--nope--x").mkdir()
    (ROOT / "session--demo--loose").mkdir()
    rc, fs = status()
    expect(rc == 1, f"rc={rc} {fs}")
    expect(pick(fs, "stray", "block", "session--nope--x is not a session worktree of a managed repo"), fs)
    expect(pick(fs, "stray", "block", "session--demo--loose is not a registered git worktree"), fs)


@t("repo whose name has a dashed prefix of another: longest registry name wins")
def _():
    reg = WS / "registry.toml"
    reg.write_text(reg.read_text().replace('[unmanaged]', textwrap.dedent(f"""
        [[managed]]
        name = "demo--x"
        path = "{WS}/missing"
        integration = "main"

        [unmanaged]""")))
    session("alpha")
    rc, fs = status()
    expect(not pick(fs, "stray", None, "session--demo--alpha"), fs)


@t("session folder named for a missing-path repo: stray BLOCK, no crash")
def _():
    reg = WS / "registry.toml"
    reg.write_text(reg.read_text().replace('[unmanaged]', textwrap.dedent(f"""
        [[managed]]
        name = "gone"
        path = "{WS}/gone"
        integration = "main"

        [unmanaged]""")))
    (ROOT / "session--gone--y").mkdir()
    rc, fs = status()
    expect(rc == 1, f"rc={rc} {fs}")
    expect(pick(fs, "stray", "block", "session--gone--y is named for gone, which has no local checkout"), f"{fs}")


@t("a folder of a managed repo that git does not know as a worktree: BLOCK stray")
def _():
    (ROOT / "demo--t1").mkdir()
    rc, fs = status()
    expect(rc == 1 and pick(fs, "stray", "block", "demo--t1 is not a registered git worktree"), f"rc={rc} {fs}")


@t("a dirty <repo>--<name> worktree is reported dirty, not stray; an unknown dir is stray")
def _():
    wt = ROOT / "demo--feature"
    g(REPO, "worktree", "add", "-q", "-b", "feature-x", wt, "main")
    (wt / "page.md").write_text("changed\n")
    (ROOT / "other--thing").mkdir()
    rc, fs = status()
    expect(rc == 1, f"rc={rc} {fs}")
    expect(pick(fs, "dirty", "block", "worktree demo--feature: 1 uncommitted path(s)"), fs)
    expect(not pick(fs, "stray", None, "demo--feature"), fs)
    expect(pick(fs, "stray", "block", "other--thing is not a worktree of a managed repo"), fs)


@t("dirty canonical checkout, local branch on no remote, stray worktree: BLOCK, exit 1")
def _():
    (REPO / "x.txt").write_text("dirty")
    tree = sh("git", "rev-parse", "main^{tree}", cwd=REPO).stdout.strip()
    c = g(REPO, "commit-tree", tree, "-p", "main", "-m", "local only").stdout.strip()
    g(REPO, "branch", "feature", c)
    g(REPO, "worktree", "add", "-q", "-b", "side", WS / "elsewhere", "main")
    rc, fs = status()
    expect(rc == 1, f"rc={rc} {fs}")
    expect(pick(fs, "dirty", "block", "uncommitted"), fs)
    expect(pick(fs, "unpushed", "block", "'feature'"), fs)
    expect(pick(fs, "stray", "block", "elsewhere"), fs)


@t("clean registered plain worktree on a branch: no finding")
def _():
    g(REPO, "worktree", "add", "-q", "-b", "feature-y", ROOT / "demo--clean", "main")
    g(REPO, "push", "-q", "origin", "feature-y")
    rc, fs = status()
    expect(not pick(fs, None, None, "demo--clean"), fs)


@t("detached HEAD with an unpushed commit in a plain worktree: BLOCK unpushed")
def _():
    wt = ROOT / "demo--det"
    g(REPO, "worktree", "add", "-q", "--detach", wt, "main")
    (wt / "page.md").write_text("detached edit\n")
    g(wt, "commit", "-q", "-m", "detached", "--", "page.md")
    rc, fs = status()
    expect(rc == 1 and pick(fs, "unpushed", "block", "worktree demo--det: detached HEAD with commits on no remote branch"), f"rc={rc} {fs}")


@t("detached HEAD on a pushed commit: no finding")
def _():
    g(REPO, "worktree", "add", "-q", "--detach", ROOT / "demo--det2", "main")
    rc, fs = status()
    expect(not pick(fs, None, None, "demo--det2"), fs)


def text(*flags):
    p = sh(sys.executable, HERE / "repo-status.py", *flags, env=ENV, check=False)
    return p.returncode, p.stdout


def lines_with(out, *needles):
    return [l.rstrip() for l in out.splitlines() if all(n in l for n in needles)]


@t("no --owners: no owner in text, no owner key in JSON")
def _():
    wt = session("alpha")
    (wt / "page.md").write_text("uncommitted\n")
    rc, out = text()
    expect("owner:" not in out, out)
    p = sh(sys.executable, HERE / "repo-status.py", "--json", env=ENV, check=False)
    fs = json.loads(p.stdout)
    expect(fs and not [f for f in fs if "owner" in f], fs)


@t("--owners: dirty session worktree line ends with [owner: alpha]")
def _():
    wt = session("alpha")
    (wt / "page.md").write_text("uncommitted\n")
    rc, out = text("--owners")
    ls = lines_with(out, "session alpha", "uncommitted")
    expect(rc == 1 and ls and all(l.endswith("[owner: alpha]") for l in ls), out)


@t("--owners: unconsolidated session branch WARN ends with [owner: beta]")
def _():
    wt = session("beta")
    for i in (1, 2):
        (wt / "page.md").write_text(f"edit {i}\n")
        g(wt, "commit", "-q", "-m", f"edit {i}", "--", "page.md")
    rc, out = text("--owners")
    ls = lines_with(out, "session/beta is 2 commit(s) ahead")
    expect(ls and all(l.endswith("[owner: beta]") for l in ls), out)


@t("--owners: repo-level owner from the roster, '?' without or with a broken roster")
def _():
    (REPO / "x.txt").write_text("dirty")
    roster = WS / "roster.toml"
    roster.write_text(f'[[session]]\nname = "demo-n"\nkind = "app"\napp = "demo"\ncheckout = "{REPO}"\n\n'
                      f'[[session]]\nname = "demo"\nkind = "app"\napp = "demo"\ncheckout = "{REPO}"\n')
    rc0, _out = text()
    rc, out = text("--owners")
    ls = lines_with(out, "uncommitted")
    expect(rc == rc0 == 1 and ls and all(l.endswith("[owner: demo]") for l in ls), out)
    roster.unlink()
    rc, out = text("--owners")
    ls = lines_with(out, "uncommitted")
    expect(rc == rc0 and ls and all(l.endswith("[owner: ?]") for l in ls), out)
    roster.write_text("[[[")
    rc, out = text("--owners")
    ls = lines_with(out, "uncommitted")
    expect(rc == rc0 and ls and all(l.endswith("[owner: ?]") for l in ls), out)


@t("--owners --json: every finding has an owner key")
def _():
    wt = session("alpha")
    (wt / "page.md").write_text("uncommitted\n")
    (REPO / "x.txt").write_text("dirty")
    p = sh(sys.executable, HERE / "repo-status.py", "--json", "--owners", env=ENV, check=False)
    fs = json.loads(p.stdout)
    expect(fs and all("owner" in f for f in fs), fs)


@t("--by-owner: heading before the owner's line")
def _():
    wt = session("alpha")
    (wt / "page.md").write_text("uncommitted\n")
    rc, out = text("--by-owner")
    head = out.find("== owner: alpha ==")
    line_at = out.find("session alpha")
    expect(head >= 0 and line_at > head, out)


@t("registry path without .git plus a demo--x folder: no crash")
def _():
    reg = WS / "registry.toml"
    reg.write_text(reg.read_text().replace('[unmanaged]', f'[[managed]]\nname = "nogit"\npath = "{WS}/nogit"\nintegration = "main"\n\n[unmanaged]'))
    (WS / "nogit").mkdir()
    (ROOT / "nogit--x").mkdir()
    (ROOT / "session--nogit--y").mkdir()
    rc, fs = status()
    expect(rc == 1 and pick(fs, "stray", "block", "nogit--x"), f"rc={rc} {fs}")


def test_all_cases_pass():
    assert not FAIL, FAIL


if __name__ == "__main__":
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
    sys.exit(1 if FAIL else 0)
