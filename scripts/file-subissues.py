#!/usr/bin/env python3
"""File one sub-issue per slice of a slicing comment (issue-slicer skill, Step 5.3).

For each --parent N=FILE the file holds the slicing comment text of issue N (the
`## Slicing` comment as posted): the slices sit between "**Slices:**" and
"**Agent-buildable:**", each as "1. **Title.** ...". Every slice becomes an issue
"#N slice K: Title" in the given milestone with the given label, linked as a
sub-issue of N, and --blocks adds the blocked-by links between slices.

    scripts/file-subissues.py --repo your-name/reading-list --milestone "2: Import" \\
        --parent 11=n11.md --parent 12=n12.md \\
        --blocks 11.2:11.1 --blocks 12.1:11.1 --dry-run

`--blocks A:B` means slice A is blocked by slice B, both written as <parent>.<slice>.
Writes go through gh-bot.py (the app's bot, never your own login); reads (issue ids)
use plain `gh`. Without --dry-run the issues are
created. <out> (default subnums.json) holds {"<parent>.<slice>": issue number} and is
written after every issue, so a run that stops half-way leaves the numbers it created:
run the same command again (same --out, one per repo and set of parents) and it files only
the missing slices and links. Not covered: two runs at once, or a run killed in the moment between GitHub creating an
issue and its number being saved: that issue is not linked yet, so search the repo's issues for its title "#N slice K:"
and add its number to <out> before running again.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BOT = str(Path(__file__).resolve().parent / "gh-bot.py")


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"ERROR {' '.join(cmd[:6])} ...\n{p.stderr[-400:]}")
    return p.stdout.strip()


def bot(repo, *args):
    return run(["python3", BOT, "--repo", repo, "--", *args])


def linked_ids(repo, path):
    """Ids of the issues already listed at repos/<repo>/issues/... `path`: a second run links only what is missing."""
    return set(map(int, run(["gh", "api", "--paginate", f"repos/{repo}/{path}", "--jq", ".[].id"]).split()))


def link(repo, path, field, iid):
    if iid not in linked_ids(repo, path):
        bot(repo, "api", "-X", "POST", f"repos/{repo}/{path}", "-F", f"{field}={iid}")


def gh_id(repo, number):
    return json.loads(run(["gh", "api", f"repos/{repo}/issues/{number}"]))["id"]


def parse_slices(text, parent):
    if "**Slices:**" not in text:
        sys.exit(f"#{parent}: no '**Slices:**' in the slicing file")
    block = text.split("**Slices:**")[1].split("**Agent-buildable:**")[0].strip()
    items = re.split(r"\n(?=\d+\. \*\*)", block)
    slices = []
    for it in items:
        m = re.match(r"(\d+)\. \*\*(.*?)\*\*", it)
        if not m:
            sys.exit(f"#{parent}: cannot read a slice title in: {it[:60]!r}")
        slices.append((int(m.group(1)), m.group(2).rstrip("."), it[m.end(1) + 2:].strip()))
    return slices


def save(out, nums):
    tmp = out.with_name(out.name + ".tmp")   # a run killed while writing must not leave half a file
    tmp.write_text(json.dumps(nums, indent=1))
    tmp.replace(out)


def file_issue(a, p, k, title, body):
    text = (f"Slice {k} of #{p}; the parent holds the target state, the decisions and the acceptance. "
            f"{a.note}\n\n{body}\n")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "body.md"
        f.write_text(text)
        url = bot(a.repo, "issue", "create", "-t", f"#{p} slice {k}: {title}", "-F", str(f),
                  "-m", a.milestone, "-l", a.label)
    return int(url.rsplit("/", 1)[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="owner/repo")
    ap.add_argument("--milestone", required=True)
    ap.add_argument("--label", default="sliced")
    ap.add_argument("--parent", action="append", required=True, metavar="N=FILE")
    ap.add_argument("--blocks", action="append", default=[], metavar="A:B", help="slice A is blocked by slice B (<parent>.<slice>)")
    ap.add_argument("--note", default="Slicing accepted by product; built only on the maintainer's start.",
                    help="second sentence of each sub-issue's first line")
    ap.add_argument("--out", default="subnums.json")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    plan = []
    for spec in a.parent:
        n, _, f = spec.partition("=")
        if not n.isdigit() or not f:
            sys.exit(f"--parent needs N=FILE, got {spec!r}")
        for k, title, body in parse_slices(Path(f).read_text(), n):
            plan.append((int(n), k, title, body))
    keys = {f"{p}.{k}" for p, k, _, _ in plan}
    pairs = []
    for b in a.blocks:
        x, _, y = b.partition(":")
        if x not in keys or y not in keys:
            sys.exit(f"--blocks {b!r}: both sides must be <parent>.<slice> of a slice in this run")
        pairs.append((x, y))

    out = Path(a.out)
    nums = json.loads(out.read_text()) if out.exists() else {}   # an earlier run that stopped half-way
    if not isinstance(nums, dict):   # checked before any write: a bad file would file issues it cannot record
        sys.exit(f"{out} is not a {{slice: issue number}} file")

    if a.dry_run:
        for p, k, title, _ in plan:
            if f"{p}.{k}" in nums:
                print(f"filed already: #{p} slice {k} is #{nums[f'{p}.{k}']}")
                continue
            print(f"would file: #{p} slice {k}: {title}  -> sub-issue of #{p}")
        for x, y in pairs:
            print(f"would link: {x} blocked by {y}")
        return

    ids = {}
    for p, k, title, body in plan:
        key = f"{p}.{k}"
        if key not in nums:
            nums[key] = file_issue(a, p, k, title, body)
            save(out, nums)   # now, not at the end: the issue exists
        ids[key] = gh_id(a.repo, nums[key])
        link(a.repo, f"issues/{p}/sub_issues", "sub_issue_id", ids[key])
        print(f"#{p} slice {k} -> #{nums[key]}", flush=True)
    for x, y in pairs:
        link(a.repo, f"issues/{nums[x]}/dependencies/blocked_by", "issue_id", ids[y])
        print(f"#{nums[x]} blocked by #{nums[y]}", flush=True)
    print(f"done, numbers in {out}")


if __name__ == "__main__":
    main()
