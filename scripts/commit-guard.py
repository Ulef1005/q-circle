#!/usr/bin/env python3
"""PreToolUse hook for Claude Code: blocks sweeping git commits, untracked code reviews and hidden check failures.

Several sessions share one checkout and one index, so a bare `git commit` takes whatever another
session staged. The rule: commit path-limited (`git commit -m '...' -- <paths>`), never `git add -A`.
Reads the hook JSON on stdin; exit 2 blocks and shows stderr to Claude, exit 0 allows.

Blocked:
  1. `git commit` without `--` followed by at least one path; `-a`/`--all`/combined short flags
     containing `a` even with paths; `-i`/`--include`, which adds the staged files; a pathspec that is itself a sweep (`.`, `./`, `:/`, `*`).
  2. `git add` with -A/--all/-u/--update (or combined short flags containing A or u) or a
     `.`, `./`, `:/`, `*` argument (also after `--`).
  3. One Bash command (all segments, including `bash -c`) that runs both `git add` and `git commit`.
  4. Unparseable input (unbalanced quotes) that mentions both `git` and `commit`.
  6. A plain `gh` write the bot can make instead, on a repo that has a bot in `gh-bot.toml`:
     `gh issue` comment/create/edit/close/..., `gh label` writes, and a writing `gh api` call on
     `repos/O/R/issues|labels`. The repo comes from `-R/--repo`, else from the github.com
     `GH_REPO`, a github.com URL argument, else the github.com remote of every directory the command
     may run in (the hook's `cwd` and each `cd` target). Reads (GET, also with fields), other repos,
     PR, GraphQL and code-scanning calls (the bot cannot make them) and `scripts/gh-bot.py ... -- <gh args>` stay
     allowed. Without a `gh-bot.toml` this rule does nothing.
  7. A code review (reviewer-chain.py, opencode-review.py, claude-review.py) that is not a
     tracked background job: the call needs `run_in_background: true` and no `&`, `nohup` or `setsid`.
     `--help` stays allowed.
  8. A gate (`check.sh`, `pre-commit.sh`), a deploy or promote script, or an image build piped into `tail` or `head`
     without `set -o pipefail` earlier in the same shell: the pipe returns the last command's exit code, so a
     failure looks like success. Tests run by themselves (pytest, npm) are not covered. A command that reads
     `PIPESTATUS` (zsh: `pipestatus`) anywhere is allowed, as are `--help`, `--status` and `--plan`. Comments and
     heredoc bodies are skipped. Other filters, other commands, a command sent to another host as one string and
     rarer forms (`set -oe pipefail`, unlisted docker options) are not handled: the rule catches the usual
     slip, not every shell construct.
No bypass flag or environment variable. Not blocked: text that only mentions git (echo, grep),
`git commit-tree`, `git commit-graph` and every other subcommand.
Residual risk, accepted: git inside `$(...)`/backticks, aliases, scripts, and xargs are not seen; for
rule 6 also `gh` aliases, a GH_REPO set outside the command, and repo values built by the shell. The
guard catches accidental posts by cooperating agents, not a determined bypass.
Known limitation: git refuses a partial commit while a merge is in progress, so concluding a conflicted
merge with `git commit` is blocked here too; `GIT_EDITOR=: git merge --continue` (and `git rebase
--continue`) is not `git commit`, passes this guard and is the route, after
`git status --short` shows only the merge's files.
Tools that run their own git outside the Bash tool are not affected; the commits they make are not seen.
"""
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

if sys.version_info < (3, 11):   # say it and stop: a guard that only crashes would let everything through
    print("q-circle's guards need Python 3.11 or newer as python3. This one is " + sys.version.split()[0] + ".", file=sys.stderr)
    sys.exit(2)
import tomllib  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import loopconfig  # noqa: E402
except SystemExit as e:   # a broken q-circle.toml must not switch this guard off: go on with the defaults
    print(f"{e}; this guard uses the default settings until the file is fixed", file=sys.stderr)
    os.environ["Q_CIRCLE_DEFAULTS"] = "1"
    import loopconfig  # noqa: E402

WRAPPERS = {"env", "nohup", "setsid", "time", "command", "exec", "sudo", "nice", "caffeinate"}
WRAPPER_ARG_OPTS = {"nice": {"-n"}, "sudo": {"-u", "-g", "-C"}, "env": {"-u", "-C"}}  # `sudo -n` takes no value
KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}"}
SHELLS = {"bash", "sh", "zsh"}
SHELL_C = re.compile(r"-[A-Za-z]*c[A-Za-z]*$")  # -c, -lc, -ec, ...
TIMEOUTS = {"timeout", "gtimeout"}
TIMEOUT_ARG_OPTS = {"-s", "--signal", "-k", "--kill-after"}
SEP_CHARS = set(";&|()\n")
PUNCT = "();<>|&\n"

GIT_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env",
                     "--super-prefix"}
COMMIT_OPTS_WITH_ARG = {"-m", "--message", "-F", "--file", "-C", "--reuse-message", "-c",
                        "--reedit-message", "-t", "--template", "--author", "--date", "--cleanup",
                        "--fixup", "--squash", "--trailer", "--pathspec-from-file"}
SWEEP_PATHS = {".", "./", ":/", "*"}

REVIEW_SCRIPTS = {"reviewer-chain.py", "opencode-review.py", "claude-review.py"}
DETACHERS = {"nohup", "setsid"}
PYTHON = re.compile(r"python(\d+(\.\d+)?)?$")
FIX_REVIEW = ("start the code review as a tracked background job: run the same command with the Bash tool's "
              "run_in_background: true, without `&`, `nohup` or `setsid`; you are told when it finishes")

GATE_SCRIPTS = {"check.sh", "pre-commit.sh"}
DEPLOY_NAME = re.compile(r"(.+-deploy|deploy-.+|promote)\.sh$")
CUTTERS = {"tail", "head"}
FIX_PIPE = ("a pipe into tail or head returns that command's exit code, so a failed gate, deploy or build "
            "looks like success; put `set -o pipefail;` before it, or write the output to a file and read it")

FIX_COMMIT = ("commit path-limited: git commit -m '...' -- <paths> (while a merge is in progress git "
              "refuses a path-limited commit: check `git status --short` shows only the merge's files, "
              "then GIT_EDITOR=: git merge --continue)")
TAIL = f"{loopconfig.OWNER[:1].upper()}{loopconfig.OWNER[1:]} can run the command themselves with the `!` prefix."

GH_BOT_TOML = Path(__file__).resolve().parent / "gh-bot.toml"
GH_WRITES = {  # what the bot can do instead: issue and label writes
    "issue": {"comment", "create", "edit", "close", "reopen", "delete", "transfer", "pin", "unpin",
              "lock", "unlock", "develop"},
    "label": {"create", "edit", "delete", "clone"},
}
ISSUE_OPTS_WITH_ARG = {"-R", "--repo", "-b", "--body", "-F", "--body-file", "-t", "--title",
                       "-l", "--label", "-a", "--assignee", "-m", "--milestone", "-p", "--project",
                       "-c", "--comment", "-r", "--reason", "-d", "--description", "-C", "--color",
                       "-T", "--template", "--add-label", "--remove-label", "--add-assignee",
                       "--remove-assignee", "--hostname"}
API_OPTS_WITH_ARG = {"-X", "--method", "-f", "--raw-field", "-F", "--field", "-H", "--header",
                     "--input", "-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p",
                     "--preview"}
API_BOT_PATH = re.compile(r"/?repos/([^/]+/[^/?]+)/(issues|labels)(?:[/?]|$)")
GITHUB_URL = re.compile(r"github\.com/([^/\s]+/[^/\s#?]+?)(?:\.git)?(?:[/#?\s]|$)")
GITHUB_REMOTE = re.compile(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?(?:\s|$)")


class Block(Exception):
    pass


def segments(cmd):
    """Split a command line into token lists on ; && || | & ( ) and newlines (outside quotes)."""
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=PUNCT)
    lex.whitespace_split = True
    lex.whitespace = " \t\r"
    seg, out = [], []
    for tok in lex:
        if tok and set(tok) <= SEP_CHARS:
            if seg:
                out.append(seg)
            seg = []
        else:
            seg.append(tok)
    if seg:
        out.append(seg)
    return [strip_redirects(s) for s in out]


def strip_redirects(seg):
    """Drop redirection operators, their target and a leading fd number (2>&1, >/dev/null)."""
    out, i = [], 0
    while i < len(seg):
        tok = seg[i]
        if tok and set(tok) <= set("<>&|") and ("<" in tok or ">" in tok):
            if out and out[-1].isdigit():
                out.pop()
            i += 2  # the operator and its target
            continue
        out.append(tok)
        i += 1
    return out


def program(seg):
    """Return (index of the program word, basename) after VAR=x words, wrappers and keywords."""
    i = 0
    while i < len(seg):
        tok = seg[i]
        if "=" in tok and not tok.startswith("-") and re.match(r"[A-Za-z_][A-Za-z0-9_]*=", tok):
            i += 1
        elif tok in KEYWORDS:
            i += 1
        elif os.path.basename(tok) in TIMEOUTS:
            i += 1
            while i < len(seg) and seg[i].startswith("-"):
                i += 2 if seg[i] in TIMEOUT_ARG_OPTS else 1
            i += 1  # the duration
        elif os.path.basename(tok) in WRAPPERS:
            takes = WRAPPER_ARG_OPTS.get(os.path.basename(tok), set())
            i += 1
            while i < len(seg) and seg[i].startswith("-"):
                i += 2 if seg[i] in takes else 1
        else:
            return i, os.path.basename(tok)
    return None, None


def git_subcommand(args):
    """Skip git's global options; return (subcommand, its arguments) or (None, [])."""
    i = 0
    while i < len(args):
        a = args[i]
        if a in GIT_OPTS_WITH_ARG:
            i += 2
        elif a.startswith("-"):
            i += 1  # --no-pager, -P, -p, --git-dir=x, --work-tree=x, --bare, ...
        else:
            return a, args[i + 1:]
    return None, []


SESSION_ID = None  # the hook's session_id, set in main()
TRANSCRIPT = None  # the hook's transcript_path, set in main()
CWD = None  # the hook's cwd, set in main(); a relative -F path resolves against it
CD_DIRS = []  # directories an earlier `cd` in the same command may have reached, set in scan()
TEMP_ROOTS = ("/tmp/", "/private/tmp/", "/var/folders/")


def own_scratchpad():
    """The scratchpad Claude Code gave this session, as its transcript records it (the last `environment`
    attachment): newer versions leave the session id out of the path. Text that only quotes a path (a
    message, a tool result) sits in other fields and does not count. None when it cannot be read."""
    found = None
    try:
        with open(TRANSCRIPT, encoding="utf-8", errors="replace") as lines:
            for line in lines:
                if '"scratchpadDirectory"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                    attached = entry["attachment"]
                    if entry["type"] != "attachment" or attached["type"] != "environment":
                        continue
                    path = attached["snapshot"]["scratchpadDirectory"]
                except (ValueError, KeyError, TypeError):
                    continue
                if isinstance(path, str) and os.path.isabs(path) and os.path.basename(path) == "scratchpad":
                    found = os.path.realpath(path)
    except (OSError, TypeError):
        return None
    return found


def check_message_file(path):
    """A commit message file in a shared temp directory must be this session's scratchpad: otherwise a
    session's commit can pick up another session's leftover message file."""
    if path in ("-", ""):
        return
    if "$" in path or "`" in path:
        raise Block(f"`git commit -F {path}` names its message file through a variable the guard cannot resolve; "
                    "write the message in your session scratchpad and give its path, or use -m")
    path = os.path.expanduser(path)
    bases = [""] if os.path.isabs(path) else ([d for d in CD_DIRS if d] or [CWD or os.getcwd()])
    for base in bases:  # every directory the command may be in after its `cd`s
        full = os.path.realpath(os.path.join(base, path))
        if not any(full.startswith(os.path.realpath(r.rstrip("/")) + "/") or full.startswith(r) for r in TEMP_ROOTS):
            continue
        if SESSION_ID and f"/{SESSION_ID}/scratchpad/" in full + "/":
            continue
        own = own_scratchpad()
        if own and full.startswith(own + "/"):
            continue
        raise Block(f"`git commit -F {path}` reads a message file from a shared temp directory, not this "
                    "session's scratchpad (another session's leftover file can become your message); write it "
                    "in your session scratchpad or use -m")


def check_commit(args):
    pre, post, seen_dd, i = [], [], False, 0
    while i < len(args):
        a = args[i]
        if seen_dd:
            post.append(a)
        elif a == "--":
            seen_dd = True
        elif a in COMMIT_OPTS_WITH_ARG:
            if a in ("-F", "--file") and i + 1 < len(args):
                check_message_file(args[i + 1])
            i += 1  # skip the option's value (the message may be anything, heredoc included)
        elif a.startswith("--file="):
            check_message_file(a.split("=", 1)[1])
        elif re.fullmatch(r"-F.+", a):
            check_message_file(a[2:])
        elif re.fullmatch(r"-[A-EG-Za-z]+F.*", a):  # a cluster ending in F: -qF <file> or -qF<file>
            rest = a[a.index("F") + 1:]
            if rest:
                check_message_file(rest)
            elif i + 1 < len(args):
                check_message_file(args[i + 1])
                i += 1
            pre.append(a[:a.index("F")])  # keep the other flags for the -a check below
        else:
            pre.append(a)
        i += 1
    for a in pre:
        if a == "--all" or (re.fullmatch(r"-[A-Za-z]+", a) and "a" in a[1:]):
            raise Block(f"`git commit {a}` stages every tracked change, pathspec or not; "
                        f"drop it and {FIX_COMMIT}")
        if re.fullmatch(r"--inc[a-z]*", a) or (re.fullmatch(r"-[A-Za-z]+", a) and "i" in re.split("[mcCtuS]", a[1:])[0]):
            raise Block(f"`git commit {a}` also commits everything that is already staged, including other sessions' "
                        f"files; drop it and {FIX_COMMIT}")
    paths = [p for p in post if p.strip()]
    if not paths:
        raise Block("`git commit` without `-- <paths>` takes everything staged in the shared "
                    f"index, including other sessions' files; {FIX_COMMIT}")
    sweep = [p for p in paths if p in SWEEP_PATHS]
    if sweep:
        raise Block(f"`git commit -- {sweep[0]}` commits every tracked change; name the files: "
                    f"{FIX_COMMIT}")


PUSH_VALUE_OPTS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
PUSH_DELETE_LONG = ("--delete", "--prune", "--prune-tags", "--mirror")


def check_push(args):
    """A push that deletes a remote ref: `--delete`/`-d`, a refspec with an empty source (`:branch`, `+:branch`),
    `--prune` or `--mirror`, long options also as the unambiguous prefixes git accepts (`--del`). A settings
    deny rule cannot do this, because Claude Code reads it as a literal prefix. A real `--dry-run`/`-n` (not the value of `-o`; the last of --dry-run/--no-dry-run wins)
    deletes nothing and passes. `push_delete_raw` covers what the tokenizer cannot see."""
    dry, i, opts = False, 0, []
    while i < len(args):
        a = args[i]
        if a in PUSH_VALUE_OPTS:
            i += 2
            continue
        if a in ("--dry-run", "-n"):
            dry = True
        elif a == "--no-dry-run":
            dry = False
        elif a.startswith("-") and a != "--":
            opts.append(a)
        i += 1
    if dry:
        return
    for a in opts:
        name = a.split("=", 1)[0]
        long_hit = name.startswith("--") and len(name) >= 3 and any(full.startswith(name) for full in PUSH_DELETE_LONG)
        short_hit = not a.startswith("--") and not a.startswith("-o") and "d" in a[1:]
        if long_hit or short_hit:
            raise Block(f"`git push {a}` deletes branches or tags on the remote; ask {loopconfig.OWNER}, or delete a merged PR "
                        f"branch through `gh-bot.py pr merge`")
    for w in option_values(args, PUSH_VALUE_OPTS):
        ref = w.lstrip("+")
        if ref.startswith(":") and len(ref) > 1:
            raise Block(f"`git push … {w}` deletes `{ref[1:]}` on the remote (empty source side); ask {loopconfig.OWNER}, or "
                        f"delete a merged PR branch through `gh-bot.py pr merge --delete-branch`")


CMD_START = (r"(?:^|[;&|(\n'\"]|\s--\s)\s*"
             r"(?:(?:[A-Za-z_]\w*=\S*|sudo|env|then|do|else|!|eval|builtin|exec|command|nohup|time"
             r"|ssh(?:\s+-\S+)*\s+\S+)\s+)*")
GIT_AT_CMD = CMD_START + r"(?:\S*/)?git\b"
PUSH_DELETE_RAW = re.compile(GIT_AT_CMD + r"[^;&|\n]*?\bpush\b(?P<rest>[^;&|\n]*)")
PUSH_DELETE_RAW_HIT = re.compile(
    r"(?<!-o)(?<!--push-option)\s['\"]?\+?:(?:[^\s'\"]|['\"][^\s'\"])"
    r"|\s['\"]?--(?:del?e?t?e?|pru?n?e?(?:-tags)?|m(?:i(?:r(?:r(?:or?)?)?)?)?)(?=[\s='\"]|$)"
    r"|\s['\"]?-(?!o)[A-Za-z]*d[A-Za-z]*(?=[\s'\"]|$)")
PUSH_DRY_RAW = re.compile(r"(?<!-o)(?<!--push-option)\s['\"]?(?:--dry-run|-n)(?=[\s'\"]|$)")
GH_API_RAW = re.compile(CMD_START + r"(?:\S*/)?gh\s+api\b(?P<rest>[^;&|\n]*)")
GH_DELETE_VERB = re.compile(r"(?:-X|--method)(?:\s+|=)?['\"]?delete\b", re.I)


def push_delete_raw(cmd):
    """Text check for a remote ref deletion the token walk cannot reach: a command shlex cannot split, a `#` inside a
    word (shlex ends the line there), a remote command (`ssh host '...'`), a push behind a wrapper such as `op run --`,
    and `gh api -X DELETE .../git/refs/...`. Comments and heredoc bodies are removed first. `git` counts only where a
    command starts, so `echo git push :x` passes. Accepted cost: a quoted string that spells out a deleting push is
    blocked too. Not covered: a refspec built from a variable, and `curl` on the GitHub API. The guard catches
    mistakes; it is no security boundary."""
    text = strip_noise(cmd)
    if any((GH_DELETE_VERB.search(m.group("rest")) and "git/refs/" in m.group("rest"))
           or ("graphql" in m.group("rest") and "deleteRef" in m.group("rest"))
           for m in GH_API_RAW.finditer(text)):
        return (f"`gh api -X DELETE …/git/refs/…` deletes a branch or tag on GitHub; ask {loopconfig.OWNER}, or delete a merged PR "
                "branch through `gh-bot.py pr merge`")
    for m in PUSH_DELETE_RAW.finditer(text):
        rest = m.group("rest")
        if PUSH_DRY_RAW.search(rest) and "--no-dry-run" not in rest:
            continue
        hit = PUSH_DELETE_RAW_HIT.search(rest)
        if hit:
            return (f"this command contains a push that deletes on the remote (`{hit.group(0).strip()}`); ask {loopconfig.OWNER}, or "
                    f"delete a merged PR branch through `gh-bot.py pr merge --delete-branch`")
    return None


def check_add(args):
    seen_dd = False
    for a in args:
        if a == "--" and not seen_dd:
            seen_dd = True
            continue
        bad = a in SWEEP_PATHS
        if not seen_dd:
            bad = bad or a in ("--all", "--update") or bool(
                re.fullmatch(r"-[A-Za-z]+", a) and ("A" in a or "u" in a[1:]))
        if bad:
            raise Block(f"`git add {a}` stages every change in the shared checkout, including "
                        "other sessions' files; add named paths: git add <path> ...")


def bot_repos():
    try:
        with open(GH_BOT_TOML, "rb") as f:
            return {r.lower() for r in tomllib.load(f).get("bots", {})}
    except (OSError, tomllib.TOMLDecodeError, TypeError, AttributeError):
        return set()


def cwd_repo(cwd):
    """OWNER/REPO of the first github.com remote of the checkout at cwd, or None."""
    if not cwd or not os.path.isdir(cwd):
        return None
    try:
        out = subprocess.run(["git", "-C", cwd, "remote", "-v"], capture_output=True, text=True,
                             timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = GITHUB_REMOTE.search(out)
    return m.group(1) if m else None


def norm_repo(value):
    """OWNER/REPO from OWNER/REPO, HOST/OWNER/REPO or a github.com URL; None otherwise."""
    m = GITHUB_URL.search(value)
    if m:
        return m.group(1)
    parts = [p for p in value.strip("/").split("/") if p]
    return "/".join(parts[-2:]) if len(parts) in (2, 3) else None


def check_gh(args, cwds, env_repo=None):
    """Rule 6. `cwds` holds every directory the command may run gh in; any bot repo blocks."""
    repo, words, i = None, [], 0
    while i < len(args):
        a = args[i]
        if a in ("-R", "--repo") and i + 1 < len(args):
            repo = args[i + 1]
        elif a.startswith("--repo="):
            repo = a.split("=", 1)[1]
        elif a.startswith("-R") and len(a) > 2:
            repo = a[2:]
        if a in ISSUE_OPTS_WITH_ARG and (not words or words[0] != "api"):
            i += 2
            continue
        if not a.startswith("-"):
            words.append(a)
        i += 1
    if not words:
        return
    cmd = words[0]
    sub = words[1] if len(words) > 1 else ""
    if cmd == "api":
        method, fields, path, i = None, False, None, args.index("api") + 1
        while i < len(args):
            a = args[i]
            nxt = args[i + 1] if i + 1 < len(args) else ""
            if a in ("-X", "--method"):
                method = nxt.upper()
            elif a.startswith("--method="):
                method = a.split("=", 1)[1].upper()
            elif a.startswith("-X") and len(a) > 2:
                method = a[2:].upper()
            elif a in ("-f", "-F", "--field", "--raw-field", "--input") or a.startswith(
                    ("--field=", "--raw-field=", "--input=")) or re.fullmatch(r"-[fF].+", a):
                fields = True
            if a in API_OPTS_WITH_ARG:
                i += 2
                continue
            if not a.startswith("-") and path is None:
                path = a
            i += 1
        if (method or ("POST" if fields else "GET")) == "GET":
            return
        m = API_BOT_PATH.match(path or "")
        if not m:
            return  # pulls, contents, graphql (roadmap), code scanning: not the bot's to do
        if "{" not in m.group(1):
            repo = repo or m.group(1)
    elif cmd in GH_WRITES:
        if sub not in GH_WRITES[cmd]:
            return
        for w in words[2:]:  # positional targets only, never a body or title value
            if re.match(r"(https?://)?github\.com/[^\s]+$", w):
                repo = repo or w
    else:
        return
    repo = repo or env_repo or os.environ.get("GH_REPO")
    candidates = [norm_repo(repo)] if repo else [cwd_repo(c) for c in cwds]
    bots = bot_repos()
    for r in candidates:
        if r and r.lower() in bots:
            raise Block(f"`gh {cmd} {sub}` on {r} would post as {loopconfig.OWNER}; agents act through the bot: "
                        f"python3 scripts/gh-bot.py --repo {r} -- <gh args>")


def review_script(seg, i, prog):
    """The review script this segment runs, or None; reading, testing or naming the file is not running it."""
    rest = seg[i + 1:]
    if PYTHON.match(prog):
        j = 0
        while j < len(rest) and rest[j].startswith("-"):
            if rest[j] in ("-c", "-m"):
                return None
            j += 2 if rest[j] in ("-W", "-X") else 1
        if j >= len(rest):
            return None
        prog, rest = os.path.basename(rest[j]), rest[j + 1:]
    if prog not in REVIEW_SCRIPTS or "--help" in rest or "-h" in rest:
        return None
    return prog


def option_values(args, takes_value):
    """The positional words of an option list; an option named in `takes_value` also consumes the next word."""
    words, i = [], 0
    while i < len(args):
        if args[i].startswith("-"):
            i += 2 if args[i] in takes_value else 1
        else:
            words.append(args[i])
            i += 1
    return words


SHELL_LONG_O = re.compile(r"[-+][A-Za-z]*[oO]$")  # -o, -euo, +eo: the next word is the option's name
DOCKER_VALUE_OPTS = {"-f", "--file", "-p", "--project-name", "--project-directory", "--env-file", "--profile",
                     "--context", "-H", "--host"}


def pipefail_after(args, current):
    """The pipefail state after `set` or shell arguments: each `-o`/`+o` cluster applies to the word after it."""
    for k, a in enumerate(args):
        if a == "--":
            break
        if SHELL_LONG_O.match(a) and args[k + 1:k + 2] == ["pipefail"]:
            current = a.startswith("-")
    return current


def check_command(prog, rest):
    """True when this program run is a gate, a deploy or an image build, whose exit code matters."""
    if any(a in rest for a in ("--help", "--status", "--plan")):
        return False
    if prog in SHELLS:
        j = 0
        while j < len(rest) and rest[j].startswith(("-", "+")):
            if SHELL_C.match(rest[j]):
                return runs_check(rest[j + 1]) if j + 1 < len(rest) else False  # `bash -c '<gate>' | tail`
            j += 2 if SHELL_LONG_O.match(rest[j]) else 1
        if j >= len(rest):
            return False
        prog, rest = os.path.basename(rest[j]), rest[j + 1:]
    if prog in GATE_SCRIPTS or DEPLOY_NAME.match(prog):
        return True
    if prog == "docker":
        words = option_values(rest, DOCKER_VALUE_OPTS)
        if words[:1] in (["compose"], ["buildx"]):
            words = words[1:]
        return words[:1] == ["build"] or (words[:1] == ["up"] and "--build" in rest)
    return False


def stage_checks(stage):
    i, prog = program(stage)
    if i is None or ("command" in stage[:i] and any(a in ("-v", "-V") for a in stage[:i])):
        return False  # `command -v` only looks the program up
    return check_command(prog, stage[i + 1:])


HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(\\?)([\'\"]?)([A-Za-z_][A-Za-z0-9_.-]*)\2")


def strip_noise(cmd):
    """The command without comments and heredoc bodies, for rule 8 only: both are text, and a quote in either
    would otherwise swallow the commands after it."""
    out, quote, waiting, i, n = [], None, [], 0, len(cmd)
    while i < n:
        c = cmd[i]
        if quote != "'" and cmd[i:i + 2] == "\\\n":
            i += 2  # a line continuation: the shell deletes both characters
            continue
        if quote:
            if c == "\\" and quote == '"':
                out.append(cmd[i:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c == "\\":
            out.append(cmd[i:i + 2])
            i += 2
            continue
        elif c in "\'\"":
            quote = c
        elif c == "#" and (i == 0 or cmd[i - 1] in " \t\n;&|("):
            while i < n and cmd[i] != "\n":
                i += 1
            continue
        elif c == "<":
            m = HEREDOC.match(cmd, i)
            if m:
                waiting.append(m.group(3))
                out.append(m.group(0))
                i = m.end()
                continue
        elif c == "\n" and waiting:
            out.append(c)
            i += 1
            while waiting and i < n:
                end = cmd.find("\n", i)
                end = n if end < 0 else end
                if cmd[i:end].lstrip("\t") == waiting[0]:
                    waiting.pop(0)
                i = end + 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


OPERATOR = re.compile(r"\|\||&&|\|&|;;|[;&|()\n]")


def parse(cmd):
    """The command as a tree. A list is [pipeline, ...]; a pipeline is [stage, ...]; a stage is a list of words or a
    group ("(" or "{", list)."""
    lex = shlex.shlex(strip_noise(cmd), posix=True, punctuation_chars=PUNCT)
    lex.whitespace_split = True
    lex.whitespace = " \t\r"
    lex.commenters = ""
    tokens = []
    for tok in lex:
        tokens.extend(OPERATOR.findall(tok) if tok and set(tok) <= SEP_CHARS else [tok])
    stack = [{"kind": None, "list": [], "pipe": [], "words": [], "group": None, "bar": False}]

    def end_stage(f):
        if f["group"]:
            f["pipe"].append(f["group"])  # redirects after a group carry no program
        elif f["words"]:
            f["pipe"].append(strip_redirects(f["words"]))
        f["words"], f["group"] = [], None

    def end_pipe(f):
        end_stage(f)
        if f["pipe"]:
            f["list"].append(f["pipe"])
        f["pipe"] = []

    def close():
        f = stack.pop()
        end_pipe(f)
        if f["inline"]:
            stack[-1]["list"].append([(f["kind"], f["list"])])
        else:
            stack[-1]["group"] = (f["kind"], f["list"])

    for tok in tokens:
        f = stack[-1]
        starts = not f["group"] and all(w in KEYWORDS or w == "time" for w in f["words"])  # a command may start here
        if tok == "(" or (tok == "{" and starts):
            # a `(` later in a command is a substitution or an array: its content is checked, the command keeps its words
            inline = not starts
            if not inline:
                f["words"] = []
            stack.append({"kind": tok, "list": [], "pipe": [], "words": [], "group": None, "bar": False,
                          "inline": inline})
            f["bar"] = False
        elif len(stack) > 1 and ((tok == ")" and f["kind"] == "(") or
                                 (tok == "}" and f["kind"] == "{" and not f["words"] and not f["group"])):
            close()
        elif tok in ("|", "|&"):
            end_stage(f)
            f["bar"] = True
        elif tok == "\n" and f["bar"]:
            continue  # `a |` and then a newline: the pipeline goes on
        elif tok in ("||", "&&", ";;", ";", "&", "\n", ")"):
            end_pipe(f)
        else:
            f["words"].append(tok)
            f["bar"] = False
    while len(stack) > 1:
        close()
    end_pipe(stack[0])
    return stack[0]["list"]


def stages(tree):
    """Every plain stage in the tree, groups included."""
    for pipe in tree:
        for stage in pipe:
            if isinstance(stage, tuple):
                yield from stages(stage[1])
            else:
                yield stage


def inside(stage):
    return list(stages(stage[1])) if isinstance(stage, tuple) else [stage]


def runs_check(cmd):
    """True when any part of a `-c` string runs a check; its exit code is the shell's."""
    try:
        return any(stage_checks(stage) for stage in stages(parse(cmd)))
    except ValueError:
        return False


def walk_pipes(tree, pipefail):
    """Raise on a hidden check; return the pipefail state after the list."""
    for pipe in tree:
        if len(pipe) == 1:
            stage = pipe[0]
            if isinstance(stage, tuple):
                after = walk_pipes(stage[1], pipefail)
                if stage[0] == "{":
                    pipefail = after  # a brace group is this shell; ( ) is a subshell
                continue
            i, prog = program(stage)
            if prog == "set":
                pipefail = pipefail_after(stage[i + 1:], pipefail)
            continue
        for stage in pipe:
            if isinstance(stage, tuple):
                walk_pipes(stage[1], pipefail)
        if pipefail:
            continue
        for k, stage in enumerate(pipe[:-1]):
            if any(stage_checks(x) for x in inside(stage)) and any(
                    program(x)[1] in CUTTERS for later in pipe[k + 1:] for x in inside(later)):
                raise Block(FIX_PIPE)
    return pipefail


def check_pipes(cmd, pipefail=False):
    """Rule 8. `set -o pipefail` counts from where it stands, in this shell and its subshells."""
    if re.search(r"\$\{?(PIPESTATUS|pipestatus)\b", strip_noise(cmd)):
        return
    try:
        tree = parse(cmd)
    except ValueError:
        return
    walk_pipes(tree, pipefail)


def detaches(cmd):
    """True when the command puts something in the shell's background with a lone `&`."""
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=PUNCT)
    lex.whitespace_split = True
    lex.whitespace = " \t\r"
    try:
        return any(t.strip("\n();") in ("&", "&|") for t in lex)
    except ValueError:
        return False


def scan(cmd, state, depth=0, pipefail=False):
    """Walk all segments; raise Block on a hit of rule 1, 2 or 6; record add/commit for rule 3."""
    if detaches(cmd):
        state["detached"] = True
    check_pipes(cmd, pipefail)
    try:
        segs = segments(cmd)
    except ValueError:
        if "git" in cmd and "commit" in cmd:
            raise Block("could not parse this git command; split it into simpler commands")
        return
    if "#" in cmd and "\n" in cmd:
        # shlex swallows the newline that ends a comment, so `git status # x` newline
        # `git commit -m y` hid the commit (as in session-start-guard); scan each
        # physical line as well. A line that does not parse alone (inside a quoted multi-line
        # string) is skipped; the whole-command pass covers it. Accepted cost: a line of a
        # multi-line message that starts with a git command is scanned as one and can block a valid
        # commit. A quote-aware splitter was tried and let real commands through (heredocs,
        # here-strings, escaped delimiters, line continuations).
        for line in cmd.split("\n"):
            try:
                segs.extend(segments(line))
            except ValueError:
                pass
    for seg in segs:
        i, prog = program(seg)
        if i is None:
            continue
        rest = seg[i + 1:]
        # detaching counts wherever it sits in the call: an outer `nohup bash -c` or a trailing `&` covers the review
        if any("=" not in t and os.path.basename(t) in DETACHERS for t in seg[:i]):
            state["detached"] = True
        if review_script(seg, i, prog):
            state["review"] = True
        if prog == "git":
            sub, args = git_subcommand(rest)
            if sub == "commit":
                state["commit"] = True
                global CD_DIRS
                CD_DIRS = list(state["cwds"])  # where an earlier `cd` in this command may have gone
                check_commit(args)
            elif sub == "add":
                state["add"] = True
                check_add(args)
            elif sub == "push":
                check_push(args)
        elif prog == "gh":
            env_repo = next((t.split("=", 1)[1] for t in seg[:i] if t.startswith("GH_REPO=")),
                            state.get("gh_repo"))
            check_gh(rest, state["cwds"], env_repo)
        elif prog == "export":
            for t in rest:
                if t.startswith("GH_REPO="):
                    state["gh_repo"] = t.split("=", 1)[1]
        elif prog == "cd":
            # a cd may fail or sit in a subshell, so keep every directory gh could run in,
            # resolving a relative target against each of them
            args = [a for a in rest if a not in ("-L", "-P", "-e", "-@", "--")]
            if args and args[0] != "-":
                target = os.path.expanduser(args[0])
                bases = state["cwds"] or [""]
                state["cwds"] = state["cwds"] + [os.path.normpath(os.path.join(b, target))
                                                 for b in bases]
        elif prog in SHELLS and depth < 3 and any(SHELL_C.match(a) for a in rest):
            j = next(k for k, a in enumerate(rest) if SHELL_C.match(a))
            if j + 1 < len(rest):
                scan(rest[j + 1], state, depth + 1, pipefail=pipefail_after(rest[:j + 1], False))


def verdict(cmd, cwd=None, background=False):
    state = {"add": False, "commit": False, "review": False, "detached": False, "cwds": [cwd] if cwd else []}
    try:
        scan(cmd, state)
    except Block as b:
        return str(b)
    raw = push_delete_raw(cmd)
    if raw:
        return raw
    if state["add"] and state["commit"]:
        return ("one command both stages and commits; run add and commit as separate steps and "
                "verify the index in between (git diff --cached --name-only), then "
                f"{FIX_COMMIT}")
    if state["review"] and (not background or state["detached"]):
        return FIX_REVIEW
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, UnicodeDecodeError):
        sys.exit(0)
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        sys.exit(0)
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if not isinstance(cmd, str) or not cmd.strip():
        sys.exit(0)
    global SESSION_ID, CWD, TRANSCRIPT
    transcript = data.get("transcript_path")
    TRANSCRIPT = transcript if isinstance(transcript, str) and os.path.isabs(transcript) else None
    sid = data.get("session_id")
    SESSION_ID = sid if isinstance(sid, str) and re.fullmatch(r"[A-Za-z0-9._-]+", sid or "") else None
    cwd = data.get("cwd")
    CWD = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else None
    why = verdict(cmd, cwd if isinstance(cwd, str) else None,
                  (data.get("tool_input") or {}).get("run_in_background") is True)
    if why:
        print(f"Blocked: {why}. {TAIL}", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
