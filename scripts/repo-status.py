#!/usr/bin/env python3
"""Drift gate for managed repos.

    ./scripts/repo-status.py              # local state, no network
    ./scripts/repo-status.py --fetch      # fetch origin first (needed to know "behind")
    ./scripts/repo-status.py --json
    ./scripts/repo-status.py --owners     # name the session that owns each finding (--by-owner groups by it)

Exit 1 when a BLOCK finding is open. Findings: dirty (uncommitted), unpushed (ahead of upstream),
behind (canonical checkout behind its upstream, after --fetch), stray (worktree or folder the registry does not know),
branch (canonical not on its integration branch, or worktreeConfig set), gate (a commit changing a gate file,
scripts/check.sh, scripts/pre-commit.sh, check.yml or a file in the registry entry's `gate_files`, without a
`Gate-Approved:` trailer, counted from the commit that added the GATE TABLE).

Session worktrees ($Q_CIRCLE_WORKTREES/session--<repo>--<name>, branch session/<name>, metadata
.meta/session--<repo>--<name>.json) are not plain checkouts: a dirty one is a BLOCK (dirty); a session branch
with commits git cherry cannot find on the integration branch is a WARN (unconsolidated, the orchestrator
consolidates); a consolidated branch that still exists is an INFO (session); session metadata whose worktree
is gone is a WARN (session).
"""
import argparse
import json
import os
import re
import sys
import tomllib

import repolib as R


def finding(repo, item, detail, level="block", owner=None):
    f = {"repo": repo, "item": item, "detail": detail, "level": level}
    if owner:
        f["owner"] = owner   # the session the finding was made from; stripped unless --owners
    return f


ROSTER = R.Path(os.environ.get("REPO_ROSTER", R.HERE / "session-roster.toml"))


def _real(p):
    return os.path.realpath(os.path.expanduser(str(p)))


def app_sessions():
    """The roster's `kind = "app"` sessions; a missing, broken or misshaped roster gives none."""
    try:
        data = tomllib.loads(ROSTER.read_text())
    except (OSError, ValueError):
        return []
    sessions = data.get("session") if isinstance(data, dict) else None
    if not isinstance(sessions, list):
        return []
    return [s for s in sessions if isinstance(s, dict) and s.get("kind") == "app" and isinstance(s.get("name"), str)]


def repo_owner(repo, repos, apps):
    """The roster session that owns a registry repo: an app session on its checkout (the one named like its
    app first), else an app session named like the repo, else `?`."""
    entry = repos.get(repo)
    if entry is not None and isinstance(entry.get("path"), str):
        here = _real(entry["path"])
        same = [s for s in apps if isinstance(s.get("checkout"), str) and _real(s["checkout"]) == here]
        for pick in (lambda s: s["name"] == s.get("app"), lambda s: s["name"] == repo, lambda s: True):
            hit = next((s for s in same if pick(s)), None)
            if hit:
                return hit["name"]
    return next((s["name"] for s in apps if s["name"] == repo), "?")


GATE_FILES = ("scripts/check.sh", "scripts/pre-commit.sh", ".github/workflows/check.yml",
              "scripts/bar-check.py", "scripts/red-check.py")  # the test-bar checkers
GATE_MARKER = "# GATE TABLE"
TRAILER = "Gate-Approved:"


def _plain_path(x):
    """A repo-relative file path written the one way git prints it: no pathspec magic, no `.`, `..`, `//` or end slash."""
    return (isinstance(x, str) and x == x.strip() and not x.startswith(":") and "\0" not in x
            and all(part not in ("", ".", "..") for part in x.split("/")))


def gate_trailer_findings(path, branch, name="repo", upstream=False, extra=()):
    """Gate changes without an owner's recorded approval.

    Counts from the first commit on `branch` that put the GATE TABLE marker into scripts/check.sh, that commit
    included: every commit from there that touches a gate file needs a `Gate-Approved:` trailer line, or a later
    commit whose `Gate-Approved:` line names its short SHA (the remedy for a commit already on the branch).
    Exempt are Dependabot's commits that change no gate file outside .github/workflows/, and the repo's very first commit: a repo made from the template starts with the
    gate it was given. A repo without the marker has no gate table yet and is not checked.

    `extra` is the registry's `gate_files`: the repo's further files that control its checks (a blocking commit hook,
    its script, a script that decides which checks run). They count like the gate files. A listed path that the
    branch does not hold as a regular file (missing, a directory, a symlink) is a WARN, so a typing error cannot
    silently unwatch a file; a listed directory is still watched whole meanwhile."""
    if not isinstance(extra, (list, tuple)) or not all(_plain_path(x) for x in extra):
        return [finding(name, "gate", "the registry's gate_files must be a list of plain repo-relative file paths")]
    ref = f"refs/heads/{branch}"
    if upstream and R.git("rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}", cwd=path, check=False,
                          safe=False).returncode == 0:
        ref = f"refs/remotes/origin/{branch}"  # after --fetch: what another session pushed counts too

    def git(*a):
        # Bytes, because a commit may be in any encoding. Without replace refs, which can hide a commit's parents.
        p = R.git("--no-replace-objects", *a, cwd=path, check=False, safe=False, text=False)
        if p.returncode:
            raise R.Fail(f"git {' '.join(a[:2])} failed: {p.stderr.decode(errors='replace').strip()[:120]}")
        return p.stdout.decode(errors="replace")
    fmt = "--format=%H%x1f%an%x1f%B%x1e"
    try:
        tip = git("rev-parse", "--verify", ref).strip()  # read once: a consolidation meanwhile cannot slip past
        # The branch's own line (first parents): each landing is one unit there, a fast-forwarded commit, a squash, or
        # a merge commit compared with its first parent, so a gate edit inside a merge counts, a branch forked before
        # the table and merged after it counts as its merge, and commits that were on the branch before the table
        # landed never do. Its message carries the trailer.
        starts = git("log", "--first-parent", "--reverse", "--format=%H", "-G", f"^{GATE_MARKER}", tip, "--",
                     "scripts/check.sh").split()
        if not starts:
            return [finding(name, "gate", "the registry lists gate_files, but scripts/check.sh has no GATE TABLE, so "
                                          "none is watched", "warn")] if extra else []
        start = starts[0]
        log = git("log", fmt, "-1", start) + git("log", "--first-parent", "--reverse", fmt, f"{start}..{tip}")
        watched = [f":(literal){f}" for f in (*GATE_FILES, *extra)]
        touched = set(git("log", "--first-parent", "--no-renames", "--format=%H", f"{start}..{tip}", "--",
                          *watched).split()) | {start}
        beyond_pins = set(git("log", "--first-parent", "--no-renames", "--format=%H", f"{start}..{tip}", "--",
                              *(w for w in watched if not w.startswith(":(literal).github/workflows/"))).split()) | {start}
        # The commit's own text: in a shallow clone, `git log` shows the oldest commit it has as one without a parent.
        # With a second root, a merge of unrelated histories could pass its own table off as the first one.
        roots = git("rev-list", "--max-parents=0", tip).split()
        if roots == [start] and not any(ln.startswith("parent ") for ln in
                                        git("cat-file", "commit", start).split("\n\n")[0].splitlines()):
            touched.discard(start)
        missing = []
        for f in extra:   # "<mode> <type> <id>\t<path>\0": a regular file at exactly that path; a git error blocks
            entry = git("ls-tree", "-z", tip, "--", f":(literal){f}")
            meta, _, found = entry.rstrip("\0").partition("\t")
            if found != f or meta.split(" ")[0] not in ("100644", "100755"):
                missing.append(f)
    except R.Fail as e:
        return [finding(name, "gate", f"cannot check the gate trailers: {e}")]
    msgs = {}
    for rec in log.split("\x1e"):
        if rec.strip():
            c, author, body = (rec.strip("\n").split("\x1f") + ["", ""])[:3]
            msgs[c] = (author, body)
    approvals = [ln for _, body in msgs.values() for ln in body.splitlines() if ln.startswith(TRAILER)]
    shown = ref.split("/", 2)[2]   # main, or origin/main after --fetch
    out = [finding(name, "gate", f"the registry's gate_files names {f}, which {shown} does not hold as a regular file", "warn")
           for f in missing]
    for c, (author, body) in msgs.items():
        if c not in touched:
            continue
        if ("dependabot" in author.lower() and c not in beyond_pins) or any(ln.startswith(TRAILER) for ln in body.splitlines()):
            continue
        if any(c[:7] in ln for ln in approvals):
            continue
        out.append(finding(name, "gate", f"{c[:9]} changes a gate file without a `{TRAILER}` trailer; add a commit "
                                         f"whose message has `{TRAILER} <date> <what was approved> ({c[:9]})`"))
    return out


GROUPS = ("github-private", "github-public")


def group_findings(r, upstream=False):
    """Check the registry's `group`: an unknown value is a WARN, and a `github-public` repo whose gate on the
    integration tip (origin's after --fetch) runs no private-names check (scripts/check.sh) or whose
    .github/workflows/check.yml uses no gitleaks action is a WARN. Comment lines do not count."""
    group = r.get("group")
    if group is None:
        return []
    name = r["name"]
    if group not in GROUPS:
        return [finding(name, "group", f"unknown group {group!r} (use one of {', '.join(GROUPS)})", "warn")]
    if group != "github-public":
        return []
    ref = f"refs/heads/{r['integration']}"
    if upstream and R.git("rev-parse", "--verify", "-q", f"refs/remotes/origin/{r['integration']}", cwd=r["path"],
                          check=False, safe=False).returncode == 0:
        ref = f"refs/remotes/origin/{r['integration']}"
    tip = R.git("rev-parse", "--verify", "-q", ref, cwd=r["path"], check=False, safe=False)
    if tip.returncode:
        return [finding(name, "group", f"cannot read {ref} to check the github-public gate", "warn")]
    sha = tip.stdout.strip()

    def live_lines(path):
        p = R.git("show", f"{sha}:{path}", cwd=r["path"], check=False, safe=False)
        return [ln for ln in p.stdout.splitlines() if not ln.lstrip().startswith("#")] if p.returncode == 0 else []
    out = []
    if not any(re.match(r"\s*step private", ln) for ln in live_lines("scripts/check.sh")):
        out.append(finding(name, "group", "github-public, but scripts/check.sh runs no `step private…` check", "warn"))
    if not any("uses:" in ln and "gitleaks/gitleaks-action" in ln for ln in live_lines(".github/workflows/check.yml")):
        out.append(finding(name, "group", "github-public, but .github/workflows/check.yml uses no gitleaks action", "warn"))
    return out


def check_repo(r, fetch):
    out = []
    path = r["path"]
    name = r["name"]
    if not (R.Path(path) / ".git").exists():
        return [finding(name, "stray", f"registered path {path} is not a git repo")]
    out += check_app(r)
    if fetch:
        p = R.git("fetch", "-q", "origin", cwd=path, check=False, safe=False)
        if p.returncode:
            out.append(finding(name, "behind", f"fetch failed: {p.stderr.strip()[:120]}", "warn"))
    out += gate_trailer_findings(path, r["integration"], name, upstream=fetch, extra=r.get("gate_files", []))
    out += group_findings(r, upstream=fetch)
    st = R.out("status", "--porcelain", cwd=path, safe=False)
    if st:
        out.append(finding(name, "dirty", f"{len(st.splitlines())} uncommitted path(s)"))
    cur = R.out("branch", "--show-current", cwd=path, safe=False)
    if cur != r["integration"]:
        out.append(finding(name, "branch", f"on '{cur}', integration branch is '{r['integration']}'"))
    if R.git("config", "--local", "--get", "extensions.worktreeconfig", cwd=path, check=False, safe=False).stdout.strip():
        out.append(finding(name, "branch", "extensions.worktreeConfig is set (task worktrees could carry config)"))
    # ahead / behind upstream for every local branch that has one; local branches with none are reported
    for line in R.out("for-each-ref", "--format=%(refname:short)|%(upstream:short)|%(upstream:track)", "refs/heads",
                      cwd=path, safe=False).splitlines():
        b, up, track = (line.split("|") + ["", ""])[:3]
        if b.startswith("session/"):
            continue
        if not up:
            if b != r["integration"] and not R.out("branch", "-r", "--contains", b, cwd=path, safe=False):
                out.append(finding(name, "unpushed", f"branch '{b}' is on no remote branch"))
            continue
        if "ahead" in track:
            out.append(finding(name, "unpushed", f"branch '{b}' {track}"))
        if "behind" in track and b == r["integration"] and fetch:
            out.append(finding(name, "behind", f"'{b}' {track}"))
    # session branches: consolidated by the orchestrator, so unconsolidated work is a WARN, not a BLOCK
    for b in R.out("for-each-ref", "--format=%(refname:short)", "refs/heads/session", cwd=path, safe=False).splitlines():
        n = ahead_count(path, b, r)
        if n:
            out.append(finding(name, "unconsolidated",
                               f"{b} is {n} commit(s) ahead of {r['integration']}, the orchestrator consolidates", "warn",
                               b.removeprefix("session/")))
        else:
            out.append(finding(name, "session", f"{b} is fully consolidated into {r['integration']} but still exists", "info",
                               b.removeprefix("session/")))
    if R.out("stash", "list", cwd=path, safe=False):
        out.append(finding(name, "dirty", "has stashed changes", "warn"))
    # worktrees of this repo
    for wt in worktrees(path):
        if wt == str(R.Path(path).resolve()):
            continue
        if not wt.startswith(str(R.TASK_ROOT.resolve())):
            out.append(finding(name, "stray", f"worktree outside {R.TASK_ROOT}: {wt}"))
    return out


def check_app(r):
    """q-circle standard files and placeholders, read only from the integration tip."""
    if r.get("kind") != "app":
        return []
    path, name = r["path"], r["name"]
    tip = R.out("rev-parse", "--verify", f"refs/heads/{r['integration']}^{{commit}}", cwd=path)
    files = R.git("ls-tree", "-r", "-z", tip, cwd=path).stdout.split("\0")
    blobs = {}
    for entry in files:
        if not entry:
            continue
        meta, filename = entry.split("\t", 1)
        _mode, kind, oid = meta.split()
        if kind == "blob":
            blobs[filename] = oid
    out = []
    # Leading NAME=value environment assignments are allowed (for example, passing a patterns file path).
    if not re.fullmatch(r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*scripts/check\.sh", r.get("checks") or ""):
        out.append(finding(name, "app-checks", "q-circle standard Repo & checks: checks must be scripts/check.sh, "
                                               "optionally preceded by NAME=value environment assignments"))
    if "scripts/check.sh" not in blobs:
        out.append(finding(name, "app-checks", "q-circle standard Repo & checks: scripts/check.sh is not tracked at integration tip"))
    if "CHANGELOG.md" not in blobs:
        out.append(finding(name, "app-changelog", "q-circle standard Maintenance: CHANGELOG.md is not tracked at integration tip"))
    # core.hooksPath is local config, never cloned: a repo that ships the user-docs hook must also enable it.
    if any(f.startswith(".githooks/") for f in blobs):
        # --local: the repo's own setting, not R.SAFE's command-line core.hooksPath=/dev/null override
        hooks = R.git("config", "--local", "--get", "core.hooksPath", cwd=path, check=False).stdout.strip()
        if hooks != ".githooks":
            out.append(finding(name, "app-docs-hook", "q-circle standard Repo & checks: .githooks/ is tracked but not enabled; "
                                                      "run git config core.hooksPath .githooks", "warn"))
    # Only the template's own vocabulary (__APP_*__): build tokens such as __ASSET_VERSION__ or
    # bundler annotations such as __PURE__ are not leftovers. One git grep over the tip (-I skips binary files);
    # each output line is "<tip>:<file>\0<match>". Exit 1 means no match.
    grep = R.git("grep", "-I", "-o", "-z", "-E", r"__APP_[A-Z_]*__", tip, "--", cwd=path, check=False,
                 env={"LC_ALL": "C"}).stdout   # bytes, not characters: the same matches on macOS and Linux
    matches = {}
    for line in grep.splitlines():
        where, _, token = line.partition("\0")
        filename = where.removeprefix(tip + ":")
        if token:
            matches.setdefault(filename, set()).add(token)
    for filename in sorted(matches):
        out.append(finding(name, "app-placeholder",
                           f"q-circle standard template placeholders: {filename}: {', '.join(sorted(matches[filename]))}"))
    return out


def ahead_count(path, branch, r):
    """Commits of `branch` that git cherry cannot find (patch-equivalence) on the integration branch."""
    p = R.git("cherry", r["integration"], branch, cwd=path, check=False, safe=False)
    if p.returncode != 0:
        return 1   # unknown counts as unfinished, never as "fully consolidated"
    return sum(l.startswith("+") for l in p.stdout.splitlines())


def session_repo(dirname, repos):
    """(repo, name) for 'session--<repo>--<name>', or (None, None). Longest repo name wins."""
    rest = dirname[len("session--"):]
    for n in sorted(repos, key=len, reverse=True):
        if rest.startswith(n + "--") and len(rest) > len(n) + 2:
            return n, rest[len(n) + 2:]
    return None, None


def admin_dir(gp, wt):
    """The worktree's admin dir in the canonical .git, found from the canonical side (not the worktree's .git file)."""
    target = str((R.Path(wt) / ".git").resolve())
    base = R.Path(gp) / ".git" / "worktrees"
    for d in sorted(base.iterdir()) if base.exists() else []:
        try:
            if str(R.Path((d / "gitdir").read_text().strip()).resolve()) == target:
                return d
        except OSError:
            continue
    return None


def local_checkout(r):
    """A repo's canonical path when it exists as a directory, else None."""
    if not R.Path(r["path"]).is_dir():
        return None
    return R.Path(r["path"])


def check_session_dir(d, repos):
    repo, sname = session_repo(d.name, repos)
    if repo is None:
        return [finding("-", "stray", f"{d} is not a session worktree of a managed repo")]
    gp = local_checkout(repos[repo])
    if gp is None:
        return [finding(repo, "stray", f"{d} is named for {repo}, which has no local checkout")]
    if not (gp / ".git").exists():
        return [finding(repo, "stray", f"{d} is named for {repo}, whose checkout {gp} is not a git repo")]
    if str(d.resolve()) not in worktrees(gp):
        return [finding(repo, "stray", f"{d} is not a registered git worktree", owner=sname)]
    out = []
    if not (R.TASK_ROOT / ".meta" / f"{d.name}.json").exists():
        out.append(finding(repo, "stray", f"{d} has no session metadata", "warn", sname))
    gd = admin_dir(gp, d)
    if gd is None:
        return out + [finding(repo, "stray", f"session {sname}: cannot find the admin dir of {d}", "warn", sname)]
    p = R.git(*R.SAFE, "--git-dir", str(gd), "--work-tree", str(d), "status", "--porcelain", check=False, safe=False)
    if p.returncode:
        out.append(finding(repo, "dirty", f"session {sname} ({d.name}): git status failed: {p.stderr.strip()[:120]}",
                           owner=sname))
    elif p.stdout.strip():
        out.append(finding(repo, "dirty", f"session {sname} ({d.name}): {len(p.stdout.strip().splitlines())} uncommitted path(s)",
                           owner=sname))
    return out


def worktrees(path):
    res = []
    for l in R.out("worktree", "list", "--porcelain", cwd=path, safe=False).splitlines():
        if l.startswith("worktree "):
            res.append(str(R.Path(l[9:]).resolve()))
    return res


def check_task_root(repos):
    out = []
    if not R.TASK_ROOT.exists():
        return out
    for file in sorted((R.TASK_ROOT / ".meta").glob("session--*.json")):
        stem = file.name.removesuffix(".json")
        repo, sname = session_repo(stem, repos)
        if repo is not None and not (R.TASK_ROOT / stem).is_dir():
            out.append(finding(repo, "session", f"session {sname}: metadata {file.name} but its worktree is gone", "warn", sname))
    for d in sorted(R.TASK_ROOT.iterdir()):
        if d.name.startswith(".") or not d.is_dir():
            continue
        try:
            if d.name.startswith("session--"):
                out += check_session_dir(d, repos)
            else:
                out += check_plain_dir(d, repos)
        except R.Fail as e:
            out.append(finding("-", "stray", f"{d}: git failed, folder not checked: {str(e)[:160]}"))
    return out


def check_plain_dir(d, repos):
    """A `<repo>--<name>` folder under the worktree root: a worktree sessions made with plain `git worktree add`."""
    repo = next((n for n in sorted(repos, key=len, reverse=True) if d.name.startswith(n + "--")), None)
    if repo is None:
        return [finding("-", "stray", f"{d} is not a worktree of a managed repo")]
    gp = local_checkout(repos[repo])
    if gp is None:
        return [finding(repo, "stray", f"{d} is named for {repo}, which has no local checkout")]
    if not (gp / ".git").exists():
        return [finding(repo, "stray", f"{d} is named for {repo}, whose checkout {gp} is not a git repo")]
    if str(d.resolve()) not in worktrees(gp):
        return [finding(repo, "stray", f"{d} is not a registered git worktree")]
    gd = admin_dir(gp, d)
    if gd is None:
        return [finding(repo, "dirty", f"worktree {d.name}: cannot find its admin dir, so its status is unknown")]
    p = R.git(*R.SAFE, "--git-dir", str(gd), "--work-tree", str(d), "status", "--porcelain", check=False, safe=False)
    if p.returncode:
        return [finding(repo, "dirty", f"worktree {d.name}: git status failed: {p.stderr.strip()[:120]}")]
    if p.stdout.strip():
        return [finding(repo, "dirty", f"worktree {d.name}: {len(p.stdout.strip().splitlines())} uncommitted path(s)")]
    # A detached HEAD is on no branch, so the per-branch checks never see its commits.
    head = R.git(*R.SAFE, "--git-dir", str(gd), "--work-tree", str(d), "rev-parse", "--abbrev-ref", "HEAD", check=False, safe=False)
    if head.stdout.strip() == "HEAD":
        sha = R.git(*R.SAFE, "--git-dir", str(gd), "--work-tree", str(d), "rev-parse", "HEAD", check=False, safe=False).stdout.strip()
        if not sha or not R.out("branch", "-r", "--contains", sha, cwd=gp, safe=False):
            return [finding(repo, "unpushed", f"worktree {d.name}: detached HEAD with commits on no remote branch")]
    return []


def check_unregistered(repos, unmanaged):
    out = []
    reg = {R.Path(r["path"]).name for r in repos.values()}
    own = {p.resolve() for p in (R.TASK_ROOT, R.loopconfig.REVIEWS, R.loopconfig.STATE)}   # the scripts' own folders
    if not R.WORKSPACE.is_dir():
        return [finding("-", "stray", f"the workspace folder {R.WORKSPACE} does not exist (q-circle.toml)", "warn")]
    for d in sorted(R.WORKSPACE.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        if d.name in reg or d.name in unmanaged or d.resolve() in own:
            continue
        out.append(finding("-", "stray", f"{d.name} is in {R.WORKSPACE} but in neither list of the registry", "warn"))
    for n in unmanaged:
        d = R.WORKSPACE / n
        if (d / ".git").exists():
            st = R.out("status", "--porcelain", cwd=d, safe=False)
            if st:
                out.append(finding(n, "dirty", f"unmanaged repo has {len(st.splitlines())} modified path(s)", "info"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fetch", action="store_true", help="fetch origin before comparing")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--owners", action="store_true", help="add the owning session to every finding")
    ap.add_argument("--by-owner", action="store_true", help="group the text output by owner (implies --owners)")
    a = ap.parse_args()
    a.owners = a.owners or a.by_owner
    repos, unmanaged = R.load_registry()
    findings = []
    if not R.REGISTRY.exists() or (not repos and not unmanaged):
        findings.append(finding("-", "registry",
                                "no repo-registry.toml: copy scripts/repo-registry.toml.example and edit it", "info"))
    for r in repos.values():
        findings += check_repo(r, a.fetch)
    findings += check_task_root(repos)
    findings += check_unregistered(repos, unmanaged)
    blocking = [f for f in findings if f["level"] == "block"]
    if a.owners:
        apps = app_sessions()
        findings = [dict(f, owner=f.get("owner") or repo_owner(f["repo"], repos, apps)) for f in findings]
    else:
        findings = [{k: v for k, v in f.items() if k != "owner"} for f in findings]
    if a.json:
        print(json.dumps(findings, indent=1))
    else:
        owners = [None]
        if a.by_owner:
            owners = sorted({f["owner"] for f in findings}, key=lambda o: (o == "?", o))
        for o in owners:
            if o is not None:
                print(f"== owner: {o} ==")
            for lv in ("block", "warn", "info"):
                for f in [x for x in findings if x["level"] == lv and (o is None or x["owner"] == o)]:
                    tag = f"  [owner: {f['owner']}]" if a.owners and lv in ("block", "warn") else ""
                    print(f"{lv.upper():8} {f['repo']:16} {f['item']:9} {f['detail']}{tag}")
        print(f"\n{len(blocking)} blocking, {sum(f['level']=='warn' for f in findings)} warning(s).")
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    try:
        main()
    except R.Fail as e:
        print(f"repo-status: {e}", file=sys.stderr)
        sys.exit(2)
