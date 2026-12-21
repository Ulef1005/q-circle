#!/usr/bin/env python3
"""One git worktree and one branch per Claude session.

    session-worktree.py start       <name> [--repo R]              # worktree + branch session/<name> off the integration tip
    session-worktree.py status      [<name>] [--repo R]            # ahead/behind, dirty paths, last commit
    session-worktree.py sync        [<name>] [--repo R]            # rebase session/<name> onto the integration tip
    session-worktree.py consolidate <name> [--repo R] [--dry-run]  # into the integration branch, push (from the canonical checkout)
    session-worktree.py remove      <name> [--repo R]              # only when nothing is left to consolidate

Layout: worktree <worktrees>/session--<repo>--<name>, branch session/<name>, metadata
<worktrees>/.meta/session--<repo>--<name>.json (repo, name, base, created, kind "session"). <worktrees> is
`paths.worktrees` in q-circle.toml (env Q_CIRCLE_WORKTREES overrides it). The default repo is this one
(loopconfig.REPO_NAME); any other repo must be listed in scripts/repo-registry.toml. A session worktree shares the repo's normal object store. Consolidation runs from the
canonical checkout and is "without loss" when every session commit has a patch-equivalent commit on the
integration branch afterwards and the repo's checks command exits 0. `start`, `sync`, `consolidate` and
`remove` are serialised per repo with an fcntl lock in the common git dir.

The gate is the registry `checks` command, run in the session worktree with no bytecode or pytest cache and
APP_VENV = the canonical .venv: a session worktree gets no .venv of its own.

Exit codes: 0 ok, 1 findings or error, 2 usage, 3 rebase conflict (the session branch is left as it was).
"""
import argparse
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter

import loopconfig
import repolib as R

PREFIX = "session"


class Conflict(R.Fail):
    pass


# ---------------------------------------------------------------- helpers
def repo_of(name):
    repos, _ = R.load_registry()
    r = repos.get(name)
    if not r:
        raise R.Fail(f"'{name}' is not a managed repo (scripts/repo-registry.toml)")
    if r.get("host", "local") != "local" or r.get("live"):
        raise R.Fail(f"'{name}' is a live or remote checkout; session worktrees are for local canonical repos")
    return r


def name_ok(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", name or ""):
        raise R.Fail("session name must match ^[a-z0-9][a-z0-9-]{0,40}$")


def paths(r, name):
    canon = R.Path(r["path"])
    common = R.common_dir(canon)
    wtname = f"{PREFIX}--{r['name']}--{name}"
    return dict(canon=canon, common=common, wt=R.TASK_ROOT / wtname, wtname=wtname,
                gitdir=common / "worktrees" / wtname, branch=f"{PREFIX}/{name}",
                meta=R.TASK_ROOT / ".meta" / f"{wtname}.json", integ=r["integration"])


def detect_name(repo):
    """`sync` without a name: work out the session from the current directory. A --repo that names another
    repo than the worktree's is refused rather than silently ignored."""
    here = R.Path.cwd().resolve()
    root = R.TASK_ROOT.resolve()
    for part in [here, *here.parents]:
        if part.parent == root:
            m = re.fullmatch(rf"{PREFIX}--(.+)--([a-z0-9][a-z0-9-]{{0,40}})", part.name)
            if m:
                if repo and repo != m[1]:
                    raise R.Fail(f"the current directory is session '{m[2]}' of repo '{m[1]}', but --repo is '{repo}'; "
                                 "name the session or drop --repo")
                return m[1], m[2]
    raise R.Fail("not inside a session worktree; name the session")


@contextlib.contextmanager
def repo_lock(p):
    path = p["common"] / "session-worktree.lock"
    with open(path, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"waiting for the session lock on {p['canon']} ...", file=sys.stderr, flush=True)
            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def in_progress(gitdir):
    return any((gitdir / n).exists() for n in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD"))


def cgit(p, *args, **kw):
    """git in the canonical checkout (unsafe config allowed: fetch and push need ssh)."""
    return R.git(*args, cwd=str(p["canon"]), safe=False, **kw)


def wgit(p, *args, **kw):
    """git in the session worktree, with fsmonitor, hooks and ssh switched off."""
    return R.git(*args, cwd=str(p["wt"]), **kw)


def rev(p, ref):
    return cgit(p, "rev-parse", "--verify", "-q", ref + "^{commit}", check=False).stdout.strip()


def branch_exists(p):
    return bool(rev(p, f"refs/heads/{p['branch']}"))


def check_canonical(p):
    c = p["canon"]
    if in_progress(p["common"]):
        raise R.Fail("canonical checkout has an in-progress rebase/merge; abort or complete it first")
    cur = cgit(p, "branch", "--show-current").stdout.strip()
    if not cur:
        raise R.Fail("canonical HEAD is detached; check out the integration branch first")
    if cur != p["integ"]:
        raise R.Fail(f"canonical checkout is on '{cur}', not '{p['integ']}'")
    dirty = cgit(p, "status", "--porcelain").stdout.strip()
    if dirty:
        raise R.Fail(f"canonical checkout {c} is dirty; commit or park that work first:\n{dirty[:400]}")


def has_upstream(p):
    return cgit(p, "rev-parse", "--abbrev-ref", "@{u}", check=False).returncode == 0


def fetch_and_ff(p, apply=True):
    """Fetch origin and fast-forward the canonical integration branch. Returns the integration tip to use."""
    cgit(p, "fetch", "-q", "origin")
    if not has_upstream(p):
        return rev(p, "HEAD")
    behind = int(cgit(p, "rev-list", "--count", "HEAD..@{u}").stdout.strip())
    ahead = int(cgit(p, "rev-list", "--count", "@{u}..HEAD").stdout.strip())
    if behind and ahead:
        raise R.Fail(f"canonical {p['integ']} and its upstream have diverged ({ahead} ahead, {behind} behind); resolve by hand")
    if behind:
        if not apply:
            return rev(p, "@{u}")
        cgit(p, "merge", "-q", "--ff-only", "@{u}")
    if ahead:
        print(f"NOTE canonical {p['integ']} has {ahead} unpushed commit(s)")
    return rev(p, "HEAD")


def check_session(p):
    if not p["wt"].is_dir():
        raise R.Fail(f"session worktree {p['wt']} is missing")
    if not branch_exists(p):
        raise R.Fail(f"branch {p['branch']} is missing")
    if in_progress(p["gitdir"]):
        raise R.Fail(f"session worktree has an in-progress rebase/merge; finish or abort it in {p['wt']}")
    head = wgit(p, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    if head != f"refs/heads/{p['branch']}":
        raise R.Fail(f"session worktree HEAD is {head or 'detached'}, expected refs/heads/{p['branch']}")


def dirty_paths(p):
    return wgit(p, "status", "--porcelain").stdout.rstrip("\n")


def require_clean(p):
    d = dirty_paths(p)
    if d:
        raise R.Fail(f"session worktree {p['wt']} is dirty; commit (path-limited) or park first:\n{d[:400]}")


def unconsolidated(p, upstream, head):
    """Commits of `head` without a patch-equivalent commit on `upstream` (git cherry '+' lines).
    Returns (lost, merges): merge commits have no patch and are reported apart."""
    lines = cgit(p, "cherry", upstream, head).stdout.splitlines()
    lost, merges = [], []
    for line in lines:
        sign, sha = line.split()[:2]
        if sign != "+":
            continue
        parents = cgit(p, "rev-list", "--parents", "-n1", sha).stdout.split()
        (merges if len(parents) > 2 else lost).append(sha)
    return lost, merges


RANGE_LINE = re.compile(r"^\s*(?:\d+|-):\s+([0-9a-f]{40}|-+)\s+([=!<>])\s+(?:\d+|-):\s+([0-9a-f]{40}|-+)")


def preserved(p, tip, old, new):
    """The contract's "without loss" test (a) for a rebase of tip..old to tip..new.
    A session commit is kept when (1) `git cherry` finds a commit with the same patch id on the new branch
    (its rebased copy, or an identical commit already on the integration branch), or (2) `git range-diff`
    pairs it with a rebased commit: a rebase onto changed neighbours (a union-merged log append, say) changes
    the diff context and with it the patch id, so (1) alone is too strict. Neither is reachability.
    A pair marked `!` (the patch changed) counts only when, per file and as multisets, every non-blank line
    the old commit added is added by the new one and every non-blank line it removed is removed by the new
    one (see changed_lines); `=` and exact cherry matches are accepted as they are.
    What this proves: no line a session commit added or removed was dropped or reverted by the rebase.
    What it does not prove: the order or position of those lines, blank lines, binary files, mode changes
    and pure renames (they have no text lines), or that the combined result is right; that is the gate's job.
    It is also conservative: a line main already added (or already removed) under the same change is
    reported as missing from the rebased commit even though the final file holds the session's intent.
    Returns (lost, merges, dropped, missing): dropped = commits the rebase removed because an equivalent
    already exists; missing = "<sha> <file>: added|removed <line>" for each line a `!` pair lost."""
    commits = cgit(p, "rev-list", "--reverse", "--no-merges", f"{tip}..{old}").stdout.split()
    merges = cgit(p, "rev-list", "--merges", f"{tip}..{old}").stdout.split()
    equivalent = {l.split()[1] for l in cgit(p, "cherry", new, old).stdout.splitlines() if l.startswith("-")}
    paired, missing = set(), []
    # range-diff refuses an empty range; when the rebase dropped every commit there is nothing to pair with.
    # --creation-factor=100: the default (60) leaves a small commit unpaired once its context changed (measured
    # on a two-line log append rebased over another append). A pair also needs an identical subject line.
    rd = cgit(p, "range-diff", "--no-color", "--abbrev=40", "--creation-factor=100",
              f"{tip}..{old}", f"{tip}..{new}").stdout if new != tip else ""
    subject = lambda sha: cgit(p, "log", "-1", "--format=%s", sha).stdout.strip()  # noqa: E731
    for line in rd.splitlines():
        m = RANGE_LINE.match(line)
        if not (m and m[2] in "=!" and subject(m[1]) == subject(m[3])):
            continue
        if m[2] == "!" and m[1] not in equivalent:
            before, after = changed_lines(p, m[1]), changed_lines(p, m[3])
            gone = [(kind, f, l) for kind in ("added", "removed") for f, lines in before[kind].items()
                    for l in (lines - after[kind].get(f, Counter())).elements()]
            gone = lines_not_on_tip(p, tip, gone)
            if gone:
                missing += [f"{m[1][:9]} {f}: {kind} {l}" for kind, f, l in gone]
                continue
        paired.add(m[1])
    lost = [c for c in commits if c not in equivalent and c not in paired]
    dropped = [c for c in commits if c in equivalent and c not in paired]
    # A commit whose every line is already on the integration tip (a ledger append another session pushed
    # first) loses nothing when the rebase empties it: count it as dropped, not lost.
    def held(c):  # text lines only in the ledger files, every one of them already on the tip
        ch = changed_lines(p, c)
        files = set(ch["added"]) | set(ch["removed"])
        return bool(files) and files <= HELD_ON_TIP_FILES and not lines_not_on_tip(p, tip, ch)
    # A commit with no text lines (mode change, binary, empty) is never counted as held.
    on_tip = [c for c in lost if held(c)]
    lost = [c for c in lost if c not in on_tip]
    dropped += on_tip
    return lost, merges, dropped, missing


def changed_lines(p, sha):
    """Non-blank added and removed lines of a commit, per file, as multisets (`git show -U0`): {"added": {file:
    Counter}, "removed": {...}}. A file is keyed by its new path (its old path when deleted). Blank lines are
    ignored: a union merge keeps a blank leading line shared by two appends only once."""
    out, path, header = {"added": {}, "removed": {}}, None, False
    strip = lambda t: t[2:] if t[:2] in ("a/", "b/") else t  # noqa: E731
    show = cgit(p, "show", "--format=", "-U0", "--no-color", "--no-ext-diff", "--no-renames", sha).stdout
    for line in show.splitlines():
        if line.startswith("diff --git "):
            header, path = True, None
        elif header and line.startswith("--- "):
            path = None if line[4:] == "/dev/null" else strip(line[4:])
        elif header and line.startswith("+++ "):
            path = path if line[4:] == "/dev/null" else strip(line[4:])
        elif line.startswith("@@"):
            header = False
        elif not header and path and line[:1] in ("+", "-") and line[1:].strip():
            kind = "added" if line[0] == "+" else "removed"
            out[kind].setdefault(path, Counter())[line[1:]] += 1
    return out


HELD_ON_TIP_FILES = {"wiki/log/skill-usage.jsonl"}


def lines_not_on_tip(p, tip, lines):
    """The subset of `lines` the integration tip does not already hold. Only for append-only ledgers whose every
    line is a unique record (HELD_ON_TIP_FILES: skill-usage.jsonl, each line carries its tool id): an added line
    the tip's file has verbatim is held. Everywhere else every line is kept: a log heading two sessions both wrote
    collapses under the union merge (the delta test), and a removal the union merge reverted needs a human (the
    kappa test). `lines` is a list of (kind, file, line) or a changed_lines() dict."""
    if isinstance(lines, dict):
        lines = [(kind, f, l) for kind in ("added", "removed") for f, c in lines[kind].items() for l in c.elements()]
    cache, out = {}, []
    for kind, f, l in lines:
        if f not in cache:
            res = cgit(p, "show", f"{tip}:{f}", check=False)
            cache[f] = set(res.stdout.splitlines()) if res.returncode == 0 else set()
        if kind != "added" or f not in HELD_ON_TIP_FILES or l not in cache[f]:
            out.append((kind, f, l))
    return out


def lost_message(p, lost, missing):
    text = "patch-equivalence check FAILED: no equivalent on the rebased branch for: " + "; ".join(oneline(p, s) for s in lost)
    if missing:
        text += "\nlines the rebased commit no longer adds or removes:\n  " + "\n  ".join(missing)
    return text


def oneline(p, sha):
    return cgit(p, "log", "-1", "--format=%h %s", sha).stdout.strip()


def refuse_handmade_merge(p, tip, old):
    """The rebase leaves merge commits out, so what a merge itself changed would be lost: stop before it."""
    for s in cgit(p, "rev-list", "--merges", f"{tip}..{old}").stdout.split():
        if cgit(p, "show", "--format=", "--remerge-diff", s).stdout.strip():
            raise R.Fail(f"the merge {oneline(p, s)} holds changes of its own (a conflict solved by hand), and the rebase would "
                         "drop them. The branch was not touched. Turn the branch into one ordinary commit first: in the worktree "
                         f"`git reset --soft $(git merge-base HEAD {p['integ']})`, then commit your paths")


def rebase_onto(p, onto):
    """Rebase the session branch onto `onto` inside its worktree. A failure with unmerged paths is a conflict
    (abort, verify, raise Conflict: exit 3); any other failure is aborted the same way and raised as Fail (exit 1)."""
    old = rev(p, f"refs/heads/{p['branch']}")
    res = wgit(p, "rebase", "-q", onto, check=False)
    if res.returncode == 0:
        return old, rev(p, f"refs/heads/{p['branch']}")
    error = (res.stderr or res.stdout).strip()
    conflicted = sorted(set(wgit(p, "diff", "--name-only", "--diff-filter=U", check=False).stdout.split()))
    if in_progress(p["gitdir"]):
        wgit(p, "rebase", "--abort", check=False)
    now = rev(p, f"refs/heads/{p['branch']}")
    head = wgit(p, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    if now != old or in_progress(p["gitdir"]) or head != f"refs/heads/{p['branch']}":
        raise R.Fail(f"rebase failed and the abort did not restore {p['branch']} (now {now[:9]}, was {old[:9]}, "
                     f"HEAD {head or 'detached'}): {error[:300]}")
    if conflicted:
        raise Conflict(f"rebase of {p['branch']} onto {onto[:9]} conflicts; aborted, {p['branch']} left at {old[:9]}.\n"
                       f"conflicting paths: {', '.join(conflicted)}")
    raise R.Fail(f"rebase of {p['branch']} onto {onto[:9]} failed without a conflict; {p['branch']} left at {old[:9]}.\n"
                 f"git: {error[:500]}")


def restore(p, old, expected):
    """Put the session branch back to `old`, but only while the worktree is exactly as this run left it: clean,
    on the session branch, at `expected`. The session may have committed or edited during the gate; then nothing
    is reset and the Fail says what changed and how to restore by hand."""
    head = wgit(p, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    now = rev(p, f"refs/heads/{p['branch']}")
    dirty = dirty_paths(p)
    changed = []
    if head != f"refs/heads/{p['branch']}":
        changed.append(f"HEAD is {head or 'detached'}, not {p['branch']}")
    if now != expected:
        changed.append(f"{p['branch']} moved from {expected[:9]} to {now[:9]}: "
                       + "; ".join(cgit(p, "log", "--format=%h %s", f"{expected}..{now}", check=False).stdout.splitlines()))
    if dirty:
        changed.append("uncommitted paths: " + ", ".join(l[3:] for l in dirty.splitlines()))
    if changed:
        raise R.Fail(f"NOT restored: the session worktree changed during the run ({'; '.join(changed)}). "
                     f"{p['branch']} left as it is, rebased onto the integration tip. To go back to the pre-run state "
                     f"once that work is saved elsewhere: git -C {p['wt']} reset --hard {old}")
    wgit(p, "reset", "-q", "--hard", old)


def restore_or_explain(p, old, expected, error):
    """Restore (guarded) and raise `error` with the outcome."""
    try:
        restore(p, old, expected)
    except R.Fail as refused:
        raise R.Fail(f"{error}\n{refused}") from None
    raise R.Fail(f"{error}\n{p['branch']} restored to {old[:9]}")


def load_meta(p):
    if not p["meta"].exists():
        raise R.Fail(f"no session metadata at {p['meta']}")
    return json.loads(p["meta"].read_text())


# ---------------------------------------------------------------- start
def cmd_start(a):
    r = repo_of(a.repo)
    name_ok(a.name)
    p = paths(r, a.name)
    exists = lambda: p["wt"].exists() or p["meta"].exists() or branch_exists(p) or p["gitdir"].exists()  # noqa: E731
    msg = (f"session {a.name} already exists for {r['name']} (worktree, metadata or branch {p['branch']}); "
           f"use it: {p['wt']}, or `sync {a.name}` to bring it up to date")
    if exists():  # answer at once, before waiting on a lock another run may hold
        raise R.Fail(msg)
    with repo_lock(p):
        if exists():
            raise R.Fail(msg)
        check_canonical(p)
        base = fetch_and_ff(p)
        (R.TASK_ROOT / ".meta").mkdir(parents=True, exist_ok=True)
        cgit(p, "worktree", "add", "-q", "-b", p["branch"], str(p["wt"]), base)
        R.write_json(p["meta"], dict(repo=r["name"], name=a.name, base=base,
                                     created=time.strftime("%Y-%m-%dT%H:%M:%S"), kind="session"))
    print(f"worktree  {p['wt']}\nbranch    {p['branch']}  (base {base[:9]}, {r['integration']})\n"
          f"metadata  {p['meta']}")


# ---------------------------------------------------------------- status
def sessions(repo=None):
    out = []
    for f in sorted((R.TASK_ROOT / ".meta").glob(f"{PREFIX}--*.json")):
        try:
            m = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if m.get("kind") == "session" and (repo is None or m.get("repo") == repo):
            out.append(m)
    return out


def cmd_status(a):
    if a.name:
        name_ok(a.name)
        metas = [m for m in sessions(a.repo) if m["name"] == a.name]
        if not metas:
            raise R.Fail(f"no session '{a.name}'" + (f" for {a.repo}" if a.repo else ""))
    else:
        metas = sessions(a.repo)
        if not metas:
            print("no sessions")
            return 0
    for m in metas:
        r = repo_of(m["repo"])
        p = paths(r, m["name"])
        print(f"{p['wtname']}  ({p['branch']})")
        if not branch_exists(p):
            print("  branch    MISSING")
        else:
            integ = rev(p, f"refs/heads/{p['integ']}")
            behind, ahead = cgit(p, "rev-list", "--left-right", "--count",
                                 f"{integ}...refs/heads/{p['branch']}").stdout.split()
            print(f"  vs {p['integ']}   {ahead} ahead, {behind} behind")
            print(f"  last      {cgit(p, 'log', '-1', '--format=%h %s (%cr)', p['branch']).stdout.strip()}")
        if not p["wt"].is_dir():
            print("  worktree  MISSING")
        else:
            d = dirty_paths(p)
            print("  dirty     " + (", ".join(l[3:] for l in d.splitlines()) if d else "clean"))
            if in_progress(p["gitdir"]):
                print("  state     rebase/merge in progress")
    return 0


# ---------------------------------------------------------------- sync
def cmd_sync(a):
    if a.name:
        name_ok(a.name)
        repo, name = a.repo or loopconfig.REPO_NAME, a.name
    else:
        repo, name = detect_name(a.repo)
    r = repo_of(repo)
    p = paths(r, name)
    with repo_lock(p):
        check_session(p)
        require_clean(p)
        tip = rev(p, f"refs/heads/{p['integ']}")
        if cgit(p, "merge-base", "--is-ancestor", tip, p["branch"], check=False).returncode == 0:
            print(f"{p['branch']} is up to date with {p['integ']} ({tip[:9]})")
            return 0
        refuse_handmade_merge(p, tip, rev(p, f"refs/heads/{p['branch']}"))
        old, new = rebase_onto(p, tip)
        lost, _, _, missing = preserved(p, tip, old, new)
        if lost:
            restore_or_explain(p, old, new, lost_message(p, lost, missing))
        n = cgit(p, "rev-list", "--count", f"{tip}..{new}").stdout.strip()
        print(f"{p['branch']} rebased onto {p['integ']} {tip[:9]}: {n} commit(s) ahead")
    return 0


# ---------------------------------------------------------------- consolidate
def run_gate(r, p, base=None):
    cmd = r.get("checks")
    if not cmd:
        print(f"NOTE {r['name']} has no checks command in the registry: no gate")
        return
    # No bytecode or pytest cache in the worktree, and APP_VENV
    # pointing at the canonical checkout's .venv when it has an executable bin/python (unset otherwise).
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_ADDOPTS": "-p no:cacheprovider"}
    if base:   # scoped gate: a check command may limit itself to the diff base...HEAD (a repo's check.sh may do)
        env["CHECK_BASE"] = base
    venv = p["canon"] / ".venv"
    python = venv / "bin" / "python"
    if python.is_file() and os.access(python, os.X_OK):
        env["APP_VENV"] = str(venv)
        env.setdefault("PYTHON", str(python))   # what this repo's own check.sh reads
        print(f"APP_VENV={venv} (canonical checkout)", flush=True)
    else:
        env.pop("APP_VENV", None)
        print("APP_VENV unset: no executable canonical .venv/bin/python found", flush=True)
    print(f"gate in {p['wt']}: {cmd}", flush=True)
    res = subprocess.run(cmd, shell=True, cwd=p["wt"], env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    if res.returncode:
        tail = "\n".join(res.stdout.splitlines()[-30:])
        raise R.Fail(f"gate '{cmd}' exited {res.returncode}:\n{tail}")


def cmd_consolidate(a):
    r = repo_of(a.repo)
    name_ok(a.name)
    p = paths(r, a.name)
    with repo_lock(p):
        load_meta(p)
        check_canonical(p)
        check_session(p)
        require_clean(p)
        tip = fetch_and_ff(p, apply=not a.dry_run)
        old = rev(p, f"refs/heads/{p['branch']}")
        commits = cgit(p, "rev-list", "--reverse", f"{tip}..{old}").stdout.split()
        if (not commits and not a.dry_run and has_upstream(p) and old == tip
                and cgit(p, "merge-base", "--is-ancestor", old, "@{u}", check=False).returncode == 1):
            # An earlier run brought them to the local branch, and its push failed. The gate runs again, because the
            # unpushed commits may also be ones that were made on the local branch directly.
            run_gate(r, p, rev(p, "@{u}"))
            if rev(p, "HEAD") != tip or dirty_paths(p):
                raise R.Fail(f"{p['integ']} or the session worktree changed during the gate; run again")
            push = cgit(p, "push", "-q", "origin", p["integ"], check=False)
            if push.returncode:
                raise R.Fail(f"{p['branch']} is on the local {p['integ']}, but the push failed again: " + push.stderr.strip()[:300])
            print(f"pushed {p['integ']} ({tip[:9]}): an earlier run had consolidated {p['branch']}, but not pushed")
            return 0
        if not commits:
            print(f"nothing to consolidate: {p['branch']} has no commits that are not on {p['integ']} ({tip[:9]})")
            return 0
        refuse_handmade_merge(p, tip, old)
        pending = set(sum(unconsolidated(p, tip, old), []))
        already = [s for s in commits if s not in pending]
        if a.dry_run:
            print(f"dry run: would rebase {len(commits)} commit(s) of {p['branch']} onto {p['integ']} {tip[:9]}")
            for s in commits:
                print(("  = " if s in already else "  + ") + oneline(p, s)
                      + ("   (already on the integration branch, rebase drops it)" if s in already else ""))
            mt = cgit(p, "merge-tree", "--write-tree", "--name-only", "--no-messages", tip, old, check=False)
            if mt.returncode == 1:
                files = mt.stdout.splitlines()[1:]
                print("predicted conflicts: " + ", ".join(f for f in files if f))
                return 3
            if mt.returncode != 0:
                raise R.Fail(f"could not predict conflicts: git merge-tree exited {mt.returncode}: "
                             + (mt.stderr or mt.stdout).strip()[:500])
            print("no conflicts predicted; gate and push not run (dry run)")
            return 0
        _, new = rebase_onto(p, tip)
        try:
            lost, merges, dropped, missing = preserved(p, tip, old, new)
            if lost:
                raise R.Fail(lost_message(p, lost, missing))
            for s in merges:
                print(f"NOTE merge commit linearised by the rebase: {oneline(p, s)}")
            run_gate(r, p, tip)
        except R.Fail as error:
            restore_or_explain(p, old, new, error)
        if rev(p, "HEAD") != tip:
            restore_or_explain(p, old, new, f"canonical {p['integ']} moved during consolidation; run again")
        if rev(p, f"refs/heads/{p['branch']}") != new or dirty_paths(p):
            restore_or_explain(p, old, new, "the session worktree changed during the gate; not consolidated")
        cgit(p, "merge", "-q", "--ff-only", new)
        n = cgit(p, "rev-list", "--count", f"{tip}..{new}").stdout.strip()
        for s in dropped:
            print(f"NOTE dropped by the rebase, already on {p['integ']}: {oneline(p, s)}")
        push = cgit(p, "push", "-q", "origin", p["integ"], check=False)
        if push.returncode:
            raise R.Fail(f"consolidated {n} commit(s) locally but push failed (the gate will flag {p['integ']} as unpushed): "
                         + push.stderr.strip()[:300])
        print(f"consolidated {n} commit(s) of {p['branch']} into {p['integ']} ({new[:9]}) and pushed; "
              f"session worktree left in place, rebased")
    return 0


# ---------------------------------------------------------------- remove
def cmd_remove(a):
    r = repo_of(a.repo)
    name_ok(a.name)
    p = paths(r, a.name)
    with repo_lock(p):
        if not (p["meta"].exists() or branch_exists(p) or p["wt"].exists()):
            raise R.Fail(f"no session '{a.name}' for {r['name']}")
        tip = None
        if branch_exists(p):
            integ = rev(p, f"refs/heads/{p['integ']}")
            tip = rev(p, f"refs/heads/{p['branch']}")
            lost, merges = unconsolidated(p, integ, tip)
            if lost or merges:
                raise R.Fail(f"{p['branch']} has {len(lost) + len(merges)} commit(s) not on {p['integ']}; consolidate first: "
                             + "; ".join(oneline(p, s) for s in lost + merges))
        if p["wt"].is_dir():
            if in_progress(p["gitdir"]):
                raise R.Fail("session worktree has an in-progress rebase/merge")
            d = dirty_paths(p)
            if d:
                raise R.Fail(f"session worktree {p['wt']} is dirty; refusing to remove:\n{d[:400]}")
            cgit(p, "worktree", "remove", str(p["wt"]))
        cgit(p, "worktree", "prune")
        if branch_exists(p):
            if rev(p, f"refs/heads/{p['branch']}") != tip:
                p["meta"].unlink(missing_ok=True)
                raise R.Fail(f"{p['branch']} got a new commit while its worktree was removed. The branch is kept: look at it with "
                             f"`git log {p['integ']}..{p['branch']}`, then land or delete it yourself")
            cgit(p, "branch", "-q", "-D", p["branch"])
        p["meta"].unlink(missing_ok=True)
    print(f"session {a.name} removed (worktree, {p['branch']}, metadata)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd, fn, optional in (("start", cmd_start, False), ("status", cmd_status, True), ("sync", cmd_sync, True),
                              ("consolidate", cmd_consolidate, False), ("remove", cmd_remove, False)):
        s = sub.add_parser(cmd)
        s.add_argument("name", nargs="?" if optional else None)
        s.add_argument("--repo", default=None if cmd in ("status", "sync") else loopconfig.REPO_NAME)
        if cmd == "consolidate":
            s.add_argument("--dry-run", action="store_true")
        s.set_defaults(fn=fn)
    a = ap.parse_args()
    try:
        rc = a.fn(a)
    except Conflict as e:
        print(f"session-worktree: {e}", file=sys.stderr)
        sys.exit(3)
    except R.Fail as e:
        print(f"session-worktree: {e}", file=sys.stderr)
        sys.exit(1)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
