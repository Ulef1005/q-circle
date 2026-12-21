#!/usr/bin/env python3
"""Run the read-only OpenCode `reviewer` agent on a change and save its findings.

  opencode-review.py <repo> <target> [--model PROVIDER/MODEL] [--limit MIN] [--out DIR] [--context FILE ...] [--previous FILE ...]

<repo> is a path, or a bare name resolved under your workspace folder when no such path exists.

<target> is a commit, a range (A..B) or `staged`. The agent runs in the repo,
with stdin closed, using `--format json` so a stall can be told apart from slow
progress: events stream to <out>/<slug>.events.jsonl, the findings text is written
to <out>/<slug>.md. The calling session verifies the findings against the code.
The agent's profile is ~/.config/opencode/agents/reviewer.md: copy scripts/opencode-reviewer.md.example there. A run
with a provider key refuses to start without it.
OpenCode takes its workspace root from $PWD, not from the process cwd, and the reviewer
is confined to that root (external_directory deny), so $PWD is set to the repo.
The change itself is saved to <out>/<slug>.patch and attached to the prompt: the reviewer's shell allows only a
plain `git diff|show|log|status`, and a model that writes `cd ... && git ...` is refused every time. A patch over ATTACH_MAX is not attached; then the reviewer must read it with git. The attached
file opens with a random token the report must quote: a run with no successful git command and no token read nothing.
Exit: 0 done, 1 agent error or review blocked (no change was read), 2 usage, 3 time limit reached.
"""
import argparse, atexit, json, os, re, secrets, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loopconfig  # noqa: E402
import model_chain as MC  # noqa: E402
import review_common as RC  # noqa: E402

ATTACH_MAX = 400_000  # bytes; a larger patch would crowd out the model's context

SHELL_RULE = ("Your shell accepts only a plain `git diff`, `git show`, `git log` or `git status`, run as one command from the "
              "current directory: no `cd`, no `&&`, `;` or pipes, no other program. Anything else is refused.")


def as_range(target):
    """`A..B` as `A...B`, the change since the two parted, as the other review script reads it. Otherwise commits that
    only main has would look as if the change had taken them back."""
    return target if "..." in target else target.replace("..", "...", 1)


def change_patch(repo, target):
    """The change as git prints it, or None when git fails (the reviewer then reads it itself)."""
    args = ["diff", "--staged"] if target == "staged" else ["diff", as_range(target)] if ".." in target else ["show", target]
    r = subprocess.run(["git", "-c", "diff.context=3", "-C", str(repo), args[0], "--no-ext-diff", "--no-textconv", *args[1:], "--"],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    return r.stdout if r.returncode == 0 and r.stdout.strip() else None


def change_was_read(git_ok, token, text):
    """A git command showed the change, or the report quotes the token that only the attached file holds."""
    return git_ok > 0 or bool(token and token in text)


def unsafe_for_a_key(repo, profile=None):
    """Why a run that carries a provider key in its environment must not start here, or None. The reviewer agent has a
    shell for a few git commands: without the last rule a `git log --format="$VAR"` prints the key."""
    found = MC.project_config(repo)
    if found:
        return f"{found} could change the reviewer's permissions or where the key goes; this repo is not reviewed with a keyed model"
    profile = Path(profile or os.environ.get("OPENCODE_REVIEWER_PROFILE") or Path.home() / ".config/opencode/agents/reviewer.md")
    try:
        text = profile.read_text()
    except OSError:
        return f"cannot read the reviewer profile {profile}"
    rules = re.findall(r'- action: shell\s+resource: "([^"]*)"\s+effect: (\w+)', text)
    last_allow = max((i for i, (_, e) in enumerate(rules) if e == "allow"), default=-1)
    for need in ("*$*", "*`*"):
        if not any(r == need and e == "deny" and i > last_allow for i, (r, e) in enumerate(rules)):
            return f'{profile} lacks the shell rule `"{need}"` deny after the allowed commands: a command could print the key'
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("target")
    ap.add_argument("--limit", type=int, default=20, help="minutes before the run is killed (default 20)")
    ap.add_argument("--model", help="provider/model[#variant] for this run (default: the agent's own model); "
                    "e.g. openrouter/<vendor>/<model>. The code goes to that provider.")
    ap.add_argument("--out", default=str(loopconfig.REVIEWS))
    ap.add_argument("--context", action="append", help="file with the issue or approved plan; departures from it are "
                    "reported too; repeat the option for several files. "
                    "It goes to the same provider as the code, so no private data in it.")
    ap.add_argument("--previous", action="append", help="file with the findings of an earlier review round of this target; "
                    "repeat the option for several rounds. It goes to the same provider as the code, so no private data in it.")
    a = ap.parse_args()
    context = None
    if a.context is not None:
        context, problem = RC.read_contexts(a.context)
        if problem:
            print(problem, file=sys.stderr); return 2
    previous = None
    if a.previous is not None:
        previous, problem = RC.read_previous(a.previous)
        if problem:
            print(problem, file=sys.stderr); return 2
    repo = loopconfig.repo_path(a.repo).resolve()  # a bare repo name means <workspace>/<name>
    if not (repo / ".git").exists():
        print(f"not a git repo: {repo}", file=sys.stderr); return 2
    if a.target.startswith("-"):
        print(f"bad target: {a.target}", file=sys.stderr); return 2
    how = {"staged": "git diff --staged"}.get(a.target, f"git show {a.target}" if ".." not in a.target else f"git diff {as_range(a.target)}")
    prompt = f"Review this change in {repo.name}: run `{how}`.{RC.round_instructions(previous)} Report findings per your instructions."
    try:  # a step's own provider key (model-chains.toml `key`), for this run only; checked before anything is written
        key = MC.key_env("review", a.model or "", runner="opencode")
    except (MC.ConfigError, MC.SecretError) as e:
        print(f"provider key: {e}", file=sys.stderr); return 1
    if key and (problem := unsafe_for_a_key(repo)):
        print(f"provider key: {problem}", file=sys.stderr); return 1
    out = Path(a.out).expanduser().resolve(); out.mkdir(parents=True, exist_ok=True)  # opencode runs in the repo
    model = a.model or "default"
    slug = f"{repo.name}-{re.sub(r'[^A-Za-z0-9._-]', '-', a.target.replace('..', '_'))}-{re.sub(r'[^A-Za-z0-9._-]', '-', model)}-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
    events, report = out / f"{slug}.events.jsonl", out / f"{slug}.md"
    patch = change_patch(repo, a.target)
    attach, token = [], ""
    if patch is not None and len(patch) <= ATTACH_MAX:
        patch_file = out / f"{slug}.patch"
        token = f"patch-{secrets.token_hex(6)}"
        patch_file.write_bytes(f"READ-TOKEN: {token}\n\n".encode() + patch)
        attach = ["--file", str(patch_file)]
        prompt = (f"Review this change in {repo.name}. The attached file {patch_file.name} is the complete output of `{how}`. "
                  f"Read the surrounding code in the repository before judging a hunk. {SHELL_RULE} "
                  f"{RC.round_instructions(previous)} "
                  f"{RC.TEST_QUESTION}"
                  "Report findings per your instructions, and end the report with the value after READ-TOKEN: "
                  f"in the attached file {patch_file.name}.")
    else:
        prompt = f"{prompt} {SHELL_RULE} {RC.TEST_QUESTION.rstrip()}"
    context_file = None
    if context:  # the reviewer may not read outside the repo, so the text is attached; removed after the run
        context_file = out / f"{slug}.context.md"
        context_file.write_text(context, encoding="utf-8")
        prompt += RC.context_instructions(f"The attached file {context_file.name}")
        attach += ["--file", str(context_file)]  # --file takes one value, so it is repeated
    # --title: without it OpenCode sends the first message to a second model to name the session, a provider no chain
    # step names.
    cmd = ["opencode", "run", "--standalone", "--agent", "reviewer", "--title", "opencode review", *(["-m", a.model] if a.model else []), "--format", "json", prompt, *attach]
    text, cost, steps, t0 = [], 0.0, 0, time.time()
    git_ok, outside, err, leaked = 0, 0, "", False
    if context_file:
        atexit.register(context_file.unlink, missing_ok=True)
    with open(events, "w") as ev:
        p = subprocess.Popen(cmd, cwd=repo, env=dict(os.environ, PWD=str(repo), **key), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        import threading
        timer = threading.Timer(a.limit * 60, p.kill); timer.daemon = True; timer.start()
        for line in p.stdout:
            for secret in key.values():  # no file of this run ever holds the key
                if secret in line:
                    line, leaked = line.replace(secret, "<provider key removed>"), True
            ev.write(line); ev.flush()
            try: e = json.loads(line)
            except ValueError: continue
            part = e.get("part", {})
            if e.get("type") == "text": text.append(part.get("text", ""))
            if e.get("type") == "step_start": steps += 1
            if e.get("type") == "tool_use":
                st = part.get("state", {})
                if part.get("tool") == "shell" and st.get("status") == "completed" and re.search(r"(^|&& |; )git (show|diff)\b", str(st.get("input", {}).get("command", ""))) and not re.search(r" (--(stat|numstat|shortstat|dirstat|summary|raw|name-only|name-status|no-patch)\b|-s\b)", str(st.get("input", {}).get("command", ""))): git_ok += 1
                if "external_directory" in str(st.get("error", "")): outside += 1
            if e.get("type") == "step_finish": cost += float(part.get("cost") or 0)
            if e.get("type") == "error": err = str((e.get("error") or {}).get("message") or e.get("error"))[:160]
        rc = p.wait(); timer.cancel()
    secs = int(time.time() - t0)
    if leaked:
        print(f"THE PROVIDER KEY APPEARED IN THE RUN'S OUTPUT: it reached the provider's model. Rotate it and tell {loopconfig.OWNER}. No report; events (key removed): {events}", file=sys.stderr); return 1
    if rc in (-9, 137) and secs >= a.limit * 60:
        print(f"time limit ({a.limit} min) reached; events: {events}", file=sys.stderr); return 3
    read = change_was_read(git_ok, token, "\n".join(text))
    if err and (not read or not text):   # the token ends the report, so a fragment cut off by the error lacks it   # a provider error (region block, usage limit) is not a blocked read
        print(f"provider error: {err}; events: {events}", file=sys.stderr); return 1
    if not read:
        report.write_text(f"# Review of {repo.name} {a.target}: BLOCKED\n\nNo git command succeeded ({outside} outside-directory refusals) and the attached change was not confirmed, so the change was not read. This is not a clean review.\n"
                          + ("\n## What the run wrote (unconfirmed)\n\n" + "\n".join(text) + "\n" if text else ""))
        print(f"BLOCKED: the change was not read in {repo}; see {events}", file=sys.stderr); return 1
    report.write_text(f"# Review of {repo.name} {a.target}\n\n_opencode {model}, {steps} steps, {secs} s, ~${cost:.3f}; unverified, check against the code._\n\n" + "\n".join(text) + "\n")
    print(report)
    return 0 if rc == 0 and text else 1

if __name__ == "__main__":
    sys.exit(main())
