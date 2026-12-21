#!/usr/bin/env python3
"""Self-service clearance: checks a session runs itself instead of asking the wiki-agent.

  clearance.py check-deploy <owner/repo> <sha> --as <session>   test deploy of a merged commit (prints `clear` or `wait: <reason>`)
  clearance.py consolidate  <session> [--dry-run]                consolidate the session's branch into main of your q-circle repo and push
  clearance.py done <key> --as <session>                         release a lock early (a lock also expires after 30 minutes)

Two clearances are covered: a test deploy of a repo whose [[managed]] entry in scripts/repo-registry.toml names a
`test_deploy` script (the session runs that script itself after `clear`), and a session's consolidation of its own
paths into your q-circle repo. Not covered: everything else is asked of the wiki-agent by message. A `wait:` is not
a refusal, only a reason to ask the wiki-agent or to wait. Without a repo-registry.toml (it ships as
repo-registry.toml.example) or a test_deploy entry, every check-deploy waits.

check-deploy `clear` needs: the repo has a test_deploy in repo-registry.toml; the commit is the head of main; a merged
pull request holds it; the **push run on main** of check.yml on that commit finished with success (a PR run that passed
while main's own run failed is not enough and gives `wait`); nobody else holds the repo's lock. It takes the lock; the
session runs the deploy, then `done`.

consolidate `clear` needs: the session is in scripts/session-roster.toml **as it is on origin/main** (a session cannot widen its
own scope by editing its worktree copy); every path its branch changes against main, renames and non-ASCII names included, is
inside its scope; no one else holds the consolidation lock; `session-worktree.py consolidate --dry-run` predicts no conflict.
It then runs the real `session-worktree.py consolidate <session>` (rebase, gate, fast-forward, push), so its safeguards stay.

Every decision is appended to clearances/log.jsonl in the state folder ([paths] state in q-circle.toml, outside the repo, so the audit never needs a commit).
Exit: 0 clear (and done), 1 wait (reason on stdout), 2 usage.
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
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loopconfig  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATE = loopconfig.STATE / "clearances"
LOCK_TTL = 30 * 60
ROSTER_REL = "scripts/session-roster.toml"
REGISTRY_REL = "scripts/repo-registry.toml"
WORKFLOW = "check.yml"
CONSOLIDATE_LOCK = loopconfig.REPO_NAME + "-consolidate"


def load_deploy_scripts(path=None):
    """{owner/repo: test-deploy script} for the [[managed]] entries of repo-registry.toml that set `test_deploy`.
    Read from origin/main, like the roster, so a session cannot add a repo in its worktree; `path` is for tests.
    Empty when the file is missing or unreadable, or when no entry sets one."""
    try:
        if path:
            text = Path(path).read_text()
        else:
            text = subprocess.run(["git", "-C", str(ROOT), "show", f"origin/main:{REGISTRY_REL}"], capture_output=True,
                                  text=True, check=True).stdout
        managed = tomllib.loads(text).get("managed", [])
    except (OSError, subprocess.CalledProcessError, tomllib.TOMLDecodeError):
        return {}
    return {f"{loopconfig.GITHUB_OWNER}/{m['name']}": m["test_deploy"]
            for m in managed if isinstance(m, dict) and m.get("name") and m.get("test_deploy")}


DEPLOY_SCRIPTS = load_deploy_scripts()   # repos whose test deploy is self-service


# ------------------------------------------------------------------ pure helpers
def glob_re(pat):
    out, i = "", 0
    while i < len(pat):
        if pat.startswith("**", i):
            out += ".*"; i += 2
        elif pat[i] == "*":
            out += "[^/]*"; i += 1
        else:
            out += re.escape(pat[i]); i += 1
    return re.compile(out + r"\Z")


def outside_scope(paths, scope):
    res = [glob_re(p) for p in scope]
    return sorted(p for p in paths if not any(r.match(p) for r in res))


def parse_roster(text):
    return {s["name"]: s for s in tomllib.loads(text).get("session", [])}


def load_roster_origin(run=None):
    """The roster as it is on origin/main, so a session cannot widen its own scope in its worktree. None when unreadable."""
    run = run or (lambda *a: git_out(*a))
    rc, text = run("show", f"origin/main:{ROSTER_REL}")
    if rc != 0:
        return None
    try:
        return parse_roster(text)
    except (tomllib.TOMLDecodeError, KeyError):
        return None


def lock_path(key, state=STATE):
    return Path(state) / ("lock-" + re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".json")


@contextlib.contextmanager
def guard(key, state=STATE):
    """Serialise every read-decide-write on one lock under a persistent flock, so no process can act on a lock another
    process has just replaced (the unlink-after-read race)."""
    Path(state).mkdir(parents=True, exist_ok=True)
    with open(lock_path(key, state).with_suffix(".guard"), "a") as g:
        fcntl.flock(g, fcntl.LOCK_EX)
        yield


def _read(p):
    try:
        d = json.loads(p.read_text())
        return d.get("by") or "someone", d.get("at", 0)
    except FileNotFoundError:
        return None, 0
    except (OSError, ValueError):
        try:
            return "someone", p.stat().st_mtime   # unreadable or half-written: held until it is old
        except OSError:
            return None, 0


def acquire(key, me, now=None, state=STATE, reentrant=False):
    """Take the lock. Returns None when taken, else the name of the live holder. A lock older than LOCK_TTL is dead.
    The same session asking again is told it is held (a second run of the same command), unless `reentrant`."""
    now = now or time.time()
    p = lock_path(key, state)
    with guard(key, state):
        holder, at = _read(p)
        if holder is not None and now - at <= LOCK_TTL and not (reentrant and holder == me):
            return holder
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"by": me, "at": now}))
        os.replace(tmp, p)
    return None


def release(key, me, state=STATE):
    """True when the lock existed and was ours (and is now gone), else False."""
    p = lock_path(key, state)
    with guard(key, state):
        holder, _ = _read(p)
        if holder != me:
            return False
        try:
            p.unlink()
        except OSError:
            return False
        return True


def audit(entry, state=STATE):
    Path(state).mkdir(parents=True, exist_ok=True)
    entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **entry}
    with open(Path(state) / "log.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")


# ------------------------------------------------------------------ GitHub reads (gh api, injectable for tests)
def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh api {path}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def deploy_verdict(repo, sha, api=gh, scripts=None):
    """(ok, reason). Reads only."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", repo) or not re.fullmatch(r"[0-9a-f]{7,40}", sha):
        return False, "repo must be owner/name and the commit a hex hash"
    if repo not in (DEPLOY_SCRIPTS if scripts is None else scripts):
        hint = " (q-circle.toml names no GitHub owner, so no repo can match)" if scripts is None and not loopconfig.GITHUB_OWNER else ""
        return False, f"{repo} has no test_deploy in repo-registry.toml{hint}"
    try:
        head = api(f"repos/{repo}/commits/main")["sha"]
        full = api(f"repos/{repo}/commits/{sha}")["sha"]
        if head != full:
            return False, f"{sha[:8]} is not the head of main ({head[:8]}); deploy main's head or ask the wiki-agent"
        prs = api(f"repos/{repo}/commits/{full}/pulls")
        if not any(p.get("merged_at") for p in prs):
            return False, f"no merged pull request holds {full[:8]}"
        runs = api(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?head_sha={full}&event=push&branch=main")["workflow_runs"]
    except RuntimeError as e:
        return False, str(e)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:   # no gh, or an answer that is not what GitHub sends
        return False, f"cannot read {repo} on GitHub ({type(e).__name__}: {str(e)[:120]})"
    if not runs:
        return False, f"no push run of {WORKFLOW} on main for {full[:8]} yet"
    run = max(runs, key=lambda r: r.get("run_number", 0))
    if run.get("status") != "completed":
        return False, f"the push run of {WORKFLOW} on {full[:8]} is still {run.get('status')}"
    if run.get("conclusion") != "success":
        return False, f"the push run of {WORKFLOW} on main {full[:8]} is {run.get('conclusion')} (the PR run is not enough)"
    return True, f"{full[:8]} is main's head, merged, push run {run.get('conclusion')}"


# ------------------------------------------------------------------ commands
def cmd_check_deploy(a):
    key = "deploy-" + a.repo.replace("/", "_")
    ok, why = deploy_verdict(a.repo, a.sha)
    if ok:
        holder = acquire(key, a.me, reentrant=True)
        if holder:
            ok, why = False, f"{holder} holds the deploy lock for {a.repo}; wait for their `done`"
    audit({"op": "check-deploy", "repo": a.repo, "sha": a.sha, "by": a.me, "clear": ok, "why": why})
    print(("clear: " if ok else "wait: ") + why)
    if ok:
        print(f"run {DEPLOY_SCRIPTS[a.repo]} {a.sha}, then: clearance.py done {key} --as {a.me}")
    return 0 if ok else 1


def git_out(*args, cwd=ROOT):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout if r.returncode == 0 else (r.stderr or r.stdout)).rstrip("\n")


def cmd_consolidate(a):
    def result(ok, why):
        audit({"op": "consolidate", "session": a.session, "dry": a.dry_run, "clear": ok, "why": why})
        print(("clear: " if ok else "wait: ") + why)
        return 0 if ok else 1

    holder = acquire(CONSOLIDATE_LOCK, a.session)
    if holder:
        return result(False, f"{holder} is consolidating; try again in a minute")
    try:
        ok, why, tip, n = scope_check(a.session)
        if not ok or n == 0:
            return result(ok, why)
        sw = [sys.executable, str(ROOT / "scripts" / "session-worktree.py"), "consolidate", a.session]
        dry = subprocess.run(sw + ["--dry-run"], cwd=ROOT, capture_output=True, text=True)
        if dry.returncode != 0:
            return result(False, f"dry run exit {dry.returncode}: " + (dry.stdout + dry.stderr).strip()[-300:])
        if a.dry_run:
            return result(True, f"{n} path(s) in scope, no conflict predicted (dry run, nothing pushed)")
        ok, why, tip2, n2 = scope_check(a.session)   # the branch or the roster may have moved since the first check
        if not ok or tip2 != tip:
            return result(False, why if not ok else "the session branch moved during the check; run again")
        real = subprocess.run(sw, cwd=ROOT, capture_output=True, text=True)
        tail = (real.stdout + real.stderr).strip()[-400:]
        return result(real.returncode == 0, tail if real.returncode else f"consolidated {n} path(s): {tail.splitlines()[-1] if tail else ''}")
    finally:
        release(CONSOLIDATE_LOCK, a.session)


def scope_check(session):
    """(ok, reason, branch tip, number of paths). Every path any commit of session/<session> touches since origin/main
    must be inside the session's scope in the roster on origin/main (a commit that touches a path and a later one that
    reverts it is still checked: the net diff would hide it)."""
    rc, err = git_out("fetch", "-q", "origin")
    if rc != 0:
        return False, "cannot fetch origin: " + err[:160], None, 0
    roster = load_roster_origin()
    if roster is None:
        return False, f"cannot read {ROSTER_REL} from origin/main; ask the wiki-agent", None, 0
    s = roster.get(session)
    if not s:
        return False, f"{session} is not in {ROSTER_REL}; ask the wiki-agent", None, 0
    rc, tip = git_out("rev-parse", f"refs/heads/session/{session}")
    if rc != 0:
        return False, f"no branch session/{session}: {tip[:160]}", None, 0
    rc, names = git_out("log", "--no-renames", "--name-only", "--pretty=format:", "-z", f"origin/main..refs/heads/session/{session}")
    if rc != 0:
        return False, f"cannot read branch session/{session}: {names[:160]}", None, 0
    changed = sorted({n.strip("\n") for n in names.split("\0") if n.strip("\n")})
    if not changed:
        return True, "nothing to consolidate", tip, 0
    stray = outside_scope(changed, s.get("scope", []))
    if stray:
        return False, "paths outside the session's scope: " + ", ".join(stray[:6]) + "; ask the wiki-agent", tip, len(changed)
    return True, f"{len(changed)} path(s) in scope", tip, len(changed)


def cmd_done(a):
    ok = release(a.key, a.me)
    audit({"op": "done", "key": a.key, "by": a.me, "released": ok})
    if ok:
        print(f"released {a.key}")
        return 0
    print(f"nothing released: no live lock {a.key} held by {a.me} (check the key; locks expire after 30 minutes)")
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("check-deploy"); d.add_argument("repo"); d.add_argument("sha"); d.add_argument("--as", dest="me", required=True)
    c = sub.add_parser("consolidate"); c.add_argument("session"); c.add_argument("--dry-run", action="store_true")
    o = sub.add_parser("done"); o.add_argument("key"); o.add_argument("--as", dest="me", required=True)
    a = ap.parse_args(argv)
    if getattr(a, "me", None) is not None and not a.me.strip():
        print("--as needs the session name", file=sys.stderr)
        return 2
    if getattr(a, "session", None) is not None and not a.session.strip():
        print("consolidate needs the session name", file=sys.stderr)
        return 2
    return {"check-deploy": cmd_check_deploy, "consolidate": cmd_consolidate, "done": cmd_done}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
