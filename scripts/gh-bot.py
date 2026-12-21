#!/usr/bin/env python3
"""Run `gh` as a repo's GitHub App bot instead of as the owner.

    gh-bot.py --repo your-name/reading-list -- issue comment 12 -b "…"   # gh runs with the bot's token
    gh-bot.py --repo your-name/reading-list --check                      # mint a token, list what it reaches
    gh-bot.py --repo your-name/reading-list --batch calls.txt            # many gh calls, few tokens

A batch file holds one gh call per line (shell-quoted gh arguments, without `gh`; blank lines and # comments are
skipped; `-` reads stdin). The calls run in order. Calls that need the same permissions share one token, minted again
after 50 minutes, and no call gets the permissions of another. The first failing call stops the batch with its line
number and gh's exit code. A batch that was stopped starts again at its first line: take out the lines that are done. Minting costs seconds per call, so bulk set-up
(labels, milestones, dozens of issues) belongs in a batch.

The App ID and private key are read at call time with `secret.read` using the references (`app_id` and `private_key`) in `gh-bot.toml` beside this script. The key is passed to openssl on stdin
and the one-hour installation token only to the gh child's environment (GH_TOKEN, GH_REPO): neither is written
to disk, logged or put on a command line. The token is narrowed to that one repo with issues and pull requests write and metadata
read; a `pr merge` of a PR that changes a path under .github/workflows/ also gets workflows write (the files are read
first with the base token, so every other merge stays without it); a `pr` or `release` call (merge, PR creation, release) or a branch delete (`api -X DELETE .../git/refs/heads/<branch>`) adds contents write, which nothing else gets; a `workflow run` call (or `api -X POST …/actions/workflows/<id>/dispatches`) adds actions write, likewise only for those. A `pr merge` is refused unless the PR's `check` passed on its head commit; `--local`, a gh-bot flag, merges anyway after a local run of the ci tier and says so in the merge message. A `pr merge` of a PR that changes code (anything but *.md, the licence and changelog, and pages and pictures under docs/ and design/) is also refused unless its description has a line `Review: self, small`, or both `Drafted-by:` and `Review-rounds:` with a value. A PR whose every commit is Dependabot's is exempt; `--local` does not skip it. Errors name the reference, never a secret. User Projects edits cannot use an app token: run
them as the owner. GH_BOT_API, GH_BOT_GH and GH_BOT_CONFIG override the API base, gh and gh-bot.toml for tests.
"""
import argparse
import base64
import http.client
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import tomllib
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loopconfig  # noqa: E402
import secret  # noqa: E402

API = os.environ.get("GH_BOT_API", "https://api.github.com").rstrip("/")
GH = os.environ.get("GH_BOT_GH", "gh")
CONFIG = Path(os.environ.get("GH_BOT_CONFIG") or Path(__file__).with_name("gh-bot.toml"))
TIMEOUT = 20
REMINT = 50 * 60  # installation tokens live one hour


class Fail(Exception):
    pass


def read_secret(ref):
    try:
        value = secret.read(ref).strip()
    except secret.SecretError as e:
        raise Fail(str(e)) from None
    if not value:
        raise Fail(f"cannot read {ref}")
    return value


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def app_jwt(app_id, key):
    now = int(time.time())
    head = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    body = b64(json.dumps({"iat": now - 60, "exp": now + 540, "iss": app_id}).encode())
    with tempfile.NamedTemporaryFile("w") as f:  # the signed input only; the key goes over stdin
        f.write(f"{head}.{body}")
        f.flush()
        try:
            r = subprocess.run(["openssl", "dgst", "-sha256", "-sign", "/dev/stdin", f.name],
                               input=key.encode() + b"\n", capture_output=True, timeout=TIMEOUT)
        except (OSError, subprocess.TimeoutExpired):
            raise Fail("openssl is not installed or did not answer; it signs the App's login") from None
    if r.returncode != 0 or not r.stdout:
        raise Fail("openssl could not sign with the app key (is it the PEM private key?)")
    return f"{head}.{body}.{b64(r.stdout)}"


def call(method, path, auth, body=None):
    req = urllib.request.Request(f"{API}{path}", method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {auth}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "gh-bot"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise Fail(f"GitHub answered {e.code} to {method} {path}") from None
    except (OSError, http.client.HTTPException, ValueError):   # URLError and timeouts are OSErrors
        raise Fail(f"no usable answer from GitHub to {method} {path}") from None


CONTENTS_CMDS = {"pr", "release"}  # merges, PR creation and releases need Contents write


def _is_method(args, method):
    return any(a in ("-X", "--method") and i + 1 < len(args) and args[i + 1].upper() == method
               for i, a in enumerate(args))


FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "--input")


def _api_method(args):
    """The method a gh api call really uses: -X/--method (also attached), else POST when it sends
    fields or input (gh's own default), else GET."""
    method = None  # gh takes the last method flag given
    for i, a in enumerate(args):
        if a in ("-X", "--method") and i + 1 < len(args):
            method = args[i + 1].upper()
        elif a.startswith("--method="):
            method = a.split("=", 1)[1].upper()
        elif a.startswith("-X") and len(a) > 2:
            method = a[2:].upper()
    if method:
        return method
    if any(a in FIELD_FLAGS or any(a.startswith(f + "=") for f in FIELD_FLAGS if f.startswith("--"))
           or (a[:2] in ("-f", "-F") and len(a) > 2) for a in args):
        return "POST"
    return "GET"


def extra_perms(args):
    """The permissions a gh call needs beyond issues/pull_requests write and metadata read."""
    perms = {}
    if args[:1] and args[0] in CONTENTS_CMDS:
        perms["contents"] = "write"
    # a pr call reads check runs and their workflow runs (merge_gate before every merge; pr view/checks): a private
    # repo hides them from a token without checks and actions read
    if args[:1] == ["pr"]:
        perms["checks"] = "read"
        perms["actions"] = "read"
    # deleting a (merged) branch: gh api -X DELETE repos/<o>/<r>/git/refs/heads/<branch>
    elif args[:1] == ["api"] and _is_method(args, "DELETE") and any("/git/refs/heads/" in a for a in args):
        perms["contents"] = "write"
    # dispatching a workflow: gh workflow run, or gh api repos/<o>/<r>/actions/workflows/<id>/dispatches
    # (that endpoint only accepts POST, and gh api turns -f/-F fields into a POST without -X, so the path decides)
    # rerunning CI: gh run rerun [--failed], or POST repos/<o>/<r>/actions/runs/<id>/rerun[-failed-jobs]
    # or .../actions/jobs/<id>/rerun. Cancel, delete and re-run approvals stay out: only a rerun.
    if args[:2] == ["workflow", "run"] or args[:2] == ["run", "rerun"] or (
            args[:1] == ["api"]
            and any("/actions/workflows/" in a and a.rstrip("/").endswith("/dispatches") for a in args)) or (
            args[:1] == ["api"] and _api_method(args) == "POST"
            and any(re.search(r"/actions/(runs|jobs)/\d+/rerun(-failed-jobs)?/?$", a) for a in args)):
        perms["actions"] = "write"
    # Actions variables: gh variable set/delete, or a writing gh api call on repos/<o>/<r>/actions/variables
    if args[:2] in (["variable", "set"], ["variable", "delete"]) or (
            args[:1] == ["api"] and any("/actions/variables" in a for a in args)
            and _api_method(args) != "GET"):
        perms["actions_variables"] = "write"
    return perms


def token(repo, cfg, extra=None):
    if not cfg.get("app_id") or not cfg.get("private_key"):
        raise Fail(f'[bots."{repo}"] in {CONFIG.name} must set app_id and private_key')
    jwt = app_jwt(read_secret(cfg["app_id"]), read_secret(cfg["private_key"]))
    inst = call("GET", f"/repos/{repo}/installation", jwt)["id"]
    perms = {"issues": "write", "pull_requests": "write", "metadata": "read", **(extra or {})}
    try:
        return call("POST", f"/app/installations/{inst}/access_tokens", jwt,
                    {"repositories": [repo.split("/", 1)[1]], "permissions": perms})["token"]
    except Fail as e:
        if " 422 " in f"{e} " or " 403 " in f"{e} ":
            # GitHub does not say which permission it refused, so name every candidate requested
            names = [n for k, n in (("actions", "Actions"), ("actions_variables", "Variables"),
                                    ("workflows", "Workflows")) if k in perms]
            if perms.get("checks") == "read" and perms.get("actions") == "read" and names == ["Actions"]:
                raise Fail("the GitHub App refused the token for a pr call; it may lack 'Checks: read' or "
                           f"'Actions: read'; check both in the App settings ({e})") from None
            if "Workflows" in names:
                # token_for mints without workflows first, so a refusal that includes it is the workflows one
                raise Fail("the GitHub App has no Workflows permission; grant 'Workflows: write' in "
                           f"the App settings and accept it on the installation ({e})") from None
            if len(names) == 1 and names[0] == "Actions":
                raise Fail("the GitHub App has no Actions permission; grant it in the App settings "
                           f"({e})") from None
            if len(names) == 1:
                raise Fail("the GitHub App has no Variables permission; grant 'Variables: write' in "
                           f"the App settings and accept it on the installation ({e})") from None
            if names:
                raise Fail("the GitHub App refused the token; it may lack the Actions or the "
                           f"Variables permission; check both in the App settings ({e})") from None
        raise


MERGE_VALUE_FLAGS = {"-b", "--body", "-F", "--body-file", "-t", "--subject", "-A", "--author-email",
                     "--match-head-commit",
                     "-R", "--repo"}


def merge_selector(args):
    """The PR selector (number, URL or branch) of a `gh pr merge` call, or None when it names none."""
    skip = False
    for a in args[2:]:
        if skip:
            skip = False
        elif a in MERGE_VALUE_FLAGS:
            skip = True
        elif not a.startswith("-"):
            return a
    return None


def merge_touches_workflows(calls, repo, tok):
    """True when a `pr merge` call among `calls` merges a PR that changes a path under .github/workflows/.

    GitHub refuses a merge by an App whose token lacks `workflows` when the PR changes a workflow file.
    The files are read with the token already minted; a failed read, or a merge that names no PR, leaves
    the permission out and the merge fails with GitHub's own message. Known limits: a PR created earlier
    in the same batch does not exist yet when the files are read, and grouped short flags (`-dt`) hide a
    flag value from merge_selector; both fail closed."""
    for args in calls:
        sel = merge_selector(args) if args[:2] == ["pr", "merge"] else None
        if sel is None:
            continue
        r = subprocess.run([GH, "pr", "view", sel, "--json", "files", "-q", ".files[].path"],
                           capture_output=True, text=True,
                           env=dict(os.environ, GH_TOKEN=tok, GH_REPO=repo))
        if r.returncode == 0 and any(f.strip().startswith(".github/workflows/") for f in r.stdout.splitlines()):
            return True
    return False


MERGE_CHECK = "check"  # the one result every app repo's check.yml reports for a pull request
LOCAL_FLAG = "--local"

DEPENDABOT = ("app/dependabot", "dependabot[bot]")  # author logins
DOC_EXTS = (".md", ".html", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".css", ".pdf")


def is_doc(path):
    name = path.rsplit("/", 1)[-1]
    if name.endswith(".md"):
        return True
    if "/" not in path and re.fullmatch(r"(LICENSE(-\w+)?|CHANGELOG)(\.md|\.txt)?", name):
        return True
    return path.startswith(("docs/", "design/")) and os.path.splitext(name)[1].lower() in DOC_EXTS


def record_problem(pr):
    """None, or why a merge of `pr` is refused: it changes code (not docs: *.md, root LICENSE/LICENSE-<word>/CHANGELOG
    with no extension or .md/.txt, and files under docs/ and design/ with a doc extension: .md .html .svg .png .jpg
    .jpeg .gif .webp .css .pdf) and its description lacks the draft and review record (placeholder values: <..., TBD,
    ..., ?, n do not count). Dependabot PRs whose every commit is by Dependabot are exempt; commits are read only for
    Dependabot PRs. Malformed gh data (files, author, body, changedFiles, statusCheckRollup, and commits of a
    Dependabot PR) raises Fail."""
    def bad(field):
        return Fail(f"pull request #{pr['number']}: gh returned malformed {field}; the merge is refused")
    files, author, body, changed = pr["files"], pr.get("author"), pr.get("body"), pr.get("changedFiles")
    rollup = pr.get("statusCheckRollup")
    if not all(isinstance(f, dict) and isinstance(f.get("path"), str) for f in files):
        raise bad("files")
    if rollup is not None and not (isinstance(rollup, list) and all(
            isinstance(c, dict) and all(isinstance(c.get(k), (str, type(None))) for k in ("conclusion", "state", "status"))
            for c in rollup)):
        raise Fail(f"pull request #{pr['number']}: gh returned malformed statusCheckRollup; the merge is refused")
    if author is not None and not (isinstance(author, dict) and isinstance(author.get("login"), (str, type(None)))):
        raise bad("author")
    if body is not None and not isinstance(body, str):
        raise bad("body")
    if changed is not None and (isinstance(changed, bool) or not isinstance(changed, int)):
        raise bad("changedFiles")
    if (author or {}).get("login") in DEPENDABOT:
        commits = pr.get("commits")
        if commits is None:
            commits = []   # no commit list: no exemption, the record lines decide
        if not (isinstance(commits, list) and all(isinstance(c, dict) and isinstance(c.get("authors"), list)
                                                  and all(isinstance(a, dict) and isinstance(a.get("login"), (str, type(None)))
                                                          for a in c["authors"]) for c in commits)):
            raise bad("commits")
        if commits and all(c["authors"] and all(a.get("login") in DEPENDABOT for a in c["authors"]) for c in commits):
            return None
    paths = [f["path"] for f in files]
    code = [p for p in paths if not is_doc(p)]
    if (changed or 0) > len(paths):
        code.append("more files than the list shows")
    if not code:
        return None
    lines = [ln.lstrip() for ln in (body or "").splitlines()]
    def has(prefix):
        return any(ln.startswith(prefix) and (v := ln[len(prefix):].strip()) and not v.startswith("<")
                   and v.lower() not in ("tbd", "...", "?", "n") for ln in lines)
    if any(ln.startswith("Review: self, small") for ln in lines) or (has("Drafted-by:") and has("Review-rounds:")):
        return None
    return code[0]


def _merge_tokens(args):
    """Parse the words after `pr merge` the way gh does: a list of [flag, value-or-None] and positional words.

    Only `--flag VALUE` and single-letter `-x VALUE` forms are accepted (attached, grouped and `--flag=` forms,
    `--` and a value flag without its value are refused), so the pull request, the body, the pinned head and
    `--local` are each read from exactly the word gh reads them from."""
    out, rest = [], list(args[2:])
    while rest:
        a = rest.pop(0)
        if a.startswith("-") and (a == "--" or "=" in a or (not a.startswith("--") and len(a) > 2)):
            raise Fail(f"write the merge flags as separate words (`--body TEXT`, `-d -s`), not {a!r}, "
                       "so the pull request and its check are read right")
        if a in MERGE_VALUE_FLAGS:
            if not rest:
                raise Fail(f"the merge flag {a} has no value")
            out.append([a, rest.pop(0)])
        elif a.startswith("-"):
            out.append([a, None])
        else:
            out.append([None, a])
    return out


def _merge_args(tokens):
    return ["pr", "merge"] + [w for flag, value in tokens for w in ((flag,) if value is None else
                                                                    (value,) if flag is None else (flag, value))]


def _with_merge_note(tokens, note):
    """`tokens` with `note` appended to the merge message body: to --body, read from --body-file, or a new --body."""
    for tok in tokens:
        if tok[0] in ("-b", "--body"):
            tok[1] = f"{tok[1].rstrip()}\n\n{note}"
            return tokens
        if tok[0] in ("-F", "--body-file"):
            if tok[1] == "-":
                raise Fail("--local cannot add its note to a merge body read from stdin; pass --body or --body-file PATH")
            try:
                body = Path(tok[1]).read_text()
            except (OSError, UnicodeError):
                raise Fail(f"cannot read the merge body file {tok[1]}") from None
            tok[0], tok[1] = "--body", f"{body.rstrip()}\n\n{note}"
            return tokens
    return tokens + [["--body", note]]


def merge_gate(args, repo, tok):
    """The args gh runs for `args`; for a `pr merge`, refuse unless the PR's `check` passed on its head commit.

    `--local`, a gh-bot flag removed before gh runs, merges without it after the session ran the ci tier
    itself (when GitHub Actions is unavailable or out of minutes) and says so in the merge message."""
    if args[:1] and args[0].startswith("-"):   # gh accepts `-R repo pr merge 5`, which would skip this check
        raise Fail("start with the gh command (`pr`, `issue`, `api` …); flags come after it")
    if args[:1] == ["pr"] and args[1:2] and args[1].startswith("-") and "merge" in args[2:]:
        raise Fail("write a merge as `pr merge <PR> …`, with merge right after pr (flags after it), so its check is read")
    if args[:1] == ["api"] and any(re.search(r"/pulls/\d+/merge\b|/merges\b|mergePullRequest|enablePullRequestAutoMerge",
                                             a) for a in args):
        raise Fail("merge a pull request with `pr merge <PR>`, not through the API, so its check is read first")
    if args[:1] == ["api"] and any(re.search(r"^(?!/*repos/)[^=?#]*(?<![^/])graphql/*([?#].*)?$", a, re.I) for a in args) and any(re.search(r"(^|=)query=@", a) or a.startswith("--input") or re.match(r"-[fF]query=@", a)
                                              for a in args):
        raise Fail("write a GraphQL query into the call, not into a file, so a merge in it is seen")
    if args[:2] != ["pr", "merge"]:
        return args
    tokens = _merge_tokens(args)
    flags = {flag for flag, _ in tokens}
    if "--auto" in flags:
        raise Fail("`pr merge --auto` is refused: GitHub would merge a later push whose check nobody read; "
                   "merge when `check` is green instead")
    if "--disable-auto" in flags:
        return args  # switching auto-merge off merges nothing
    local = any(flag == LOCAL_FLAG for flag, _ in tokens)
    tokens = [t for t in tokens if t[0] != LOCAL_FLAG]
    sel = next((value for flag, value in tokens if flag is None), None)
    if sel is None:
        raise Fail("a pr merge must name its pull request, so its check can be read")
    r = subprocess.run([GH, "pr", "view", sel, "--json",
                        "number,headRefOid,statusCheckRollup,body,files,changedFiles,author,commits"],
                       capture_output=True, text=True, env=dict(os.environ, GH_TOKEN=tok, GH_REPO=repo))
    try:
        pr = json.loads(r.stdout) if r.returncode == 0 else None
        number, sha = pr["number"], pr["headRefOid"]
        head = sha[:12]
        if not isinstance(pr["files"], list):
            raise TypeError("files")
    except (ValueError, TypeError, KeyError):
        why = (r.stderr.strip().splitlines() or ["no answer"])[-1]
        raise Fail(f"cannot read pull request {sel} and its checks ({why}); the merge is refused") from None
    if (first := record_problem(pr)) is not None:
        first = "".join(c.encode("unicode_escape").decode("ascii")
                        if unicodedata.category(c).startswith("C") or unicodedata.category(c) in ("Zl", "Zp") else c
                        for c in first)
        raise Fail(f"merge of PR #{number} refused: it changes code ({first}) and its description has neither a "
                   "`Review: self, small` line nor both a `Drafted-by:` and a `Review-rounds:` line (App development "
                   "guideline, the record of drafting and review). Add them to the description and merge again; "
                   f"{LOCAL_FLAG} does not skip this.")
    runs = [c for c in pr.get("statusCheckRollup") or [] if (c.get("name") or c.get("context")) == MERGE_CHECK]
    # every run named `check` on the head that ran must have passed (fail closed: a queued rerun or a second, failing
    # trigger refuses; a stale failed run on the same commit is cleared by a new commit, or merged over with --local);
    # skipped runs are left out while one that ran exists, and a head with skipped runs only is refused
    def run_state(c):
        return (c.get("conclusion") or c.get("state") or c.get("status") or "unknown").lower()
    # a draft's skipped run stays on the head after "ready" starts the real one: it does not count while a run that
    # actually ran exists; a head with skipped runs only is refused ("skipped")
    if any(run_state(c) != "skipped" for c in runs):
        runs = [c for c in runs if run_state(c) != "skipped"]
    states = sorted({run_state(c) for c in runs})
    state = "missing" if not runs else ", ".join(states)
    # the merge must land the commit whose check was read: a newer push makes GitHub refuse it
    pinned = [value for flag, value in tokens if flag == "--match-head-commit"]
    if any(v != sha for v in pinned):
        raise Fail(f"--match-head-commit {' '.join(pinned)} is not PR #{number}'s head {sha}; the merge is refused")
    if not pinned:
        tokens.append(["--match-head-commit", sha])
    if state == "success":
        return _merge_args(tokens)
    if not local:
        raise Fail(f"merge of PR #{number} refused: `{MERGE_CHECK}` on its head commit {head} is {state}, not success. "
                   f"Wait for the run or fix it; when GitHub cannot run it, run the ci tier locally and merge with {LOCAL_FLAG}")
    note = (f"Merged on a local run of the ci tier: GitHub's `{MERGE_CHECK}` on {head} was {state} "
            f"(gh-bot {LOCAL_FLAG}).")
    print(f"gh-bot: PR #{number}: `{MERGE_CHECK}` is {state}; merging on the local run ({LOCAL_FLAG})", file=sys.stderr)
    return _merge_args(_with_merge_note(tokens, note))


def token_for(repo, cfg, calls):
    """Mint the narrowest token for `calls`; add `workflows: write` only for a merge of a workflow-changing PR."""
    extra = {}
    for args in calls:  # a batch gets the union of what its calls need; write beats read
        for k, v in extra_perms(args).items():
            if extra.get(k) != "write":
                extra[k] = v
    tok = token(repo, cfg, extra)
    if merge_touches_workflows(calls, repo, tok):
        extra["workflows"] = "write"
        tok = token(repo, cfg, extra)
    return tok, extra


def batch_calls(src):
    try:
        text = sys.stdin.read() if src == "-" else Path(src).read_text()
    except (OSError, UnicodeError):
        raise Fail(f"cannot read batch file {src}") from None
    calls = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            args = shlex.split(line)
        except ValueError as e:
            raise Fail(f"batch line {n}: {e}") from None
        if args[:1] == ["gh"]:
            args = args[1:]
        calls.append((n, args))
    if not calls:
        raise Fail("batch file holds no calls")
    return calls


def run_batch(repo, cfg, calls):
    needs = [tuple(sorted(extra_perms(args).items())) for _, args in calls]
    # permissions -> (token, when it was minted). All are minted first: a permission the App lacks stops the batch
    # before its first call. Only `workflows`, for a merge that changes a workflow file, is known when its turn comes.
    tokens = {need: (token(repo, cfg, dict(need)), time.monotonic()) for need in dict.fromkeys(needs)}
    for i, ((n, args), need) in enumerate(zip(calls, needs), 1):
        try:
            if time.monotonic() - tokens[need][1] > REMINT:
                tokens[need] = (token(repo, cfg, dict(need)), time.monotonic())
            tok = tokens[need][0]
            if merge_touches_workflows([args], repo, tok):
                tok = token(repo, cfg, {**dict(need), "workflows": "write"})
        except Fail as e:
            print(f"gh-bot: {e}\ngh-bot: batch stopped at line {n}; {i - 1} of {len(calls)} calls done", file=sys.stderr)
            return 1
        print(f"[{i}/{len(calls)}] line {n}: gh {shlex.join(args)}", file=sys.stderr, flush=True)
        try:
            args = merge_gate(args, repo, tok)
        except Fail as e:
            print(f"gh-bot: {e}\ngh-bot: batch stopped at line {n}; {i - 1} of {len(calls)} calls done", file=sys.stderr)
            return 1
        rc = subprocess.run([GH, *args], env=dict(os.environ, GH_TOKEN=tok, GH_REPO=repo)).returncode
        if rc != 0:
            print(f"gh-bot: batch stopped at line {n} (gh exit {rc}); {i - 1} of {len(calls)} calls done",
                  file=sys.stderr)
            return rc
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True,
                    help=f"{loopconfig.GITHUB_OWNER or 'OWNER'}/REPO with an entry in gh-bot.toml")
    ap.add_argument("--check", action="store_true", help="mint a token and list the repos it reaches")
    ap.add_argument("--batch", metavar="FILE", help="run one gh call per line of FILE (- for stdin)")
    ap.add_argument("gh_args", nargs=argparse.REMAINDER, help="-- then the gh arguments")
    a = ap.parse_args()
    args = a.gh_args[1:] if a.gh_args[:1] == ["--"] else a.gh_args
    if sum(map(bool, (a.check, a.batch, args))) != 1:
        ap.error("give exactly one of --check, --batch FILE, or -- followed by gh arguments")
    try:
        if not CONFIG.exists():
            raise Fail(f"missing {CONFIG}; copy gh-bot.toml.example to {CONFIG.name} and fill it in")
        try:
            bots = tomllib.loads(CONFIG.read_text()).get("bots", {})
        except (OSError, tomllib.TOMLDecodeError) as e:
            raise Fail(f"cannot read {CONFIG}: {e}") from None
        cfg = bots.get(a.repo)
        if not cfg:
            raise Fail(f"no [bots.\"{a.repo}\"] entry in {CONFIG.name}")
        if a.batch:
            return run_batch(a.repo, cfg, batch_calls(a.batch))
        tok, _ = token_for(a.repo, cfg, [args])
        if a.check:
            repos = call("GET", "/installation/repositories", tok)["repositories"]
            print("token reaches:", ", ".join(r["full_name"] for r in repos))
            return 0
        args = merge_gate(args, a.repo, tok)
        return subprocess.run([GH, *args], env=dict(os.environ, GH_TOKEN=tok, GH_REPO=a.repo)).returncode
    except Fail as e:
        print(f"gh-bot: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
