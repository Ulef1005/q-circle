"""Shared helpers for repo-status.py and session-worktree.py.

Registry: scripts/repo-registry.toml (override with $REPO_REGISTRY). Session worktrees live under
$Q_CIRCLE_WORKTREES (default from loopconfig.WORKTREES).
"""
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loopconfig

REGISTRY = Path(os.environ.get("REPO_REGISTRY") or HERE / "repo-registry.toml")
TASK_ROOT = Path(os.environ.get("Q_CIRCLE_WORKTREES") or loopconfig.WORKTREES).expanduser()
WORKSPACE = Path(os.environ.get("Q_CIRCLE_WORKSPACE") or loopconfig.WORKSPACE).expanduser()

# Config that a tampered worktree could use to make git run code. Applied to every git call we make
# against a worktree git directory, so even a poisoned config cannot fire.
SAFE = ["-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.sshCommand=false",
        "-c", "protocol.ext.allow=never"]


class Fail(Exception):
    pass


def load_registry():
    if not REGISTRY.exists():
        return {}, []
    try:
        data = tomllib.loads(REGISTRY.read_text())
    except (OSError, ValueError) as e:
        raise Fail(f"registry: cannot read {REGISTRY}: {e}") from None
    repos = {}
    for r in data.get("managed", []):
        r = dict(r)
        missing = [k for k in ("name", "path", "integration") if not r.get(k)]
        if missing:
            raise Fail(f"registry: {r.get('name', 'an entry')}: missing {', '.join(missing)}")
        if "kind" in r and r["kind"] != "app":
            raise Fail(f"registry: {r['name']}: unknown kind {r['kind']!r}")
        p = Path(r["path"]).expanduser()
        if not p.is_absolute():
            p = WORKSPACE / p
        r["path"] = str(p)
        repos[r["name"]] = r
    return repos, data.get("unmanaged", {}).get("names", [])


# No auto-maintenance inside the helpers: `git repack -d -l` treats objects held in an alternate (the task
# store) as already safe and deletes the local pack that duplicates them.
QUIET = ["-c", "gc.auto=0", "-c", "maintenance.auto=false"]


def git(*args, cwd=None, env=None, check=True, safe=True, text=True):
    cmd = ["git"] + QUIET + (SAFE if safe else []) + list(args)
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    p = subprocess.run(cmd, cwd=cwd, env=full_env, capture_output=True, text=text)
    if check and p.returncode != 0:
        raise Fail(f"git {' '.join(args)} failed in {cwd}: {(p.stderr or p.stdout).strip()}")
    return p


def out(*args, **kw):
    return git(*args, **kw).stdout.strip()


def common_dir(canonical):
    return Path(canonical) / ".git"


def write_json(path, data):
    """Atomically publish state so readers never see a partial JSON file."""
    temporary = path.with_suffix(path.suffix + ".new")
    temporary.write_text(json.dumps(data, indent=1))
    temporary.replace(path)
