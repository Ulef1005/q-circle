#!/usr/bin/env python3
"""Session handoffs: the template check and the close stamp.

    python3 scripts/handoff.py check [FILE ...]      # template check; all of wiki/handoffs/ by default
    python3 scripts/handoff.py stamp FILE            # fill `written:` (now) and `base:` (origin/main)
    python3 scripts/handoff.py stamp FILE --from-git # backfill both from the last origin/main commit of FILE
    python3 scripts/handoff.py read NAME             # the handoff from origin/main, its age, commits since `base:`
    python3 scripts/handoff.py read NAME --status    # only the age and commit report (the handoff is already in context)
    python3 scripts/handoff.py threads NAME          # each open thread checked against GitHub and git; report only
    python3 scripts/handoff.py state NAME            # the derivable State facts from gh and git, to paste at the top of ## State

A handoff lives at wiki/handoffs/<session-name>-handoff.md, one per session name, overwritten at
each close. `check` is the template check; `stamp` is what the stop-agent skill calls, so `written:`
and `base:` are never typed by hand. `read` is what the start-agent, project-open and handoff-read
skills run: it prints the handoff from origin/main, then its age and the commits that touched the
session's project and app pages since `base:`, and warns on an old handoff and on later commits.
"""
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loopconfig  # noqa: E402

ROOT = loopconfig.REPO


def checkout_dir(value):
    """The folder of a session's `checkout`: ~ is allowed, a relative path is under the workspace folder."""
    return os.path.join(loopconfig.WORKSPACE, os.path.expanduser(value))

HANDOFF_DIR = "wiki/handoffs"
AGE_LIMIT_DAYS = 14                            # an older handoff gets a warning to check its State section
# A session name that is not a project slug: {"alias": "project-slug"}. Empty by default; add yours here.
SESSION_ALIASES = {}
# Standing sessions that need no project page (the orchestrator, "the wiki-agent").
STANDING_SESSIONS = {"wiki-agent"}
ROLES_DIR = "roles"   # role pages <role>.md, variations <role>/<app>/<role>-<app>.md

NAME_RE = re.compile(r"^([a-z0-9][a-z0-9-]*)-handoff\.md$")
SECTIONS = ["## Summary", "## Read First", "## State", "## Open Threads", "## Next Steps"]
OPTIONAL_TAIL = ["## Do Not Touch", "## Change History"]
REQUIRED_FM = {"type": "handoff", "publish": "false", "status": "reference-only"}
WRITTEN_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})$")   # git writes Z on a UTC clock
START_PROMPT_PAGES = ("CLAUDE.md", "roles/")


def _type_of(path):
    try:
        head = path.read_text(encoding="utf-8")[:600]
    except OSError:
        return None
    m = re.search(r"^type:\s*(\S+)", head, re.M)
    return m.group(1) if m else None


def role_sessions(root=ROOT):
    """Role sessions, `<app>-<role>` -> (role, app, variation path): a session whose own role is a role page.

    Derived from the variations: every `roles/<role>/<app>/<role>-<app>.md` whose role page and app page
    (`wiki/apps/<app>-app.md`) exist names the session `<app>-<role>` (reading-list-marketing). Its
    role sentence is the variation's § Role Sentence; its status is the app page's."""
    root, out = Path(root), {}
    for role_page in sorted((root / ROLES_DIR).glob("*.md")):
        role = role_page.stem
        for var in sorted((root / ROLES_DIR / role).glob(f"*/{role}-*.md")):
            app = var.parent.name
            if var.stem == f"{role}-{app}" and (root / "wiki" / "apps" / f"{app}-app.md").is_file():
                out[f"{app}-{role}"] = (role, app, var)
    return out


def known_sessions(root=ROOT):
    """Session names a handoff may carry: project slugs, app slugs, role sessions, standing sessions and aliases."""
    root = Path(root)
    wiki = root / "wiki"
    names = set(SESSION_ALIASES) | STANDING_SESSIONS | set(role_sessions(root))
    for folder in ("projects", "projects/completed", "projects/abandoned"):
        names |= {p.stem for p in (wiki / folder).glob("*.md") if _type_of(p) == "project"}
    names |= {p.stem[:-len("-app")] for p in (wiki / "apps").glob("*-app.md")}
    return names


def parse_fm(text):
    """The flat `key: value` lines of a frontmatter block, and the body; (None, text) without one."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text
    fm = {}
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            return fm, "\n".join(lines[i + 1:])
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            fm[m.group(1)] = m.group(2).strip().strip("\"'")
    return None, text


def check(path, fm, body, known, today=None, roles=frozenset()):
    """Findings for one handoff as (severity, message). Location, name and frontmatter are errors;
    the body's shape is a warning, so a handoff written before the template only warns until its next close.
    `roles`: the role-session names (role_sessions()); only they may carry `role:` in place of `project:`."""
    out = []
    today = today or datetime.date.today()
    m = NAME_RE.match(path.name)
    if not m:
        return [("error", "file name must be `<session-name>-handoff.md`, lowercase with hyphens")]
    name = m.group(1)
    if name not in known:
        out.append(("error", f"`{name}` is no known session (project, app, role session or alias)"))
    for k, v in REQUIRED_FM.items():
        if fm.get(k, "").lower() != v:
            out.append(("error", f"frontmatter `{k}: {v}` required (found `{fm.get(k, '')}`)"))
    if fm.get("session") != name:
        out.append(("error", f"frontmatter `session: {name}` required (found `{fm.get('session', '')}`)"))
    if "handoff" not in re.findall(r"[\w-]+", fm.get("tags", "")):
        out.append(("error", "frontmatter `tags:` must include `handoff`"))
    if not fm.get("project") and not (name in roles and fm.get("role")):
        out.append(("error", "frontmatter `project:` (link to the project page) required, "
                    "or `role:` (link to the role variation) for a role session"))
    written, base, created = fm.get("written", ""), fm.get("base", ""), fm.get("created", "")
    if not WRITTEN_RE.match(written):
        out.append(("error", "frontmatter `written:` must be an ISO date-time with timezone, set by `handoff.py stamp`"))
    else:
        day = written[:10]
        if day > today.isoformat():
            out.append(("error", f"`written: {written}` is in the future"))
        if created and day < created:
            out.append(("error", f"`written: {written}` is before `created: {created}`"))
    if not re.fullmatch(r"[0-9a-f]{7,40}", base):
        out.append(("error", "frontmatter `base:` must be the short id of the main commit seen at close"))

    heads = [l.rstrip() for l in body.split("\n") if l.startswith("## ")]
    order = [next((s for s in SECTIONS + OPTIONAL_TAIL if h == s or h.startswith(s + " ")), None) for h in heads]
    if [s for s in order if s in SECTIONS] != SECTIONS or None in order:
        out.append(("warning", "sections must be " + ", ".join(SECTIONS) + ", then optionally "
                    + ", ".join(OPTIONAL_TAIL) + ", in this order"))
    elif [s for s in order if s] != sorted((s for s in order if s), key=(SECTIONS + OPTIONAL_TAIL).index):
        out.append(("warning", "sections out of order"))
    first = re.search(r"^## Read First\s*\n+(- .*)", body, re.M)
    if not first or not any(p in first.group(1) for p in START_PROMPT_PAGES):
        out.append(("warning", "the first Read First line must link the role's Start Prompt"))
    return out


def check_tree(root=ROOT, today=None):
    """Findings for every handoff file in the handoff folder, as (path, severity, message)."""
    known, roles = known_sessions(root), set(role_sessions(root))
    out = []
    for p in sorted((root / HANDOFF_DIR).glob("*-handoff.md")):
        fm, body = parse_fm(p.read_text(encoding="utf-8"))
        if fm is None:
            out.append((p, "error", "no frontmatter block"))
            continue
        out.extend((p, sev, msg) for sev, msg in check(p, fm, body, known, today, roles))
    return out


def git(*args, cwd=ROOT):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout.strip()


def set_fields(text, fields):
    """Set frontmatter fields in place (after `created:` when new), keeping every other line."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise SystemExit("no frontmatter block: the file must start with `---`")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise SystemExit("unterminated frontmatter block")
    for key, val in fields.items():
        line = f'{key}: "{val}"' if key == "written" else f"{key}: {val}"
        idx = next((i for i in range(1, end) if lines[i].startswith(key + ":")), None)
        if idx is not None:
            lines[idx] = line
        else:
            after = max((i for i in range(1, end) if lines[i].startswith(("base:", "written:", "created:"))),
                        default=end - 1)
            lines.insert(after + 1, line)
            end += 1
    return "\n".join(lines)


def stamp(path, from_git=False, root=ROOT):
    path, root = Path(path).resolve(), Path(root).resolve()
    if not path.is_relative_to(root):
        raise SystemExit(f"{path} is outside the repo {root}")
    try:
        ok = subprocess.run(["git", "-C", str(root), "fetch", "-q", "origin"], timeout=15,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok:
        print("handoff.py: fetch failed; base is the last fetched origin/main", file=sys.stderr)
    try:
        if from_git:
            # Backfill only, for a file not yet moved: a moved file's last commit is the move, not its close.
            rel = path.relative_to(root)
            out = git("log", "-1", "--format=%h %cI", "origin/main", "--", str(rel), cwd=root)
            if not out:
                raise SystemExit(f"no origin/main commit touches {rel}")
            base, written = out.split(" ", 1)
        else:
            written = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            base = git("rev-parse", "--short", "origin/main", cwd=root)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"git failed: {(exc.stderr or exc.stdout or '').strip() or exc}")
    path.write_text(set_fields(path.read_text(encoding="utf-8"), {"written": written, "base": base}), encoding="utf-8")
    print(f"{path.relative_to(root)}: written {written}, base {base}")


def _show(root, rel):
    r = subprocess.run(["git", "-C", str(root), "show", f"origin/main:{rel}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 and r.stdout.strip() else None


def _fm_link(value):
    m = re.search(r"\]\(([^)\s]+)\)", value or "")
    return m.group(1) if m else None


def read(name, root=ROOT, now=None, fetch=True, status_only=False):
    """Report for one session's handoff as (exit code, text). 0 found, 1 none on origin/main."""
    root = Path(root).resolve()
    stale = False
    if fetch:
        try:
            stale = subprocess.run(["git", "-C", str(root), "fetch", "-q", "origin"], timeout=15,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0
        except (OSError, subprocess.SubprocessError):
            stale = True
    name = name.strip().lower()
    candidates = [name] + sorted(s for s, slug in SESSION_ALIASES.items() if slug == name)
    text = None
    for cand in candidates:
        text = _show(root, f"{HANDOFF_DIR}/{cand}-handoff.md")
        if text:
            name = cand
            break
    if not text:
        return 1, (f"no handoff for `{name}` on origin/main (looked in {HANDOFF_DIR}/); "
                   "a first session for this name starts without one"
                   + ("\nWARNING: git fetch failed, so a newer handoff may exist on GitHub" if stale else ""))
    rel = f"{HANDOFF_DIR}/{name}-handoff.md"
    fm, _ = parse_fm(text)
    fm = fm or {}
    now = now or datetime.datetime.now().astimezone()
    lines, warn = [f"handoff: {rel} (origin/main)"], []
    if stale:
        warn.append("git fetch failed: this is the last state this computer has seen, and may be old")
    written = fm.get("written", "")
    try:
        when = datetime.datetime.fromisoformat(written)
        if when.tzinfo is None:
            when = when.astimezone()  # a hand-typed date or time without an offset: local time
    except ValueError:
        when = None
    if when is None:
        out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%cI", "origin/main", "--", rel],
                             capture_output=True, text=True).stdout.strip()
        when = datetime.datetime.fromisoformat(out) if out else None
        if when:
            lines.append(f"written: not stamped; last commit {when.isoformat(timespec='minutes')}")
    if when:
        days = (now - when).total_seconds() / 86400
        lines.append(f"age: {days:.1f} days (written {when.isoformat(timespec='minutes')})")
        if days > AGE_LIMIT_DAYS:
            warn.append(f"older than {AGE_LIMIT_DAYS} days: check the State section against the project and GitHub")
    base = fm.get("base", "")
    pages = []
    for key in ("project", "role", "app"):
        link = _fm_link(fm.get(key))
        if link:
            pages.append(str((Path(rel).parent / link).as_posix()))
    pages = [str(Path(os.path.normpath(p)).as_posix()) for p in pages]
    if base and pages:
        log = subprocess.run(["git", "-C", str(root), "log", "--format=%h %aI %s", f"{base}..origin/main", "--", *pages],
                             capture_output=True, text=True)
        if log.returncode == 0:
            commits, earlier = [], []
            for c in log.stdout.splitlines():
                parts = c.split(" ", 2)
                if len(parts) < 3:
                    continue
                try:
                    authored = datetime.datetime.fromisoformat(parts[1])
                except ValueError:
                    authored = None
                entry = f"{parts[0]} {parts[2]}"
                # Authored before the handoff: usually the session's own pre-close work, but a rebased commit
                # of another session keeps its author date too, so it is listed, not hidden.
                (earlier if when and authored and authored <= when else commits).append(entry)
            lines.append(f"since base {base}: {len(commits)} commit(s) authored after the handoff touched {', '.join(pages)}")
            if commits:
                warn.append(f"pages changed after the handoff was written: git log {base}..origin/main -- "
                            + " ".join(pages))
                lines.extend("  " + (c if len(c) <= 100 else c[:99] + "…") for c in commits[:10])
                if len(commits) > 10:
                    lines.append(f"  … and {len(commits) - 10} more")
            if earlier:
                lines.append(f"  {len(earlier)} more authored before the handoff (likely this session's own work):")
                lines.extend("  (before) " + (c if len(c) <= 90 else c[:89] + "…") for c in earlier[:5])
        else:
            warn.append(f"base {base} is not in this clone; cannot count commits since")
    elif not base:
        lines.append("base: not stamped (handoff written before the template)")
    else:
        lines.append("no `project:`, `role:` or `app:` link in the frontmatter; commits since base not counted")
    footer = "--- handoff.py read ---\n" + "\n".join(lines + [f"WARNING: {w}" for w in warn])
    report = footer if status_only else text.rstrip("\n") + "\n\n" + footer
    return 0, report


STATE_BEGIN = "<!-- state: generated by scripts/handoff.py state -->"
STATE_END = "<!-- /state -->"


def _run(args, cwd=None):
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):   # a missing gh or git binary, a folder that is gone, no network
        return 127, ""
    return r.returncode, r.stdout.strip()


def state_block(name, now=None, run=_run, roster=None):
    """The facts of a session's State that git and GitHub already know: this repo's main, the session branch against
    it, and for an app session (an entry in scripts/session-roster.toml) its repo's main, open pull requests,
    milestones and unpushed or dirty worktrees. The session writes only what no tool knows around this block."""
    import tomllib
    if roster is None:
        roster = {}
        try:
            with open(ROOT / "scripts" / "session-roster.toml", "rb") as f:   # copy of session-roster.toml.example
                roster = {x["name"]: x for x in tomllib.load(f).get("session", [])}
        except (OSError, ValueError, KeyError, TypeError) as e:   # missing is normal; broken is said
            if not isinstance(e, FileNotFoundError):
                print(f"handoff.py: session-roster.toml cannot be read ({e}); the app's facts are left out", file=sys.stderr)
            roster = {}
    s = roster.get(name, {})
    now = now or datetime.datetime.now().astimezone()
    out = [STATE_BEGIN, f"Generated {now.strftime('%Y-%m-%d %H:%M')}; re-read from the sources, never edit by hand.", ""]
    run(["git", "fetch", "-q", "origin"], ROOT)   # best effort; a failure shows as a stale hash, not a crash
    rc, head = run(["git", "rev-parse", "--short", "origin/main"], ROOT)
    label = loopconfig.REPO_NAME
    out.append(f"- **{label} main:** `{head}`." if rc == 0 and head else f"- **{label} main:** unavailable (git could not read origin/main).")
    rc, ahead = run(["git", "rev-list", "--count", f"origin/main..session/{name}"], ROOT)
    if rc == 0 and ahead not in ("", "0"):
        out.append(f"- **{label} session branch `session/{name}`:** {ahead} commit(s) not on main (consolidate before the session ends).")
    gh, checkout = s.get("github"), s.get("checkout")
    if gh:
        rc, sha = run(["gh", "api", f"repos/{gh}/commits/main", "--jq", ".sha[0:8]"])
        out.append(f"- **{gh} main:** `{sha}`." if rc == 0 and sha else f"- **{gh} main:** unavailable (gh failed).")
        rc, prs = run(["gh", "pr", "list", "-R", gh, "--state", "open", "--json", "number,title,isDraft",
                       "--jq", r'.[] | "#\(.number) \(.title)" + (if .isDraft then " (draft)" else "" end)'])
        out.append(("- **Open PRs:** " + ("; ".join(prs.splitlines()) if prs else "none") + ".") if rc == 0
                   else "- **Open PRs:** unavailable (gh failed).")
        rc, ms = run(["gh", "api", f"repos/{gh}/milestones?state=open&sort=due_on", "--jq",
                      r'.[] | "\(.title | split(" ")[0]) \(.open_issues)/\(.closed_issues)"'])
        if rc != 0:
            out.append("- **Milestones (open/closed):** unavailable (gh failed).")
        elif ms:
            out.append("- **Milestones (open/closed):** " + ", ".join(ms.splitlines()) + ".")
    if checkout:
        co = checkout_dir(checkout)
        rc, wt = run(["git", "worktree", "list", "--porcelain"], co) if os.path.isdir(co) else (1, "")
        pending = []
        if rc != 0:
            out.append(f"- **Worktrees with unpushed or uncommitted work:** unavailable ({checkout} cannot be read).")
        for block in wt.split("\n\n") if rc == 0 else []:
            path = next((l[9:] for l in block.splitlines() if l.startswith("worktree ")), None)
            br = next((l[18:] for l in block.splitlines() if l.startswith("branch refs/heads/")), None)
            if not path or not os.path.isdir(path):
                continue   # a worktree whose folder is gone
            if not br:     # detached HEAD
                _, dirty = run(["git", "status", "--short"], path)
                if dirty:
                    pending.append(f"`{os.path.basename(path)}` (detached HEAD, dirty)")
                continue
            rc_d, dirty = run(["git", "status", "--short"], path)
            if rc_d != 0:
                pending.append(f"`{br}` (status unreadable)")
                continue
            rc_u, ahead = run(["git", "rev-list", "--count", f"{br}@{{u}}..{br}"], co)   # not yet on the branch's own upstream
            if br == "main":   # main has an upstream: unpushed commits on it count like any branch's
                parts = ([f"{ahead} unpushed"] if rc_u == 0 and ahead not in ("", "0") else []) + (["dirty"] if dirty else [])
                if parts:
                    pending.append(f"`main` ({', '.join(parts)})")
                continue
            if rc_u != 0:   # no upstream: never pushed
                rc_n, n = run(["git", "rev-list", "--count", "origin/main.." + br], co)
                if rc_n != 0:
                    pending.append(f"`{br}` (cannot compare with origin/main)")
                elif n not in ("", "0"):
                    pending.append(f"`{br}` (not pushed, {n} ahead of main{', dirty' if dirty else ''})")
                elif dirty:
                    pending.append(f"`{br}` (dirty)")
            elif ahead not in ("", "0") or dirty:
                pending.append(f"`{br}` ({ahead} unpushed{', dirty' if dirty else ''})")
        if rc == 0:
            out.append("- **Worktrees with unpushed or uncommitted work:** " + (", ".join(pending) if pending else "none") + ".")
    out.append(STATE_END)
    return "\n".join(out)


def load_roster():
    """{session name: entry} from scripts/session-roster.toml (a copy of session-roster.toml.example); {} when missing."""
    import tomllib
    try:
        with open(ROOT / "scripts" / "session-roster.toml", "rb") as f:
            return {x["name"]: x for x in tomllib.load(f).get("session", [])}
    except FileNotFoundError:
        return {}


_REF_RE = re.compile(r"(?P<repo>[\w.-]+/[\w.-]+)#(?P<en>\d+)(?![A-Za-z0-9])|#(?P<bn>\d+)(?![A-Za-z0-9])")
_CHAIN_GAP_RE = re.compile(r"[ \t]*(?:,|&|\band\b|\bor\b)[ \t]*(?:(?:pull request|PR|issue)\s+)?", re.I)
_KEYWORD_RE = re.compile(r"(?<![\w-])(?:pull request|PR|issue) +$", re.I)
_WORD_RE = re.compile(r"[^\W\d_][\w-]*")


def _repo_before(text, i, known, default):
    """The repo a bare number at text[i:] belongs to: walk back from i over spaces and `: , ( * _` on the same line.
    Only the item's first line can give the default: a number on a wrapped line may belong to a word above it."""
    ls = text.rfind("\n", 0, i) + 1
    j = i
    while j > ls and text[j - 1] in " :,(*_":
        j -= 1
    if j == ls:
        return default if ls == 0 else None
    skipped = text[j:i]
    k = j
    if k - 2 >= ls and text[k - 2] in "'’" and text[k - 1] in "sS":
        k -= 2   # a possessive: `Reading's`
    token = re.search(r"[\w-]*$", text[ls:k]).group(0)
    m = _WORD_RE.search(token)   # the leftmost full word of the run: `3d-print` is `d-print`
    word = m.group(0).lower() if m else None
    if ":**" in skipped or "**:" in skipped:   # the end of the thread label, `**Label:**` or `**Label**:`
        if not word:
            return default
        if word in known:
            return known[word]
        return None if "-" in word else default   # `**my-notes:**` names a repo outside the roster
    return known.get(word) if word else None


def _thread_refs(text, known, default):
    """Refs of one open-thread item in text order: ('issue', repo or None, num) and ('sha'|'branch', token)."""
    refs = []

    def add(ref):
        if ref not in refs:
            refs.append(ref)
    prev_end, prev_repo = None, None
    for m in _REF_RE.finditer(text):
        if m.group("repo"):
            repo, num = m.group("repo"), m.group("en")
        else:
            num = m.group("bn")
            if prev_end is not None and _CHAIN_GAP_RE.fullmatch(text, prev_end, m.start()):
                repo = prev_repo   # a chain: `#5, #6`, `PR #5 and PR #6`
            else:
                ls = text.rfind("\n", 0, m.start()) + 1
                kw = _KEYWORD_RE.search(text[ls:m.start()])
                repo = _repo_before(text, ls + kw.start() if kw else m.start(), known, default)
        add(("issue", repo, num))
        prev_end, prev_repo = m.end(), repo
    for tok in re.findall(r"`([^`]+)`", text):
        tok = tok.strip()
        if re.fullmatch(r"[0-9a-f]{7,40}", tok) and re.search(r"[a-f]", tok):
            add(("sha", tok))
        elif tok in ("main", "master", "HEAD"):
            continue   # an integration branch name is never a thread's branch: cherry against itself prints nothing
        elif re.fullmatch(r"[A-Za-z0-9._/-]+", tok):
            add(("branch", tok))
    return refs


def _check_ref(ref, run, dirs):
    """(state, label) of one ref; state is open, closed or unknown."""
    if ref[0] == "issue":
        _, repo, num = ref
        if not repo:
            return "unknown", f"#{num} (no repo)"
        if any(p.startswith("-") for p in repo.split("/")):
            return "unknown", f"{repo}#{num} (bad repo)"
        rc, out = run(["gh", "issue", "view", num, "-R", repo, "--json", "state", "--jq", ".state"])
        out = out.strip()
        if rc == 0 and out == "OPEN":
            return "open", f"{repo}#{num} open"
        if rc == 0 and out in ("CLOSED", "MERGED"):
            return "closed", f"{repo}#{num} closed"
        return "unknown", f"{repo}#{num} gh failed"
    if ref[0] == "sha":
        sha = ref[1]
        for d in dirs:
            if run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], d)[0] == 0:
                if run(["git", "merge-base", "--is-ancestor", sha, "origin/main"], d)[0] == 0:
                    return "closed", f"{sha} on main"
                return "open", f"{sha} not on main"
        return "unknown", f"{sha} not found"
    b = ref[1]
    results = []
    for d in dirs:
        states = []
        for f in (f"refs/heads/{b}", f"refs/remotes/origin/{b}"):
            if run(["git", "rev-parse", "--verify", "-q", f], d)[0] != 0:
                continue
            rc, out = run(["git", "cherry", "origin/main", f], d)
            if rc != 0:
                states.append("unknown")
            elif any(l.startswith("+") for l in out.splitlines()):
                states.append("open")
            elif not out.strip():
                states.append("empty")
            else:
                states.append("closed")
        if not states:
            continue
        if "open" in states:
            results.append(("open", f"branch {b} unmerged"))
        elif "unknown" in states:
            results.append(("unknown", f"branch {b} not comparable"))
        elif "closed" in states:
            results.append(("closed", f"branch {b} merged"))
        else:
            results.append(("unknown", f"branch {b} has no commits of its own"))
    if not results:
        return None, None   # not a branch anywhere: a file name or a word, not a ref
    for state in ("open", "unknown"):
        for st, label in results:
            if st == state:
                return st, label
    return results[0]


def threads(name, root=ROOT, run=_run, roster=None, fetch=True):
    """Report-only: each item of the handoff's Open Threads against GitHub and git, as (0, text). A false `resolved`
    is the harmful mistake, so anything not fully checked stays `unchecked`."""
    root = Path(root)
    if roster is None:
        try:
            roster = load_roster()
        except (OSError, ValueError, KeyError, TypeError) as e:   # a broken roster must not read as an empty one
            return 1, f"scripts/session-roster.toml cannot be read ({e}); the threads were not checked"
    warn = []
    name = name.strip().lower()
    s = roster.get(name, {})
    app_s = {}
    if s.get("github"):
        default = s["github"]
    else:
        app_s = next((e for e in roster.values() if s.get("app") and e.get("kind") == "app"
                      and e.get("app") == s["app"] and e.get("github")), {})
        default = app_s.get("github") if s.get("app") else None
    dirs = [root]
    for entry in (s, app_s):
        co = checkout_dir(entry["checkout"]) if entry.get("checkout") else ""
        if co and os.path.isdir(co) and co not in dirs:
            dirs.append(co)
    if fetch:
        failed = [run(["git", "fetch", "-q", "origin"], d)[0] != 0 for d in dirs]
        if any(failed):
            warn = ["fetch failed: results may be stale"]
    hit = None
    for cand in [name] + sorted(s for s, slug in SESSION_ALIASES.items() if slug == name):
        rc, out = run(["git", "show", f"origin/main:{HANDOFF_DIR}/{cand}-handoff.md"], root)
        if rc == 0 and out.strip():
            hit = (HANDOFF_DIR, cand, out)
            break
    if hit is None:
        return 0, "\n".join(warn + [f"no handoff for `{name}` on origin/main; nothing to check"])
    folder, cand, text = hit
    head = f"threads: {folder}/{cand}-handoff.md (origin/main)"
    m = re.search(r"^## Open Threads[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return 0, "\n".join([head] + warn + ["... no ## Open Threads section"])
    items = []
    for line in m.group(1).split("\n"):
        im = re.match(r"^(\d+)\.\s", line)
        if im:
            items.append([im.group(1), [line]])
        elif items:
            items[-1][1].append(line)
    known = {}
    for e in roster.values():
        gh = e.get("github")
        if gh:
            known[gh.split("/")[-1].lower()] = gh
    lines = [head] + warn
    for num, body in items:
        item = "\n".join(body)
        results = []
        for ref in _thread_refs(re.sub(r"^\d+\.\s+", "", item), known, default):
            state, label = _check_ref(ref, run, dirs)
            if state:
                results.append((state, label))
        states = [r[0] for r in results]
        if "open" in states:
            status = "open"
        elif states and all(x == "closed" for x in states):
            status = "resolved"
        else:
            status = "unchecked"
        bold = re.search(r"\*\*(.+?)\*\*", item, re.S)
        title = bold.group(1).strip().rstrip(":").strip() if bold else " ".join(item.split())[:60]
        evidence = "; ".join(r[1] for r in results) or "no checkable ref"
        lines.append(f"{num}. {status} — {title}: {evidence}")
    return 0, "\n".join(lines)


def main(argv):
    if argv and argv[0] == "threads":
        if len(argv) != 2:
            print("threads needs exactly one NAME (the session name)", file=sys.stderr)
            return 2
        code, text = threads(argv[1])
        print(text)
        return code
    if argv and argv[0] == "state":
        if len(argv) != 2:
            print("state needs exactly one NAME (the session name)", file=sys.stderr)
            return 2
        print(state_block(argv[1]))
        return 0
    if argv and argv[0] == "read":
        names = [a for a in argv[1:] if not a.startswith("--")]
        if len(names) != 1:
            print("read needs exactly one NAME (the session name)", file=sys.stderr)
            return 2
        code, text = read(names[0], status_only="--status" in argv)
        print(text)
        return code
    if not argv or argv[0] not in ("check", "stamp"):
        print(__doc__.strip())
        return 2
    if argv[0] == "stamp":
        files = [a for a in argv[1:] if not a.startswith("--")]
        if not files:
            print("stamp needs a FILE", file=sys.stderr)
            return 2
        for f in files:
            stamp(f, from_git="--from-git" in argv)
        return 0
    findings = check_tree()
    only = {Path(a).resolve() for a in argv[1:]}
    if only:
        findings = [f for f in findings if f[0].resolve() in only]
        tree = {(ROOT / HANDOFF_DIR).resolve()}
        known, roles = known_sessions(), set(role_sessions())
        for f in sorted(only):
            if f.parent in tree and f.name.endswith("-handoff.md") and f.is_file():
                continue  # already checked by check_tree
            if not f.is_file():
                findings.append((f, "error", "no such file"))
                continue
            if f.parent not in tree:
                findings.append((f, "error", f"not in {HANDOFF_DIR}/"))
            fm, body = parse_fm(f.read_text(encoding="utf-8"))
            findings.extend((f, sev, msg) for sev, msg in check(f, fm or {}, body, known, roles=roles))
    for p, sev, msg in findings:
        shown = p.relative_to(ROOT) if p.is_relative_to(ROOT) else p
        print(f"{sev}: {shown} — {msg}")
    return 1 if any(sev == "error" for _, sev, _ in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
