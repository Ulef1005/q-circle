#!/usr/bin/env python3
"""Path-limited commit in one call: stage the named paths, check the index, commit only those paths.

  gcommit.py <message-file> <path> [<path> ...]      (run inside the repo, from any folder)

Why it exists: staging and committing blindly on a shared index can sweep another session's staged files into your
commit. This helper prevents accidental sweeps in a single call: it refuses sweeping paths, and it stops when the
index holds anything beside the named paths before or after staging.

Refuses: no message file or no path; a path that is `.`, `*`, `:/`, an option, or outside the repo; a message file
that does not exist or is empty; staged files other than the named paths before it starts (another session's work);
anything other than the named paths staged after `git add`; an index git cannot read. Commits with
`git commit -F <file> -- <paths>`, so the commit holds only those paths whatever else is in the index. A tracked
symlink is committed as the link. Never pushes, never amends, no bypass flag.
Exit: 0 committed (prints the short hash), 1 refused or git failed (reason on stderr), 2 usage.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = None   # the repository's top level, set in main(); every git call runs there, with root-relative paths


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT)


def die(msg, code=1):
    print(f"gcommit: {msg}", file=sys.stderr)
    return code


def staged():
    """Names in the index, or None when git cannot say (never read an error as an empty index)."""
    r = git("diff", "--cached", "--name-only", "-z")
    if r.returncode != 0:
        return None
    return {p for p in r.stdout.split("\0") if p}


def rel_to_root(p, cwd, root):
    """Root-relative form of a path given relative to cwd (or absolute), without following a symlink in the last part,
    so a tracked symlink is committed as the link. None when it leaves the repository."""
    full = os.path.normpath(p if os.path.isabs(p) else os.path.join(cwd, p))
    head, tail = os.path.split(full)
    r = os.path.relpath(os.path.join(os.path.realpath(head), tail), os.path.realpath(root))
    return None if r == ".." or r.startswith(".." + os.sep) else r


def main(argv):
    global ROOT
    if len(argv) < 3:
        return die("usage: gcommit.py <message-file> <path> [<path> ...]", 2)
    msg, paths = Path(argv[1]).resolve(), argv[2:]
    if not msg.is_file() or not msg.read_text(encoding="utf-8", errors="replace").strip():
        return die(f"message file {msg} is missing or empty")
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        return die("not inside a git repository")
    root = Path(top.stdout.strip()).resolve()
    ROOT = str(root)
    cwd = os.getcwd()
    rel = []
    for p in paths:
        if p.startswith("-") or p in (".", "./", "*", ":/") or p.strip("/.") == "":
            return die(f"refusing the sweeping or option-like path {p!r}: name each path")
        r = rel_to_root(p, cwd, str(root))
        if r is None or r == ".":
            return die(f"{p} is outside the repository or is its root")
        rel.append(r)
    before = staged()
    if before is None:
        return die("git could not read the index")
    if before:
        return die("the index already holds staged files (another session's work?): " + ", ".join(sorted(before)[:8])
                   + ". Unstage them with `git restore --staged` only if they are yours.")
    a = git("add", "--", *rel)
    if a.returncode != 0:
        return die("git add failed: " + a.stderr.strip())
    names = staged()
    if names is None:
        git("restore", "--staged", "--", *rel)
        return die("git could not read the index after staging")
    if not names:
        return die("nothing to commit in the named paths")
    allowed = set(rel)

    def inside(n):
        return any(n == a or n.startswith(a.rstrip("/") + "/") for a in allowed)

    stray = sorted(n for n in names if not inside(n))
    if stray:
        git("restore", "--staged", "--", *rel)
        return die("staging pulled in files outside the named paths: " + ", ".join(stray[:8]))
    c = git("commit", "-q", "-F", str(msg), "--", *rel)
    if c.returncode != 0:
        git("restore", "--staged", "--", *rel)
        return die("git commit failed (the pre-commit lint prints its errors below):\n" + (c.stdout + c.stderr).strip())
    h = git("rev-parse", "--short", "HEAD").stdout.strip()
    print(f"committed {h}: {len(names)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
