#!/usr/bin/env python3
"""Run the read-only code review through the fallback chain and report which reviewer answered.

  reviewer-chain.py <repo> <target> [--out DIR] [--limit MIN] [--author FAMILY] [--context FILE ...] [--previous FILE ...]

<repo> is a path, or a bare name resolved under your workspace folder. <target> is a commit, a range (A..B) or
`staged`. The models, their providers and their order are DATA in scripts/model-chains.toml, not in this script; the
order is fixed there.

Independence (`--author`): a reviewer from the model family that wrote the code is skipped, so a model never reviews its
own work. Families are `FAMILIES` in model_chain.py. A session whose author family is unknown omits the option.

Context (`--context`): the text of the issue or approved plan the change belongs to. The reviewer reports where the
change departs from it, apart from its bug findings. The text goes to the same provider as the code, so no private data
goes in it.

A step that gives no report (usage limit, error, time limit, denied read, empty report) moves on to the next one. When
every step has failed the script exits 76 and the calling session asks the owner what to do; nothing else substitutes.

The first line on stdout is `reviewer: <name>`, then the report path the step printed. The code goes to the provider of
the step that runs (the provider the file names for it).
Exit: 0 a reviewer answered, 2 usage or nothing to review (first step only), 76 every reviewer failed.
"""
import argparse, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loopconfig
import review_common as RC
import model_chain as mc   # the chain is DATA in scripts/model-chains.toml; this script only runs it

SCRIPT = {"opencode": "opencode-review.py", "claude": "claude-review.py"}   # how a step's runner reviews
try:
    CHAIN = mc.load("review")
except mc.ConfigError as e:
    sys.exit(f"reviewer-chain: model chains file: {e}")
# Views of the chain the other scripts and tests read: STEPS = (name, script, extra args), FAMILY = step -> model family.
STEPS = tuple((st.name, SCRIPT[st.runner], ["--model", st.model, *st.flags]) for st in CHAIN.steps)
FAMILY = {st.name: st.family for st in CHAIN.steps}
FAMILIES = mc.FAMILIES


def run_step(script, extra, repo, target, out, limit):
    cmd = [sys.executable, str(HERE / script), repo, target, "--out", out, "--limit", str(limit)] + extra
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main(argv=None, runner=run_step):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("target")
    ap.add_argument("--out", default=str(loopconfig.REVIEWS))
    ap.add_argument("--limit", type=int, default=20, help="minutes per step (default 20)")
    ap.add_argument("--author", choices=FAMILIES, help="model family that wrote the code: its reviewers are skipped")
    ap.add_argument("--context", action="append", help="file with the issue or approved plan, passed to the reviewer; "
                    "repeat the option for several files; no private data")
    ap.add_argument("--previous", action="append", help="file with the findings of an earlier round of this target, "
                    "passed to the reviewer; repeat the option for several rounds; no private data")
    a = ap.parse_args(argv)
    context_args = []
    if a.context is not None:  # checked here so a wrong path stops the run before any step starts
        problem = RC.read_contexts(a.context)[1]
        if problem:
            print(problem, file=sys.stderr); return 2
        for c in a.context:
            context_args += ["--context", str(Path(c).expanduser().resolve())]
    if a.previous is not None:  # checked here too, so a wrong path stops the run before any step starts
        problem = RC.read_previous(a.previous)[1]
        if problem:
            print(problem, file=sys.stderr); return 2
        for c in a.previous:
            context_args += ["--previous", str(Path(c).expanduser().resolve())]
    steps = [st for st in STEPS if not a.author or FAMILY.get(st[0]) != a.author]
    for st in STEPS:
        if st not in steps:
            print(f"{st[0]}: skipped, same model family as the author ({a.author})", file=sys.stderr)
    first = steps[0][0] if steps else None
    for name, script, extra in steps:
        rc, out, err = runner(script, extra + context_args, a.repo, a.target, a.out, a.limit)
        if rc == 2 and name == first:   # usage error or nothing to review: the next reviewer would say the same
            print(err or out, file=sys.stderr); return 2
        if rc == 0 and out:
            print(f"reviewer: {name}")
            print(out.splitlines()[-1])
            return 0
        why = (err or out or "no output").splitlines()[-1][:160]
        print(f"{name}: no report (exit {rc}): {why}", file=sys.stderr)
    print(f"every reviewer failed: ask {loopconfig.OWNER} what to do", file=sys.stderr)
    return 76


if __name__ == "__main__":
    sys.exit(main())
