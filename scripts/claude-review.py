#!/usr/bin/env python3
"""Run a read-only Claude review (headless `claude -p`) on a change and save its findings.

  claude-review.py <repo> <target> [--model ID] [--effort LEVEL] [--limit MIN] [--out DIR] [--context FILE ...] [--previous FILE ...]

<repo> is a path, or a bare name resolved under your workspace folder. <target> is a commit, a range (A..B) or
`staged`. The reviewer never sees the real repo: it gets a throwaway copy with the changed files and the files beside
them from the tree the change leaves behind, plus the diff in .review/change.patch. The model runs with only the read
tools Read, Grep and Glob (`--tools`), in that copy, with no session saved; anything else is refused. The code goes to
Anthropic, as it does for every Claude session, and costs subscription quota, not money.

Default model claude-haiku-5-5, default effort max. A Claude model should not review code a Claude model wrote: the
chain skips this step for `--author claude` (scripts/model-chains.toml, family `claude`).
An `openrouter/<vendor>/<model>[#effort]` model runs through `claude --bare` on OpenRouter with the key of a `claude` step in the review chain;
its effort comes only from the `#effort` suffix (the --effort option is for the Claude models), with the same read
tools (model_chain.claude_routed). The code goes to that provider, and for OpenRouter to the host it picks.
Exit: 0 done, 1 claude error or empty report, 2 usage / nothing to review, 3 time limit, 75 usage limit.
"""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loopconfig  # noqa: E402
import review_common as RC  # noqa: E402
import model_chain as mc  # noqa: E402
GR = RC   # the export of the reviewed tree and the review brief live in review_common

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_EFFORT = "max"
LIMIT = re.compile(r"usage limit|rate.?limit|\b429\b|overloaded|quota|credit balance", re.I)
TOOLS = "Read,Grep,Glob"


def claude_bin():
    return os.environ.get("CLAUDE_BIN") or shutil.which("claude") or str(Path.home() / ".local/bin/claude")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("target")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--effort", default=DEFAULT_EFFORT, choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--limit", type=int, default=20, help="minutes before the run is killed (default 20)")
    ap.add_argument("--full", action="store_true", help="export the whole tree, not just the changed files and the files beside them")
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
    a.out = str(Path(a.out).expanduser().resolve())
    repo = loopconfig.repo_path(a.repo).resolve()
    if not (repo / ".git").exists():
        print(f"not a git repo: {repo}", file=sys.stderr); return 2
    if a.target == "staged":
        args = ["diff", "--staged"]
    elif ".." in a.target:
        args = ["diff", a.target if "..." in a.target else a.target.replace("..", "...", 1)]
    else:
        args = ["show", "--format=commit %H%nAuthor: %an%nDate: %ad%n%n%B", a.target]
    diff = RC.git(repo, *args)
    if diff.returncode != 0:
        print(f"git {' '.join(args)} failed: {diff.stderr.strip()}", file=sys.stderr); return 2
    if not diff.stdout.strip():
        print(f"nothing to review: git {' '.join(args)} is empty", file=sys.stderr); return 2

    routed_key = None
    if a.model.split("/", 1)[0] in mc.ROUTES and not mc.is_routed(a.model):
        print(f"not a valid routed model id: {a.model!r}", file=sys.stderr); return 1
    if mc.is_routed(a.model):  # read the key before anything is written, so an unreadable key leaves nothing behind
        try:
            routed_key = mc.key_env("review", a.model, runner="claude")
        except (mc.ConfigError, mc.SecretError) as e:
            print(f"provider key: {e}", file=sys.stderr); return 1   # not 2: the chain's next reviewer may still run
        if not routed_key:
            print(f"provider key: no review step names a key for {a.model}", file=sys.stderr); return 1
    note = "" if a.target == "staged" else RC.unreviewed_note(repo)
    if note:
        print(note, file=sys.stderr)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    model_tag = re.sub(r"[^A-Za-z0-9._-]", "-", a.model)   # two chain steps in one second must not share files
    slug = (f"{repo.name}-{re.sub(r'[^A-Za-z0-9._-]', '-', a.target.replace('..', '_'))}-{model_tag}-"
            f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}")
    patch, log, report = (out / f"{slug}.{ext}" for ext in ("patch", "log", "md"))
    patch.write_text(diff.stdout)
    work = out / f"{slug}.src"
    work.mkdir()
    try:
        paths = GR.pick_files(repo, a.target, a.full)
        ok, err = GR.export_tree(repo, a.target, work, paths)
        if not ok:
            print(f"could not export the reviewed tree: {err}", file=sys.stderr); return 2
        RC.review_dir(work)
        (work / ".review" / "change.patch").write_text(diff.stdout)
        context_at = RC.write_context(work, context) if context else ""
        left_out = [c for c in GR.changed_files(repo, a.target) if not (work / c).exists()]
        extra = ""
        if left_out:
            (work / ".review" / "omitted.txt").write_text("\n".join(left_out) + "\n")
            extra = (f"{len(left_out)} changed file(s), binary or too large, are NOT in this directory and are listed in "
                     ".review/omitted.txt: do not try to open them; judge them by their names and the patch lines only. ")
        extra += "Keep the report under 1,500 words: the findings that matter, most severe first. "
        prompt = GR.BRIEF + extra + RC.INSTRUCTIONS + RC.round_instructions(previous) + (RC.context_instructions(f"The file {context_at}") if context else "")
        routed = mc.is_routed(a.model)
        env, secrets = None, ()
        if routed:  # a routed model through `claude --bare` (model-chains.toml: runner claude, model openrouter/...)
            try:
                args, env = mc.claude_routed(a.model, routed_key, cwd=work)
            except (mc.ConfigError, mc.SecretError) as e:
                print(f"provider key: {e}", file=sys.stderr); return 1   # not 2: the chain's next reviewer may still run
            secrets = (env["ANTHROPIC_API_KEY"],)
            cmd = [claude_bin(), "-p", prompt, "--tools", TOOLS, *args]
        else:
            # No settings file from the reviewed tree (a .claude/settings.json in it could set hooks or a base URL).
            cmd = [claude_bin(), "-p", prompt, "--model", a.model, "--effort", a.effort, "--tools", TOOLS,
                   "--setting-sources", "", "--strict-mcp-config", "--output-format", "json", "--no-session-persistence"]
        t0 = time.time()
        try:
            p = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=a.limit * 60)
        except subprocess.TimeoutExpired:
            log.write_text(f"timeout after {a.limit} min\n")
            print(f"time limit ({a.limit} min) reached; log: {log}", file=sys.stderr); return 3
        secs = int(time.time() - t0)
        if any(s in p.stdout + p.stderr for s in secrets):  # nothing of this run is logged with the key in it
            log.write_text("output withheld: it contained the provider key\n")
            print(f"THE PROVIDER KEY APPEARED IN THE RUN'S OUTPUT: rotate it and tell {loopconfig.OWNER}",
                  file=sys.stderr); return 1
        log.write_text(f"rc={p.returncode}\n--- stdout\n{p.stdout}\n--- stderr\n{p.stderr}\n")
        try:
            env = json.loads(p.stdout)
        except ValueError:
            env = {}
        env = env if isinstance(env, dict) else {}
        text = env.get("result").strip() if isinstance(env.get("result"), str) else ""
        if p.returncode != 0 or env.get("is_error") or not text:
            if LIMIT.search(p.stdout + p.stderr) or (routed and "limit exceeded" in (p.stdout + p.stderr).lower()):
                if routed:
                    print(f"provider limit reached for {a.model} (key, guardrail or rate limit); log: {log}", file=sys.stderr); return 75
                print(f"CLAUDE USAGE LIMIT REACHED. Stop and tell {loopconfig.OWNER}; re-run once it has refilled. log: {log}", file=sys.stderr); return 75
            print(f"claude exited {p.returncode} with {'no' if not text else 'an error'} report; log: {log}", file=sys.stderr); return 1
        usage = env.get("usage") or {}
        tok = (usage.get("input_tokens") or 0) + (usage.get("output_tokens") or 0) or "?"
        who = f"{a.model} through claude --bare on its provider's API" if routed else f"Claude {a.model} (effort {a.effort})"
        report.write_text(f"# Review of {repo.name} {a.target}\n\n_{who}, tools {TOOLS} only, "
                          f"in a throwaway copy, {secs} s, {tok} tokens; unverified, check against the code. "
                          f"Patch: {patch.name}_\n\n{'> ' + note + chr(10) + chr(10) if note else ''}{text}\n")
        print(report)
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
