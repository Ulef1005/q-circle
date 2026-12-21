#!/usr/bin/env python3
"""Have a model draft a code change as a diff; the calling session applies it.

  coder-chain.py <repo> --brief FILE --files PATH [PATH ...] [--new PATH ...] [--context PATH ...]
                    [--model ID] [--limit MIN] [--out DIR] [--test CMD [--retries N] [--test-limit MIN]] [--allow-shrink]
  coder-chain.py --agent-model     prints the coder subagent's own model ([coder_agent] in the chain file)
  coder-chain.py --wait OUT [--for SECONDS]  blocks until the run that writes to OUT has ended (default 540 s)

The coder subagent calls this script for every piece of code it needs; it never picks a model itself.

A chain can take 20 to 60 minutes, and a foreground Bash call is cut off after 10. So start it with the Bash tool's
`run_in_background: true` (never `&` or `nohup`) and a fresh --out. Then call `--wait OUT` in the foreground, again and
again, until it stops answering 10 ("still running"); do not end your turn before that. `--wait` prints the DONE line
and exits with the run's exit code. When the run ends, in every case, it has written `<out>/DONE`, one
JSON line: {"exit": N, "patch": path or null, "answered_by": step or null, "family": family or null,
"failed_steps": [...]}. A caller that lost the run reads that file. An older DONE in <out> is removed when a run
starts; give every run its own --out, because two runs in one folder overwrite each other's DONE.

<repo> is a path, or a bare name resolved under your workspace folder. The model never touches the real repo: this
script copies ONLY the named files out of <repo>'s working tree into a throwaway git repository under <out> and runs the
model there. An OpenCode or `claude --bare` step edits copies of the named files (edit mode: it reads and edits there
only, and this script builds the patch from what it wrote); an answer that holds a fenced ```diff block and edits nothing
is still taken as a diff. Every draft is checked, never applied to <repo>:

  * every path must be one of --files or --new (no `..`, no absolute path, no rename, no binary, no mode change);
  * `git apply --check` in the throwaway copy, then `--recount` when the model's hunk counts are wrong (it often
    miscounts); the patch that is written is regenerated from the applied copy, so its counts are right.

Result: <out>/<slug>.patch (what the session applies with `git apply`), <slug>.log (raw output), <slug>.md (a short
report). The session reads the diff, applies it in its own worktree, runs the tests and the gate, and commits. The code
goes to the provider of the step that answers (model-chains.toml: Anthropic on your own Claude login, or OpenRouter
and the host it picks). --files and
--context are the whole of what leaves the machine: files that look like secrets (.env, keys, tokens, credentials) are
refused.

All paths (--files, --new, --context) are relative to <repo> and must lie inside it: an absolute path or one with `..`
(a context file in a scratchpad) is refused as an unsafe path; copy such a file into the repo first.
When a diff will not apply, two repairs are tried and named in the report: a section that only appends lines at the end
of an editable file is appended, and hunks whose old text occurs exactly once are applied by that text. Anything else is
rejected.
--brief FILE   what to change and why (plain text); --files existing files the change may modify;
--new          paths the change may create; --context existing files shown to the model but not editable.
In edit mode the script refuses a change that holds a symlink, a file outside --files/--new/--context, a changed
context or agent file, an OpenCode config, non-UTF-8 text, a provider key in any file, or a shrink of over 40% of a file
without --allow-shrink (collect_edits).
--test CMD: the patch is applied in a throwaway worktree of <repo> at HEAD plus the working tree's changes, CMD runs
there (no provider key in its environment; ignored files such as .venv are not there, so use absolute paths), and on
failure the same step gets the output and tries again, at most --retries times; then the next step. It is a
pre-filter: the session still tests. The environment filter removes variables by NAME only (keys, tokens, GH_, AWS_
and the like); it is not a sandbox: credentials inside other values or files stay reachable by the model-written code
it runs.
Exit: 0 patch written, 1 no step produced a usable patch (or a key problem), 2 usage or refused input or nothing could
run, 3 every attempt ran into the time limit or the --deadline, 4 no step passed --test (the last patch is written anyway, the report says
it fails), 75 usage limit on every engine tried.

The chain is DATA in scripts/model-chains.toml, section [[draft]]: the models, their providers and their order are
changed there, not in this script. --engine auto (default) starts at the first step, or at the step named by --model,
and moves on to the next step on any failure of a step: a usage limit, a missing binary, an empty answer, no diff, a
diff that does not apply, no change, a refused draft, a time limit or a test that keeps failing. Only a provider-key
problem is final. The report names every step tried, so the code may have gone to several providers. A model that is not
a step runs alone with no fallback. When every step is used up the session asks the owner; nothing substitutes. The
answering step's model family is printed (author family): review the change with reviewer-chain.py --author <family>,
so the author's own family is skipped.
"""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loopconfig

LIMIT = re.compile(r"quota|rate.?limit|usage.?limit|\b429\b|exhaust|credits", re.I)   # `usage limit`: the Claude login


def is_local_claude(model):
    """A Claude model on your own Claude login: a plain id (`claude-sonnet-5-5`), optionally with `#effort`."""
    return (model or "").startswith("claude-")


BINARY = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tar", ".db", ".sqlite",
          ".woff", ".woff2", ".ttf", ".otf", ".mp3", ".mp4", ".wav", ".m4a", ".bin", ".so", ".dylib", ".jar"}
MAX_FILE, MAX_TOTAL = 200_000, 400_000
TRUNCATED = re.compile(r"<truncated \d+ bytes>")
FENCE = re.compile(r"```(?:diff|patch)[^\n]*\n(.*?)```", re.S)
PROTOCOL = ("Protocol: you are a code drafter. Use NO tool: do not read, search, list, write or run anything; every "
            "file you need is quoted below. Answer with the complete change as ONE fenced ```diff block in unified "
            "diff format with `diff --git a/<path> b/<path>` headers, paths relative to the repository root, and "
            "nothing else of substance (at most two sentences before the block). Change only the files listed as "
            "EDITABLE and create only the files listed as NEW; files listed as CONTEXT are read-only. Do not rename "
            "or delete files, do not touch binaries. Keep hunks minimal and make the context lines exact copies of "
            "the quoted text.\n")


class Refused(Exception):
    pass


DRAFTER_AGENT = """---
description: Code drafter. Answers with a diff; no tools.
mode: primary
permissions:
""" + "".join(f"  - action: {act}\n    resource: \"*\"\n    effect: deny\n" for act in
              ("edit", "shell", "read", "webfetch", "websearch", "subagent", "execute", "external_directory")) + """---
Answer with the requested diff only. Use no tool.
"""

# Edit mode: the OpenCode step edits COPIES of the named files in the run directory and this script builds the patch,
# so a model never has to quote context lines exactly. A later
# rule wins, so the denies come last: read and edit inside the run directory only, OpenCode's own config never, and no
# shell, web, subagent or outside path. This is OpenCode's rule set, not an OS sandbox; collect_edits checks the result.
# A probe showed an outside read and a ../ write refused (external_directory), writes to opencode.json and the agent
# file refused (edit), no shell or web tool offered. Still offered and not removable by a deny: opencode_worktree_remove,
# which acts only on worktrees in OpenCode's own saved list (none for a run directory).
DRAFTER_EDIT_AGENT = """---
description: Code drafter. Edits copies of the named files in this directory; no other tools.
mode: primary
permissions:
  - action: "*"
    resource: "*"
    effect: deny
  - action: read
    resource: "*"
    effect: allow
  - action: edit
    resource: "*"
    effect: allow
  - action: edit
    resource: ".opencode/*"
    effect: deny
  - action: edit
    resource: "opencode.json*"
    effect: deny
""" + "".join(f"  - action: {act}\n    resource: \"*\"\n    effect: deny\n" for act in
              ("shell", "webfetch", "websearch", "subagent", "execute", "external_directory")) + """---
Edit the named files in place. Run no command. Answer with one sentence when done.
"""
EDIT_PROTOCOL = ("Protocol: you are a code drafter. The files listed below are copies in the current directory. Read the "
                 "ones you need with the read tool and make the change by editing them in place with the edit or write "
                 "tool: change only files listed as EDITABLE, create only files listed as NEW, never touch files listed "
                 "as CONTEXT or anything else. Run no command. Write every file completely: never leave placeholders such "
                 "as 'rest unchanged'. Do not rename or delete files. When done, answer with one sentence.\n")
EDIT_AGENT_PATH = ".opencode/agents/drafter.md"
SHRINK = 0.4   # an edited file that loses more than this share of its lines (from 20 lines up) is refused unless --allow-shrink


def run_opencode(prompt, model, run_dir, limit, edit=False):
    """opencode in the run directory with a project-level `drafter` agent. Diff mode: the directory is empty and the
    agent denies every tool, so the model can only answer in text (the default agent writes
    anywhere and has network). Edit mode: the directory holds copies of the named files and the agent may read and edit
    there only (DRAFTER_EDIT_AGENT); collect_edits judges what it wrote."""
    oc = os.environ.get("OPENCODE_BIN") or shutil.which("opencode")
    if not oc or not os.access(oc, os.X_OK):
        return dict(kind="missing", summary=f"opencode not found or not executable: {oc}", stdout="", stderr="")
    agents = Path(run_dir) / ".opencode" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / "drafter.md").write_text(DRAFTER_EDIT_AGENT if edit else DRAFTER_AGENT)
    try:  # a step's own provider key (model-chains.toml `key`), for this run only
        key = mc.key_env("draft", model, runner="opencode")
    except (mc.ConfigError, mc.SecretError) as e:
        return dict(kind="refused", summary=f"provider key: {e}", stdout="", stderr="")
    found = mc.project_config(run_dir, ignore=[agents / "drafter.md"])
    # An OpenCode config above the run dir: a keyless edit-mode step is skipped (it could widen the edit rules); a keyed
    # step is refused, which ends the chain, because the config could also send the key elsewhere.
    if found and edit and not key:
        return dict(kind="unusable", summary=f"OpenCode config {found} above the run directory could change the edit rules; step skipped",
                    stdout="", stderr="")
    if found and key:
        return dict(kind="refused", summary=f"provider key: {found} could send the key elsewhere; not drafted with a keyed model",
                    stdout="", stderr="")
    # --title: without it OpenCode sends the first message to a second model to name the session, a provider no chain
    # step names.
    cmd = [oc, "run", "--standalone", "--agent", "drafter", "--title", "coder-chain draft", "-m", model, "--format", "json", prompt]
    try:
        p = subprocess.run(cmd, cwd=run_dir, env=dict(os.environ, PWD=str(run_dir), **key), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=limit * 60)
    except subprocess.TimeoutExpired:
        return dict(kind="timeout", summary="timeout", stdout="", stderr="")
    except OSError as e:   # the program cannot be started: the next step may work
        return dict(kind="missing", summary=f"cannot start: {e}", stdout="", stderr="")
    out, errout = p.stdout, p.stderr
    if any(secret in out + errout for secret in key.values()):  # nothing of this run is logged or used with the key in it
        return dict(kind="refused", stdout="", stderr="", summary=f"THE PROVIDER KEY APPEARED IN THE RUN'S OUTPUT: rotate it and tell {loopconfig.OWNER}")
    parts, err, tools = [], "", 0
    for line in out.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") == "text":
            parts.append(e.get("part", {}).get("text", ""))
        elif e.get("type") == "error":
            err += json.dumps(e.get("error", e)) + "\n"
        elif e.get("type") == "tool_use":
            tools += 1
    text = "".join(parts).strip()
    hit = bool(LIMIT.search(err + p.stderr) or "free-limit" in err)
    # In edit mode the answer is the files, so the text may be empty. A limit error counts only when the model did
    # nothing (no tool call, no text): a retried 429 inside a run that then finished must not discard its edits.
    done = p.returncode == 0 and (text or edit) and not (hit and not text and not tools)
    kind = "ok" if done else ("limit" if hit else "empty")
    secrets = tuple(v.encode() for v in key.values() if v)
    # A checker, never the key itself: the result is logged and reported, so it must not hold the value.
    has_key = (lambda data, _s=secrets: any(s in data for s in _s))
    return dict(kind=kind, summary=f"rc={p.returncode} tool calls={tools}", stdout=p.stdout, stderr=p.stderr + err,
                text=text, env=dict(denied_actions=[] if edit else [{}] * tools, has_key=has_key))


def run_claude(prompt, model, run_dir, limit, edit=False):
    """`claude -p` on your own login, or `claude -p --bare` on an OpenRouter model (model_chain.claude_routed). Edit mode: the run directory holds copies of the named files and the model
    gets only Read, Edit and Write; `acceptEdits` approves edits inside that directory and the headless run refuses
    anything outside it (an edit outside is refused, the file untouched). collect_edits
    judges what it wrote. Diff mode: no tools, the model answers in text."""
    cl = os.environ.get("CLAUDE_BIN") or shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    if not os.access(cl, os.X_OK):
        return dict(kind="missing", summary=f"claude not found or not executable: {cl}", stdout="", stderr="")
    local = is_local_claude(model)
    if not local and not mc.is_routed(model):
        return dict(kind="unusable", summary=f"the claude runner drafts only claude-* and openrouter/ models, not {model}; step skipped",
                    stdout="", stderr="")
    if local:
        # A Claude model on your own Claude login, as in the review chain: no provider key, no settings file from the run directory, no MCP server, nothing saved. The
        # environment keeps the login but drops a caller's ANTHROPIC_ variables, so an API key or base URL cannot redirect it.
        base, _, effort = model.partition("#")
        args = ["--model", base, *(["--effort", effort] if effort else []), "--setting-sources", "",
                "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("ANTHROPIC_", "OPENROUTER_", "DEEPSEEK_", "CLAUDE_CODE_USE_"))}   # no Bedrock/Vertex/Foundry switch
        env.update(PWD=str(run_dir), CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")   # no --bare: it would skip the subscription login
    else:
        try:
            args, env = mc.claude_routed(model, mc.key_env("draft", model, runner="claude"), cwd=run_dir)
        except (mc.ConfigError, mc.SecretError) as e:
            return dict(kind="refused", summary=f"provider key: {e}", stdout="", stderr="")
    tools = ["--tools", "Read,Edit,Write", "--permission-mode", "acceptEdits"] if edit else ["--tools", ""]
    cmd = [cl, "-p", prompt, *tools, *args]
    try:
        p = subprocess.run(cmd, cwd=run_dir, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=limit * 60)
    except subprocess.TimeoutExpired:
        return dict(kind="timeout", summary="timeout", stdout="", stderr="")
    except OSError as e:   # the program cannot be started: the next step may work
        return dict(kind="missing", summary=f"cannot start: {e}", stdout="", stderr="")
    secret = env.get("ANTHROPIC_API_KEY", "")
    if secret and secret in p.stdout + p.stderr:
        return dict(kind="refused", stdout="", stderr="", summary=f"THE PROVIDER KEY APPEARED IN THE RUN'S OUTPUT: rotate it and tell {loopconfig.OWNER}")
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = {}
    out = out if isinstance(out, dict) else {}
    text = out.get("result") if isinstance(out.get("result"), str) else ""
    text = text.strip()
    turns = out.get("num_turns") or 0
    done = p.returncode == 0 and bool(out) and not out.get("is_error") and (text or edit)
    # Limit words only in error-bearing text: the JSON envelope's numbers and ids (durations, token counts, uuids) or
    # echoed tool input could otherwise match `429` or `quota`.
    errtext = p.stderr + (p.stdout if not out else (text if out.get("is_error") else "") + str(out.get("error") or ""))
    hit = not done and bool(LIMIT.search(errtext) or "limit exceeded" in errtext.lower())
    kind = "ok" if done else ("limit" if hit else "empty")
    data = secret.encode()
    has_key = (lambda blob, _s=data: bool(_s) and _s in blob)
    denials = out.get("permission_denials") or []
    usage = out.get("usage") if isinstance(out.get("usage"), dict) else {}
    used = {"total_tokens": (usage.get("input_tokens") or 0) + (usage.get("output_tokens") or 0)} if usage else {}
    return dict(kind=kind, summary=f"rc={p.returncode} turns={turns} denials={len(denials)}", stdout=p.stdout,
                stderr=p.stderr, text=text, env=dict(denied_actions=[] if edit else denials, has_key=has_key, usage=used))


RUNNERS = {"opencode": run_opencode, "claude": run_claude}
EDIT_RUNNERS = ("opencode", "claude")   # runners that edit file copies (edit mode) instead of answering with a diff
# The coding chain (which models, which order) is DATA in scripts/model-chains.toml, not here. Every failure of a step
# moves on to the next step, except a provider-key problem. Steps are (engine, model, family).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import model_chain as mc
import review_common as RC
SECRETISH = RC.SECRETISH  # one list for drafts and review contexts
AGENT_MODELS = ("sonnet", "opus", "haiku", "fable")   # the Agent tool's model names


def agent_model(path=None):
    """The coder subagent's own model, from the chain file's [coder_agent] table. The session passes it as the Agent tool's `model`. Every problem is a ConfigError:
    no default, no fallback."""
    import tomllib
    if path is not None and not str(path):
        raise mc.ConfigError("empty chain file path")
    p = Path(path) if path is not None else mc.config_path()
    try:
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise mc.ConfigError(f"{p}: cannot read the chain file: {e}") from e
    v = data.get("version")
    if type(v) is not int or v != mc.SCHEMA:
        raise mc.ConfigError(f"{p}: version {v!r}, this script reads version {mc.SCHEMA}: update the script")
    agent = data.get("coder_agent")
    if not isinstance(agent, dict):
        raise mc.ConfigError(f"{p}: [coder_agent] must be one table with a `model` key (got {type(agent).__name__})")
    model = agent.get("model")
    if not isinstance(model, str) or model not in AGENT_MODELS:
        raise mc.ConfigError(f"{p}: [coder_agent] model must be one of {', '.join(AGENT_MODELS)} (got {model!r})")
    return model


def wait_done(argv):
    """`--wait OUT [--for SECONDS]`: block until OUT/DONE exists. Exit 10 = not yet, else the run's own exit code."""
    ap = argparse.ArgumentParser(prog="coder-chain.py")
    ap.add_argument("--wait", required=True, metavar="OUT")
    ap.add_argument("--for", dest="seconds", type=float, default=540)
    a = ap.parse_args(argv)
    if not 0 <= a.seconds <= 590:
        ap.error("--for must be 0 to 590 seconds")
    done = Path(a.wait).expanduser() / "DONE"
    end = time.monotonic() + a.seconds
    while True:
        try:
            line = done.read_text().strip()
            code = int(json.loads(line)["exit"])
            print(line)
            return code
        except (OSError, ValueError, KeyError, TypeError, OverflowError):   # not there yet, or half written
            if time.monotonic() >= end:
                print(f"still running: no {done} yet; call --wait again (if the background job has ended, it died: read its output)")
                return 10
            time.sleep(min(2, a.seconds))


if __name__ == "__main__" and sys.argv[1:2] == ["--wait"]:   # before the chain file is read: it may change mid-run
    sys.exit(wait_done(sys.argv[1:]))

# Answered before the [[draft]] chain is loaded, so a draft problem cannot block it.
if __name__ == "__main__" and sys.argv[1:] == ["--agent-model"]:
    try:
        print(agent_model())
    except mc.ConfigError as e:
        sys.exit(f"coder-chain: {e}")
    sys.exit(0)
try:
    _CFG = mc.load("draft")
except mc.ConfigError as e:
    sys.exit(f"coder-chain: model chains file: {e}")
for _st in _CFG.steps:
    if _st.runner not in RUNNERS:
        sys.exit(f"coder-chain: step `{_st.name}` has runner `{_st.runner}`, which drafting cannot run ({', '.join(RUNNERS)} only)")
CHAIN = [(st.runner, st.model, st.family) for st in _CFG.steps]
DEFAULT_MODEL = CHAIN[0][1]    # the first step


def step_name(engine, model):
    """The chain step's name for the Drafted-by line; a model outside the chain is named by runner and model."""
    return next((st.name for st in _CFG.steps if st.runner == engine and st.model == model), f"{engine} {model}")


def build_engines(model, engine):
    """The steps to try, as [(engine, model, family)]. A --model that is a step of the chain starts the chain there;
    any other model is one single step and never falls back."""
    names = [m for _, m, _ in CHAIN]
    if model and model not in names:
        if engine == "opencode":   # OpenCode has its own model ids and variants: not checked against ROUTES
            parts = model.split("#", 1)[0].split("/")
            vendor = parts[1] if model.startswith("openrouter/") and len(parts) > 1 else parts[0]
            return [("opencode", model, mc.FAMILY_OF_VENDOR.get(vendor, "unknown"))]
        if model.split("/", 1)[0] in mc.ROUTES and not mc.is_routed(model):
            raise mc.ConfigError(f"not a valid {model.split('/', 1)[0]}/ model id: {model!r}")
        local = is_local_claude(model)
        if engine == "claude" and not mc.is_routed(model) and not local:
            raise mc.ConfigError(f"--engine claude drafts only claude-* and openrouter/<vendor>/<model> ids, not {model!r}")
        if engine == "claude" or (engine == "auto" and (mc.is_routed(model) or local)):
            # A chain step's own model with an #effort suffix keeps that step's family (an OpenRouter preset id such as
            # openrouter/@preset/<name> names no vendor).
            base = model.split("#", 1)[0]
            fam = next((f for _, m, f in CHAIN if m.split("#", 1)[0] == base), None)
            vendor = model.split("/")[1] if mc.is_openrouter(model) else model.split("/")[0]
            return [("claude", model, fam or ("claude" if local else mc.FAMILY_OF_VENDOR.get(vendor, "unknown")))]
        raise mc.ConfigError(f"{model!r} is not a step of the chain: name a claude-* or an openrouter/<vendor>/<model> id or add the model to model-chains.toml")
    steps = CHAIN[names.index(model):] if model else CHAIN
    if engine in EDIT_RUNNERS:
        steps = [st for st in steps if st[0] == engine]
    if not steps:
        raise mc.ConfigError(f"no step of the chain{' from ' + model if model else ''} has runner {engine}: check --engine and --model against model-chains.toml")
    return list(steps)


def git(cwd, *args):
    """Run git; stdout and stderr come back as str with every byte kept (text mode would turn CRLF into LF)."""
    r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "diff.context=3", "-c", "user.name=draft", "-c", "user.email=draft@localhost",
                        "-c", "commit.gpgsign=false", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True)
    return subprocess.CompletedProcess(r.args, r.returncode, r.stdout.decode(errors="surrogateescape"),
                                       r.stderr.decode(errors="surrogateescape"))


def clean_rel(p):
    """A repo-relative path or Refused: no absolute path, no `..`, no leading `./`, no empty or odd names."""
    q = Path(p)
    if not p or q.is_absolute() or ".." in q.parts or str(q) in (".", "") or p.startswith("-") or "\0" in p:
        raise Refused(f"unsafe path: {p!r} (paths must be relative to the repo and inside it)")
    return q.as_posix()


def read_source(repo, rel, editable):
    f = repo / rel
    if ".git" in Path(rel).parts:
        raise Refused(f"{rel} is inside .git")
    if f.is_symlink():
        raise Refused(f"{rel} is a symlink")
    try:
        f.resolve().relative_to(repo)
    except ValueError:
        raise Refused(f"{rel} resolves outside the repository (a symlinked directory?)") from None
    if not f.is_file():
        raise Refused(f"{rel} is not an existing file in {repo}" + (" (use --new to create it)" if editable else ""))
    if f.suffix.lower() in BINARY:
        raise Refused(f"{rel} is binary")
    if SECRETISH.search(rel):
        raise Refused(f"{rel} looks like a secret file; it is never sent")
    if f.stat().st_size > MAX_FILE:
        raise Refused(f"{rel} is over {MAX_FILE} bytes")
    try:
        return f.read_bytes().decode()  # bytes, not read_text(): CRLF must reach the copy unchanged
    except UnicodeDecodeError:
        raise Refused(f"{rel} is not UTF-8 text") from None


def extract_diff(text):
    blocks = FENCE.findall(text or "")
    if blocks:
        body = blocks[-1]
    else:
        m = re.search(r"^diff --git .*", text or "", re.M)
        body = (text or "")[m.start():] if m else ""
    body = body.strip("\n")
    return body + "\n" if body.strip() else ""


def diff_paths(diff):
    """The (old, new) paths of every file section; Refused for renames, binaries, deletions-by-rename."""
    paths = []
    for ln in diff.splitlines():
        if ln.startswith(("rename from ", "rename to ", "copy from ", "copy to ", "similarity index ")):
            raise Refused("the diff renames or copies a file")
        if ln.startswith(("GIT binary patch", "Binary files ")):
            raise Refused("the diff touches a binary file")
        if ln.startswith(("old mode ", "new mode ")):
            raise Refused("the diff changes a file mode")
        if ln.startswith("diff --git "):
            m = re.match(r"diff --git a/(\S+) b/(\S+)$", ln)
            if not m:
                raise Refused(f"cannot read the header: {ln[:80]}")
            if m[1] != m[2]:
                raise Refused(f"the diff renames {m[1]} to {m[2]}")
            paths.append(m[2])
    if not paths:
        raise Refused("the answer has no `diff --git` section")
    return paths


def repair_new_files(diff, new):
    """Models write `--- a/<path>` for a file they create; git wants `--- /dev/null`. Fixed for --new paths only,
    and only in a section that declares `new file mode`."""
    out, cur = [], None
    for ln in diff.splitlines(keepends=True):
        m = re.match(r"diff --git a/(\S+) b/(\S+)", ln)
        if m:
            cur = m[2] if m[2] in new else None
            isnew = False
        elif cur and ln.startswith("new file mode"):
            isnew = True
        elif cur and ln.startswith("--- a/") and ln[6:].strip() == cur and (out and any(o.startswith("new file mode") for o in out[-3:])):
            ln = "--- /dev/null" + ("\r\n" if ln.endswith("\r\n") else "\n")
        out.append(ln)
    return "".join(out)


def split_sections(diff):
    """The diff as a list of (path, text), one per `diff --git` section."""
    out = []
    for ln in diff.splitlines(keepends=True):
        m = re.match(r"diff --git a/(\S+) b/(\S+)", ln)
        if m:
            out.append([m[2], ""])
        if out:
            out[-1][1] += ln
    return [(a, b) for a, b in out]


def eof_additions(section, content, path):
    """The lines a section only appends at the end of `content`, else None. Fallback for a patch that will not apply
    because its context lines are wrong (for example a file with lines over 1,000 characters): taken
    only when the section has one hunk, no deletion, context followed by additions, and the hunk's old range ends at
    the file's last line, so the addition cannot belong anywhere else."""
    lines = [ln for ln in section.splitlines(keepends=True)]
    if any(ln.startswith("\\") for ln in lines):   # a no-newline marker: left to git
        return None
    hunks = [i for i, ln in enumerate(lines) if ln.startswith("@@ ")]
    if len(hunks) != 1 or not content.endswith("\n") or "\r" in content:
        return None
    head = [ln.rstrip("\n") for ln in lines[:hunks[0]]]   # nothing but the plain headers for this one path
    if head[:1] != [f"diff --git a/{path} b/{path}"] or head[-2:] != [f"--- a/{path}", f"+++ b/{path}"] \
            or any(not h.startswith("index ") for h in head[1:-2]):
        return None
    m = re.match(r"@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", lines[hunks[0]])
    if not m:
        return None
    start, count = int(m[1]), int(m[2]) if m[2] is not None else 1
    nlines = content.count("\n")
    body = [ln for ln in lines[hunks[0] + 1:] if not ln.startswith("\\")]
    kinds = "".join("+" if ln.startswith("+") else " " if ln.startswith(" ") or ln.strip("\r\n") == "" else "?" for ln in body)
    if not re.fullmatch(r" *\++", kinds):
        return None
    ctx = kinds.index("+")   # the real context lines, not the header's count
    # the model's numbers are not trusted: the declared old count must equal the context really shown, and that
    # context must end at the file's last line (a hunk with no context says "insert after line <start>")
    if count != ctx or (start + ctx - 1 if ctx else start) != nlines:
        return None
    return "".join(ln[1:] if ln.endswith("\n") else ln[1:] + "\n" for ln in body if ln.startswith("+"))


def plain_section(section, path):
    """True when a section only modifies `path`: its --- and +++ headers name that same path and it has no mode,
    new, deleted, rename, copy or binary line. content_apply writes the file by the `diff --git` path, so a section
    whose headers name another file must not reach it (git would have applied it to that other file)."""
    head = section.split("\n@@ ", 1)[0].splitlines()[1:]
    for ln in head:
        if ln.startswith("--- "):
            if ln[4:].strip() != f"a/{path}":
                return False
        elif ln.startswith("+++ "):
            if ln[4:].strip() != f"b/{path}":
                return False
        elif not ln.startswith("index "):
            return False
    return any(ln.startswith("--- ") for ln in head) and any(ln.startswith("+++ ") for ln in head)


def content_apply(section, content):
    """Apply a section's hunks by their text, not their numbers, else None. For hand-written diffs whose line counts
    are wrong and whose last hunk ends on a changed line with no context after it, which git apply refuses even with --recount. Each hunk's old text (context and removed
    lines) must occur exactly once in the file, after the previous hunk, and must hold at least one line that is not
    blank; hunks are applied in order. A line that is empty in the diff counts as an empty context line."""
    if "\r" in content:
        return None
    lines = section.splitlines(keepends=True)
    starts = [i for i, ln in enumerate(lines) if ln.startswith("@@ ")]
    if not starts:
        return None
    hunks = []
    for n, i in enumerate(starts):
        if not re.fullmatch(r"@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@(?: [^\x00]*)?\n?", lines[i]):
            return None
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        old, new = [], []
        for ln in lines[i + 1:end]:
            if ln.startswith("\\"):   # "\ No newline at end of file": not handled here, git's own apply must take it
                return None
            body = ln[1:] if ln[:1] in " +-" else ("" if ln.strip("\r\n") == "" else None)
            if body is None:
                return None
            if not body.endswith("\n"):
                body += "\n"
            if ln[:1] == "+":
                new.append(body)
            elif ln[:1] == "-":
                old.append(body)
            else:
                old.append(body); new.append(body)
        if not any(x.strip() for x in old):
            return None
        hunks.append(("".join(old), "".join(new)))
    def line_starts(text, needle, start):
        at = text.find(needle, start)
        while at >= 0:
            if at == 0 or text[at - 1] == "\n":
                yield at
            at = text.find(needle, at + 1)

    out, pos = content, 0
    for old, new in hunks:
        found = list(line_starts(out, old, pos))
        if len(found) != 1:
            return None
        at = found[0]
        out = out[:at] + new + out[at + len(old):]
        pos = at + len(new)
    return out


def apply_with_eof_fallback(base, work, diff, editable):
    """When the whole diff will not apply: sections that apply alone go through git apply, sections whose hunks match
    the file's text exactly once are applied by text (content_apply), sections that only append at the end of an
    editable file are appended by hand. Returns (ok, error text, appended files, text-matched files)."""
    good, appended, matched_paths = [], [], []
    for path, text in split_sections(diff):
        one = work / "one.diff"
        one.write_bytes(text.encode(errors="surrogateescape"))
        if git(base, "apply", "--check", str(one)).returncode == 0 or git(base, "apply", "--check", "--recount", str(one)).returncode == 0:
            good.append(text); continue
        add = None
        if path in editable and (base / path).is_file():
            content = (base / path).read_bytes().decode(errors="surrogateescape")
            matched = content_apply(text, content) if plain_section(text, path) else None
            if matched is not None:
                (base / path).write_bytes(matched.encode(errors="surrogateescape"))
                matched_paths.append(path)
                continue
            add = eof_additions(text, content, path)
        if add is None:
            return False, f"{path}: the section does not apply", [], []
        with open(base / path, "ab") as f:
            f.write(add.encode(errors="surrogateescape"))
        appended.append(path)
    if good:
        gd = work / "good.diff"
        gd.write_bytes("".join(good).encode(errors="surrogateescape"))
        r = git(base, "apply", "--recount", str(gd))
        if r.returncode != 0:
            return False, r.stderr.strip()[:300], [], []
    return True, "", appended, matched_paths


def check_result(raw, editable, new):
    """Judge what the applied diff really did (git's own account, not the model's headers): only a modified
    --files entry or an added --new entry, as a regular file, no deletion, no type or mode change, no symlink."""
    fields = raw.split("\0")
    i = 0
    while i + 1 < len(fields) and fields[i].startswith(":"):
        meta, path = fields[i].split(), fields[i + 1]
        i += 2
        old_mode, new_mode, status = meta[0].lstrip(":"), meta[1], meta[4][0]
        if status == "M" and path in editable and old_mode == new_mode and new_mode in ("100644", "100755"):
            continue
        if status == "A" and path in new and new_mode == "100644":
            continue
        raise Refused(f"the applied diff does more than modify or add the named files: {status} {path} "
                      f"({old_mode} to {new_mode})")
    if i == 0:
        raise Refused("the applied diff changes no file")


class Fail(Exception):
    """An attempt of one step that produced no usable patch; the chain moves on to the next step."""


class NoChange(Fail):
    """Edit mode: the model wrote nothing; an answer that holds a diff is then taken as a diff."""


class KeyLeak(Exception):
    """A provider key appeared in what a model wrote: final, never a reason to try the next provider."""


def reset_base(base):
    git(base, "reset", "-q", "--hard", "HEAD"); git(base, "clean", "-qfdx")


def patch_from_base(base, editable, new):
    """The staged change in the baseline copy, after check_result: (patch text, stat)."""
    git(base, "add", "-A", "-f")
    final = git(base, "diff", "--cached", "--binary").stdout
    if not final.strip():
        raise Fail("the draft changes nothing")
    try:
        check_result(git(base, "diff", "--cached", "--raw", "-z", "--no-renames").stdout, set(editable), set(new))
    except Refused as e:
        raise Fail(f"draft refused: {e}") from None
    return final, git(base, "diff", "--cached", "--stat").stdout.strip()


def diff_attempt(base, work, text, editable, new):
    """Diff mode: the model's fenced diff, checked and applied in the baseline copy. Returns (patch, stat, notes)."""
    diff = extract_diff(text)
    if not diff:
        cut = TRUNCATED.search(text or "")
        if cut:   # name a prompt that was cut, instead of "no diff block"
            raise Fail(f"the provider cut the prompt ({cut.group(0)}): the brief and files are too large for this step")
        raise Fail("the answer holds no diff block")
    try:
        paths = diff_paths(diff)
        allowed = set(editable) | set(new)
        bad = sorted({q for q in paths if q not in allowed})
        if bad:
            raise Refused(f"the diff touches files that are not allowed: {', '.join(bad)}")
        for q in paths:
            if clean_rel(q) != q:
                raise Refused(f"unsafe path in the diff: {q}")
        dups = sorted({q for q in paths if paths.count(q) > 1})
        if dups:
            raise Refused(f"the diff has two sections for {', '.join(dups)}")
    except Refused as e:
        raise Fail(f"draft refused: {e}") from None
    diff = repair_new_files(diff, set(new))
    (work / "draft.diff").write_bytes(diff.encode(errors="surrogateescape"))
    notes, recount = [], False
    chk = git(base, "apply", "--check", str(work / "draft.diff"))
    if chk.returncode != 0:
        recount = True
        chk = git(base, "apply", "--check", "--recount", str(work / "draft.diff"))
    if chk.returncode != 0:
        ok, why_not, appended, matched = apply_with_eof_fallback(base, work, diff, set(editable))
        if not ok:
            raise Fail(f"the diff does not apply to the named files, even with --recount: {chk.stderr.strip()[:300]} ({why_not})")
        recount = False
        if matched:
            notes.append("Applied by matching the hunks' text, because the line numbers or counts were wrong: "
                         + ", ".join(matched) + ".")
        if appended:
            notes.append("Appended at the end of the file because the context lines did not match: " + ", ".join(appended)
                         + ". Check the placement.")
    else:
        ap_ = git(base, "apply", *(["--recount"] if recount else []), str(work / "draft.diff"))
        if ap_.returncode != 0:
            raise Fail(f"git apply failed in the copy: {ap_.stderr.strip()[:300]}")
    if recount:
        notes.append("Hunk counts repaired with --recount.")
    final, stat = patch_from_base(base, editable, new)
    return final, stat, notes


def seed_run_dir(run_dir, texts):
    """Edit mode: fresh copies of the named files (bytes, so CRLF stays) in an otherwise empty run directory."""
    shutil.rmtree(run_dir, ignore_errors=True); run_dir.mkdir(parents=True)
    for rel, txt in texts.items():
        (run_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (run_dir / rel).write_bytes(txt.encode())


def collect_edits(run_dir, texts, editable, new, context, has_key, allow_shrink):
    """What an edit-mode model wrote, judged file by file: {path: bytes} of changed or created files, plus notes.
    Refused (Fail) on a symlink or special file, any path outside EDITABLE, NEW and CONTEXT, a changed CONTEXT file,
    a changed agent file, an OpenCode config, non-UTF-8 or oversized content, or a big unexplained shrink; KeyLeak when
    a provider key is in any file. A deleted EDITABLE file is not carried over (deleting stays the session's)."""
    import hashlib
    allowed = set(editable) | set(new) | set(context) | {EDIT_AGENT_PATH}
    agent_sum = hashlib.sha256(DRAFTER_EDIT_AGENT.encode()).hexdigest()
    seen, changes, notes = set(), {}, []
    for root, dirs, files in os.walk(run_dir, followlinks=False):
        for name in dirs + files:
            f = Path(root) / name
            rel = f.relative_to(run_dir).as_posix()
            st = os.lstat(f)
            import stat as S
            if S.S_ISLNK(st.st_mode):
                raise Fail(f"draft refused: {rel} is a symlink")
            if S.S_ISDIR(st.st_mode):
                continue
            if not S.S_ISREG(st.st_mode):
                raise Fail(f"draft refused: {rel} is not a regular file")
            data = f.read_bytes()
            seeded = texts.get(rel)
            if (seeded is None or data != seeded.encode()) and has_key(data):   # only what the model wrote or changed
                raise KeyLeak(rel)
            if Path(rel).name.startswith("opencode.json") or (rel.startswith(".opencode/") and rel != EDIT_AGENT_PATH):
                raise Fail(f"draft refused: the model wrote OpenCode config {rel}")
            if rel not in allowed:
                raise Fail(f"draft refused: the model wrote {rel}, which is not a named file")
            seen.add(rel)
            if rel == EDIT_AGENT_PATH:
                if hashlib.sha256(data).hexdigest() != agent_sum:
                    raise Fail("draft refused: the model changed its own agent file")
                continue
            if rel in context and rel not in editable:
                if data != texts[rel].encode():
                    raise Fail(f"draft refused: the model changed the CONTEXT file {rel}")
                continue
            if len(data) > MAX_FILE:
                raise Fail(f"draft refused: {rel} is over {MAX_FILE} bytes after the edit")
            try:
                now = data.decode()
            except UnicodeDecodeError:
                raise Fail(f"draft refused: {rel} is not UTF-8 text after the edit") from None
            if rel in editable:
                if data == texts[rel].encode():
                    continue
                before, after = texts[rel].count("\n"), now.count("\n")
                if before >= 20 and after < before * (1 - SHRINK) and not allow_shrink:
                    raise Fail(f"draft refused: {rel} shrank from {before} to {after} lines (a cut-off rewrite?); "
                               "pass --allow-shrink if the brief removes that much")
            changes[rel] = data
    for rel in editable:
        if rel not in seen:
            notes.append(f"The model deleted {rel}; the original is kept (deleting stays the session's).")
    return changes, notes


def edit_attempt(base, run_dir, texts, editable, new, context, has_key, allow_shrink):
    """Edit mode: carry the model's file contents into the baseline copy and build the patch there."""
    changes, notes = collect_edits(run_dir, texts, editable, new, context, has_key, allow_shrink)
    if not changes:
        raise NoChange("the model changed no file")
    for rel, data in changes.items():
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_bytes(data)
    final, stat = patch_from_base(base, editable, new)
    return final, stat, notes


SECRET_ENV = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|^GH_|^GITHUB_|^AWS_|^AZURE_|^GOOGLE_|^OPENROUTER|^ANTHROPIC", re.I)


def sweep_stale_test_worktrees(repo, out):
    """Remove test worktrees an earlier, killed run of this script left registered in <repo> (they would show as stray
    worktrees in the repo gate). Only entries named testwt-* under this script's own --out folder whose run (pid in the
    name) is gone; never a prune, never another session's worktree."""
    listing = git(repo, "worktree", "list", "--porcelain").stdout
    for line in listing.splitlines():
        if not line.startswith("worktree "):
            continue
        path = Path(line[len("worktree "):])
        try:
            path.relative_to(out)
        except ValueError:
            continue
        m = re.match(r"testwt-.+-(\d+)-\d+$", path.name)
        if not m:
            continue
        pid = int(m[1])
        try:
            os.kill(pid, 0); alive = True
        except ProcessLookupError:
            alive = False
        except PermissionError:
            alive = True
        if not alive:
            git(repo, "worktree", "remove", "--force", str(path))


def run_test(repo, work, patch_text, cmd, limit):
    """--test: apply the patch in a throwaway worktree of <repo> at HEAD plus the working tree's own changes, run the
    session's command there, and return (passed, clipped output). The command is the caller's; the code it runs was
    written by a model, outside OpenCode's rules, so no provider key is in its environment."""
    sweep_stale_test_worktrees(repo, work.parent)
    n = len(list(work.glob("testwt-*")))
    # git registers a worktree by its basename: the run's slug (timestamped) and pid in it, so a stale entry left by a
    # killed earlier run can never collide with this one
    wt = work / f"testwt-{work.name.removesuffix('.src')}-{os.getpid()}-{n}"
    made = git(repo, "worktree", "add", "-q", "--detach", str(wt), "HEAD")
    if made.returncode != 0:
        raise Refused("--test needs a throwaway worktree of the repo at HEAD: " + made.stderr.strip()[:300])
    try:
        st = git(repo, "status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0")
        i = 0
        while i < len(st):
            e = st[i]; i += 1
            if len(e) < 4:
                continue
            code, rel = e[:2], e[3:]
            if code[0] in "RC" or code[1] in "RC":
                old = st[i] if i < len(st) else ""; i += 1   # the next field is the old path (either column)
                if "R" in code and old and ((wt / old).is_symlink() or (wt / old).is_file()):
                    (wt / old).unlink()                       # renamed: the old path is gone in the session's tree
            src, dst = repo / rel, wt / rel
            if any(q.is_symlink() for q in dst.parents if q != wt and wt in q.parents):
                continue   # below a link (made by an earlier entry): never follow it out of the test tree
            if dst.is_dir() and not dst.is_symlink():
                if src.is_dir() and not src.is_symlink():
                    continue
                shutil.rmtree(dst)                            # a directory at HEAD that the session replaced
            elif dst.is_symlink() or dst.exists():
                dst.unlink()                                  # never write through a link HEAD had at this path
            if src.is_symlink():
                dst.parent.mkdir(parents=True, exist_ok=True); os.symlink(os.readlink(src), dst)
            elif src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst, follow_symlinks=False)
        (work / "test.patch").write_bytes(patch_text.encode(errors="surrogateescape"))
        ap_ = git(wt, "apply", str(work / "test.patch"))
        if ap_.returncode != 0:
            return False, "the patch does not apply to the working tree: " + ap_.stderr.strip()[:500]
        env = {k: v for k, v in os.environ.items() if not SECRET_ENV.search(k)}
        import signal, tempfile
        with tempfile.TemporaryFile() as buf:   # output to a file, not memory; the tail is read back
            proc = subprocess.Popen(cmd, shell=True, cwd=wt, env=env, stdin=subprocess.DEVNULL, stdout=buf,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            try:
                rc = proc.wait(timeout=limit * 60)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)   # the shell and everything it started
                except ProcessLookupError:
                    pass
                proc.wait()
                return False, f"the test command ran over {limit:g} min (its process group was killed)"
            size = buf.seek(0, 2); buf.seek(max(0, size - 4000))
            out = buf.read().decode(errors="replace").strip()
        return rc == 0, out
    finally:
        # only this run's own worktree, never a prune, which would touch other sessions' entries
        git(repo, "worktree", "remove", "--force", str(wt))


def feedback_prompt(prompt, patch_text, output):
    return (prompt + "\n\nYOUR PREVIOUS CHANGE, as a diff against the files above:\n```diff\n" + patch_text[-30000:]
            + "```\n\nIT FAILED THE TEST. Test output (end):\n```\n" + output + "\n```\nMake the complete change again, "
            "fixed, against the files as listed above (not on top of the previous change).\n")


def _run():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--brief", required=True, help="file with the task description")
    ap.add_argument("--files", nargs="*", default=[], help="existing files the change may modify")
    ap.add_argument("--new", nargs="*", default=[], help="paths the change may create")
    ap.add_argument("--context", nargs="*", default=[], help="existing files shown read-only")
    ap.add_argument("--model", default=None, help="where the chain starts (default: the first step, %s); a model that is not a step of the chain "
                    "is tried alone, with no fallback" % DEFAULT_MODEL)
    ap.add_argument("--engine", choices=["auto", "opencode", "claude"], default="auto",
                    help="auto: the [[draft]] chain of model-chains.toml, moving on "
                         "after any failed step (only a key problem stops it); opencode / claude: the steps of that runner only. "
                         "The code goes to the provider that answers.")
    ap.add_argument("--limit", type=int, default=15, help="minutes before the run is killed (default 15)")
    ap.add_argument("--out", default=str(loopconfig.STATE / "drafts"))
    ap.add_argument("--test", default=None, metavar="CMD", help="shell command run in a throwaway worktree with the patch "
                    "applied; on failure the same step gets the output and tries again (at most --retries times)")
    ap.add_argument("--retries", type=int, default=2, help="test-failure retries per step (default 2)")
    ap.add_argument("--test-limit", type=float, default=10, help="minutes per test run (default 10)")
    ap.add_argument("--deadline", type=int, default=90, help="minutes for the whole chain; no new step or retry starts after it (default 90)")
    ap.add_argument("--allow-shrink", action="store_true", help="accept an edit that removes over 40%% of a file's lines")
    a = ap.parse_args()
    _DONE["out"] = Path(a.out).expanduser()
    try:
        (_DONE["out"] / "DONE").unlink(missing_ok=True)   # an older run's file must not be mistaken for this one's
    except OSError as e:   # --out is a file, read-only, or DONE is a folder: the old file would then look like this run's
        print(f"refused: cannot clear {_DONE['out'] / 'DONE'}: {e}", file=sys.stderr)
        _DONE.pop("out")   # nothing is written there: a DONE that cannot be cleared cannot be replaced either
        return 2
    import math
    if a.deadline < 1 or a.retries < 0 or not (math.isfinite(a.test_limit) and 0 < a.test_limit <= 24 * 60) or a.limit < 1:
        print("refused: --deadline and --limit must be at least 1, --test-limit over 0 and at most 1440, --retries at least 0", file=sys.stderr); return 2
    repo = loopconfig.repo_path(a.repo).resolve()
    try:
        if not (repo / ".git").exists():
            raise Refused(f"not a git repo: {repo}")
        brief = Path(a.brief).expanduser().read_text().strip()
        if not brief:
            raise Refused("the brief is empty")
        if not a.files and not a.new:
            raise Refused("give at least one --files or --new path")
        editable = [clean_rel(p) for p in a.files]
        new = [clean_rel(p) for p in a.new]
        context = [clean_rel(p) for p in a.context]
        for p in new:
            if (repo / p).exists():
                raise Refused(f"{p} exists; list it under --files")
            if SECRETISH.search(p) or Path(p).suffix.lower() in BINARY:
                raise Refused(f"{p}: the draft may not create a secret-looking or binary file")
        texts = {p: read_source(repo, p, True) for p in editable}
        texts.update({p: read_source(repo, p, False) for p in context if p not in texts})
        if sum(len(t) for t in texts.values()) > MAX_TOTAL:
            raise Refused(f"the named files add up to more than {MAX_TOTAL} bytes")
    except (Refused, OSError) as e:
        print(f"refused: {e}", file=sys.stderr); return 2

    out = Path(a.out).expanduser().resolve(); out.mkdir(parents=True, exist_ok=True)
    slug = f"{repo.name}-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"   # two drafts in one second must not share files
    patch, log, report = (out / f"{slug}.{ext}" for ext in ("patch", "log", "md"))
    work = out / f"{slug}.src"
    # The model runs in an EMPTY directory (nothing for it to read); the baseline repo for checking is a second one.
    run_dir, base = work / "run", work / "base"
    run_dir.mkdir(parents=True); base.mkdir()
    try:
        for p, t in texts.items():
            (base / p).parent.mkdir(parents=True, exist_ok=True); (base / p).write_bytes(t.encode())
        git(base, "init", "-q"); git(base, "config", "core.autocrlf", "false"); git(base, "config", "core.safecrlf", "false")
        git(base, "add", "-A", "-f"); git(base, "commit", "-qm", "base", "--allow-empty")   # empty when there are only new files
        listing = "".join(f"EDITABLE {p}\n" for p in editable) + "".join(f"NEW {p}\n" for p in new) + \
                  "".join(f"CONTEXT {p}\n" for p in context if p not in editable)
        quoted = "".join(f"\n===== {'EDITABLE' if p in editable else 'CONTEXT'}: {p} =====\n{t}\n===== end of {p} =====\n"
                         for p, t in texts.items())
        prompt = f"{PROTOCOL}\nTASK:\n{brief}\n\nFILES:\n{listing}{quoted}"
        edit_prompt = f"{EDIT_PROTOCOL}\nTASK:\n{brief}\n\nFILES:\n{listing}"
        try:
            steps = build_engines(a.model, a.engine)
        except mc.ConfigError as e:
            print(f"coder-chain: {e}", file=sys.stderr); return 2
        engines = [(e, m) for e, m, _ in steps]
        family = {(e, m): f for e, m, f in steps}
        if not engines:
            print(f"no step of the chain can run: stop and ask {loopconfig.OWNER}", file=sys.stderr); return 75
        t0 = time.time()
        logs, limited, failed, missing, timeouts, late = [], [], [], [], 0, 0
        _DONE["lists"] = (failed, limited, missing)   # the same lists: read when the run ends
        result = None   # (engine, model, patch, stat, notes, text, tokens, test note)
        last_untested = None
        # Every step's failure moves on to the next step; only a key problem is final. Each provider tried is named in the report.
        for engine, model in engines:
            edit = engine in EDIT_RUNNERS
            feedback, tries = None, 0
            if time.time() - t0 > a.deadline * 60:
                failed.append(f"{engine} {model}: not tried, the {a.deadline} min deadline had passed"); late += 1; continue
            while True:
                reset_base(base)
                if edit:
                    seed_run_dir(run_dir, texts)
                    r = RUNNERS[engine](feedback or edit_prompt, model, run_dir, a.limit, edit=True)
                else:
                    shutil.rmtree(run_dir, ignore_errors=True); run_dir.mkdir(parents=True)
                    r = RUNNERS[engine](feedback or prompt, model, run_dir, a.limit)
                logs.append(f"=== {engine} {model}{' (edit mode)' if edit else ''}{f' retry {tries}' if tries else ''}: "
                            f"{r['summary']}\n--- stdout\n{r['stdout']}\n--- stderr\n{r['stderr']}\n")
                kind = r["kind"]
                if kind == "refused":  # a key or key-safety problem: said as such, never as a usage limit
                    failed.append(f"{engine} {model}: {r['summary']}")
                    log.write_text("".join(logs)); print(f"{engine} {model}: {r['summary']}; log: {log}", file=sys.stderr); return 1
                if kind == "unusable":
                    failed.append(f"{engine} {model}: {r['summary']}")
                    print(f"{engine} {model}: {r['summary']}; trying the next step", file=sys.stderr); break
                if kind == "missing":
                    print(r["summary"], file=sys.stderr)
                    if len(engines) == 1:
                        missing.append(f"{engine} {model}")
                        log.write_text("".join(logs)); return 2
                    missing.append(f"{engine} {model}"); break
                if kind == "limit":
                    limited.append(f"{engine} {model}")
                    print(f"{engine} {model}: usage limit reached; trying the next engine", file=sys.stderr); break
                if kind == "timeout":
                    timeouts += 1; failed.append(f"{engine} {model}: time limit ({a.limit} min)")
                    print(f"{engine} {model}: time limit reached; trying the next step", file=sys.stderr); break
                if edit and kind != "ok":  # a failed edit-mode run: its partial edits are never used
                    failed.append(f"{engine} {model}: the run failed ({r['summary']})")
                    print(f"{engine} {model}: the run failed ({r['summary']}); trying the next step", file=sys.stderr); break
                text = r.get("text", "")
                try:
                    as_diff = not edit
                    if edit:
                        try:
                            got = edit_attempt(base, run_dir, texts, editable, new, context,
                                               r["env"].get("has_key") or (lambda data: False), a.allow_shrink)
                        except NoChange:
                            if not extract_diff(text):
                                raise
                            reset_base(base)   # the model answered with a diff instead of editing: take that
                            got = diff_attempt(base, work, text, editable, new); as_diff = True
                    else:
                        if not text:
                            denied = r["env"].get("denied_actions") or []
                            raise Fail("no answer" + (f"; refused {len(denied)} tool call(s)" if denied else ""))
                        got = diff_attempt(base, work, text, editable, new)
                except KeyLeak as e:
                    failed.append(f"{engine} {model}: the provider key appeared in a file the model wrote")
                    log.write_text("".join(logs))
                    print(f"{engine} {model}: THE PROVIDER KEY APPEARED IN A FILE THE MODEL WROTE ({e}): rotate it and "
                          f"tell {loopconfig.OWNER}; nothing was kept", file=sys.stderr); return 1
                except Fail as e:
                    failed.append(f"{engine} {model}: {e}")
                    print(f"{engine} {model}: {e}; trying the next step", file=sys.stderr); break
                final, stat, notes = got
                tok = ((r.get("env") or {}).get("usage") or {}).get("total_tokens", "?")
                if as_diff and edit:
                    notes = notes + ["The model answered with a diff instead of editing: diff mode, not edit mode."]
                if not a.test:
                    result = (engine, model, final, stat, notes, text, tok, ""); break
                try:
                    passed, output = run_test(repo, work, final, a.test, a.test_limit)
                except Refused as e:
                    failed.append(f"{engine} {model}: refused ({e})"); log.write_text("".join(logs)); print(f"refused: {e}", file=sys.stderr); return 2
                logs.append(f"--- test ({'passed' if passed else 'failed'})\n{output}\n")
                if passed:
                    result = (engine, model, final, stat, notes, text, tok, f"`{a.test}` passed"
                              + (f" after {tries} retr{'y' if tries == 1 else 'ies'}" if tries else "") + ".")
                    break
                last_untested = (engine, model, final, stat, notes, text, tok, f"`{a.test}` FAILED after {tries} "
                                 f"retr{'y' if tries == 1 else 'ies'}; output in the log.")
                if tries >= a.retries:
                    failed.append(f"{engine} {model}: the test failed after {tries} retries")
                    print(f"{engine} {model}: the test still fails; trying the next step", file=sys.stderr); break
                tries += 1
                feedback = feedback_prompt(edit_prompt if edit else prompt, final, output)
                if time.time() - t0 > a.deadline * 60:
                    failed.append(f"{engine} {model}: no retry, the {a.deadline} min deadline had passed"); break
            if result:
                break
        log.write_text("".join(logs))
        secs = int(time.time() - t0)
        tried = "; ".join(failed + [f"{x}: usage limit" for x in limited])
        if result is None and last_untested is None:
            if limited and not failed:
                gone = f"; NOT INSTALLED (fix the tool, not the quota): {', '.join(missing)}" if missing else ""
                print(f"USAGE LIMIT REACHED on every engine tried ({', '.join(limited)}){gone}. Stop and tell {loopconfig.OWNER}; log: {log}", file=sys.stderr)
                return 75
            if not failed:
                print(f"no engine could run ({', '.join(missing) or 'none'} not installed); log: {log}", file=sys.stderr); return 2
            print(f"no step produced a usable patch ({tried}); log: {log}", file=sys.stderr)
            return 3 if timeouts + late == len(failed) else 1
        code = 0 if result else 4
        engine, model, final, stat, notes, text, tok, test_note = result or last_untested
        used = (engine, model)
        patch.write_bytes(final.encode(errors="surrogateescape"))
        fam = family.get(used, "unknown")
        author_opt = f" --author {fam}" if fam in mc.FAMILIES else ""   # an unknown family has no reviewer to skip
        mode = ("edit mode (the model edited copies; the script built the patch)" if engine in EDIT_RUNNERS
                and not any("diff mode, not edit mode" in n for n in notes) else "diff mode, no tools")
        report.write_text(f"# Draft for {repo.name}\n\n_{engine} {model}, {mode}, {secs} s, "
                          f"{tok} tokens. Unreviewed: read the patch, apply it in your own worktree, test, review "
                          f"(`reviewer-chain.py{author_opt}`)._\n\n"
                          f"Patch: {patch}\n"
                          f"For the PR description: `Drafted-by: {step_name(engine, model)}`\n"
                          + "".join(n + "\n" for n in notes)
                          + (f"Test: {test_note}\n" if test_note else "")
                          + (f"Steps tried before: {tried}.\n" if tried else "")
                          + f"\n```\n{stat}\n```\n\nModel's words:\n\n{(text or '').split('```')[0].strip()[:1000]}\n")
        print(f"author family: {fam}; review the applied change with scripts/reviewer-chain.py <repo> <target>{author_opt}", file=sys.stderr)
        if code == 4:
            print(f"no step passed the test; the last patch is written anyway (it FAILS `{a.test}`): {report}", file=sys.stderr)
        print(patch)
        _DONE.update(patch=str(patch), answered_by=step_name(engine, model), family=fam)
        return code
    finally:
        shutil.rmtree(work, ignore_errors=True)


_DONE = {}


def main():
    """Run the chain, then write <out>/DONE whatever happened (see the module docstring). An exception counts as
    exit 1; argparse's own exit (a usage error) happens before there is an <out> to write to."""
    _DONE.clear()
    code = 1
    try:
        code = _run()
        return code
    finally:
        out = _DONE.get("out")
        if out is not None:
            try:
                out.mkdir(parents=True, exist_ok=True)
                failed, limited, missing = _DONE.get("lists", ([], [], []))
                steps = list(failed) + [f"{x}: usage limit" for x in limited] + [f"{x}: not installed" for x in missing]
                line = json.dumps({"exit": code, "patch": _DONE.get("patch"), "answered_by": _DONE.get("answered_by"),
                                   "family": _DONE.get("family"), "failed_steps": steps})
                tmp = out / f".DONE.{os.getpid()}.tmp"
                tmp.write_text(line + "\n", encoding="utf-8")
                os.replace(tmp, out / "DONE")   # all or nothing: a reader never sees half a line
            except OSError as e:
                print(f"coder-chain: could not write {out / 'DONE'}: {e}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
