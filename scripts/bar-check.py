#!/usr/bin/env python3
"""bar-check: a change that lowers the test bar says so (standard/test-standard.md).

    bar-check.py --base <commit> [--head HEAD] [--repo .]

Fails when the range from --base to --head does any of these without a commit line `Bar-lowered: <what>: <why>`:
- deletes a test file, or leaves fewer test functions in the changed test files than the base had;
- leaves fewer assertions in the changed test files than the base had;
- adds a suppression or skip in code: noqa, type: ignore, pragma: no cover, eslint-disable, ts-ignore, ts-expect-error,
  shellcheck disable, pytest skip or xfail, unittest skip, it.skip / test.skip / describe.skip, xit;
- changes a number on a line that names a threshold (min, max, limit, threshold, budget, fail_under, tolerance,
  ceiling, timeout) in a test file or a gate file.

Test and assertion counts are totals over the changed files, so moving a test from one file to another is not a
finding; a deleted test file is reported when the totals drop. Suppressions are counted per file, with renames
followed. Markdown and other prose are not scanned (the Test Standard itself names the patterns). Only
scripts/bar-check.py is skipped (it quotes the patterns); a change to it needs a Gate-Approved line (repo-status).

Exit: 0 pass or declared, 1 an undeclared lowered bar, 2 the check could not run.
"""
import argparse
import re
import subprocess
import sys

TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py|conftest\.py|[^/]*\.(test|spec)\.(m?js|cjs|ts|tsx))$")
CODE_FILE = re.compile(r"\.(py|m?js|cjs|ts|tsx|sh|bash|toml|cfg|ini|ya?ml)$")
GATE_FILE = re.compile(r"(^|/)(check\.sh|pre-commit(\.sh)?|pre-push|check\.ya?ml|conftest\.py|pytest\.ini|setup\.cfg|"
                       r"pyproject\.toml|tox\.ini|lint\.py|\.coveragerc)$")
SELF = re.compile(r"(^|/)scripts/bar-check\.py$")  # the checker quotes every pattern; its tests are counted
DECLARED = re.compile(r"^Bar-lowered:[ \t]*(?![<\[]|TBD\b|\.\.\.|\?|n/?a\b)\S.{3,}", re.M | re.I)

SUPPRESSIONS = {
    "noqa": re.compile(r"#\s*noqa\b"),
    "type: ignore": re.compile(r"#\s*type:\s*ignore"),
    "pragma: no cover": re.compile(r"pragma:\s*no\s*cover"),
    "eslint-disable": re.compile(r"eslint-disable"),
    "ts-ignore": re.compile(r"@ts-(ignore|expect-error|nocheck)"),
    "shellcheck disable": re.compile(r"#\s*shellcheck\s+disable"),
    "pytest skip/xfail": re.compile(r"pytest\.(mark\.)?(skip|skipif|xfail)\b|pytest\.importorskip"),
    "unittest skip": re.compile(r"unittest\.skip|@skip(If|Unless)?\b|self\.skipTest\("),
    "js skip": re.compile(r"\b(it|test|describe)\.(skip|todo)\(|\bx(it|describe|test)\(|\{\s*skip:\s*true"),
}
PY_TEST_DEF = re.compile(r"^\s*(async\s+)?def\s+test\w*\s*\(", re.M)
JS_TEST_DEF = re.compile(r"\b(it|test)\s*\(\s*['\"`]", re.M)
ASSERT = re.compile(r"^\s*assert\b|\bself\.assert\w+\(|\bpytest\.raises\(|\bexpect\(|\bassert\.\w+\(|\bassert\(", re.M)
# a threshold word at the start of a name (timeout=, MAX_RETRIES) or a camelCase part (setTimeout, retryMax);
# never inside a lowercase word (admin, terminal)
THRESHOLD = re.compile(r"(?<![A-Za-z])(?i:min|max|limit|threshold|budget|fail[_-]?under|tolerance|ceiling|timeout)"
                       r"|(?<=[a-z0-9])(Min|Max|Limit|Threshold|Budget|FailUnder|Tolerance|Ceiling|Timeout)")
NUMBER = re.compile(r"\d+(\.\d+)?")


def same_threshold(old, new):
    """Each threshold word of the old line is in the new line with the same number after it."""
    def pairs(line):
        return sorted((m.group(0).lower(), (NUMBER.search(line, m.end()) or re.match("", "")).group(0))
                      for m in THRESHOLD.finditer(line))
    old_pairs = pairs(old)
    return bool(old_pairs) and all(p in pairs(new) for p in old_pairs)
COMMENT = re.compile(r"\s+#.*$")


class CannotRun(Exception):
    pass


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, "-c", "core.quotePath=false", *args], capture_output=True, text=True,
                       errors="replace")
    if r.returncode:
        raise CannotRun(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def show(repo, rev, path):
    """A file's text at a commit; "" when the path does not exist there, CannotRun on any other git failure."""
    r = subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{rev}:{path}"], capture_output=True)
    if r.returncode:
        return ""
    r = subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise CannotRun(f"git show {rev}:{path} failed: {r.stderr.strip()}")
    return r.stdout


def count_tests(path, src):
    return len((PY_TEST_DEF if path.endswith(".py") else JS_TEST_DEF).findall(src))


def findings(repo, base, head):
    out = git(repo, "diff", "--name-status", "--no-renames", "-z", f"{base}...{head}")
    parts = [p for p in out.split("\0") if p]
    files = [(parts[i], parts[i + 1]) for i in range(0, len(parts) - 1, 2)]
    found = []
    tests_before = tests_after = asserts_before = asserts_after = 0
    deleted = []
    for status, path in files:
        if SELF.search(path):
            continue
        if TEST_FILE.search(path):
            old, new = show(repo, base, path), show(repo, head, path)
            if status == "D" and count_tests(path, old):
                deleted.append(path)  # a finding only when the totals drop: a rename or a move keeps them
            tests_before += count_tests(path, old)
            tests_after += count_tests(path, new)
            asserts_before += len(ASSERT.findall(old))
            asserts_after += len(ASSERT.findall(new))
    if tests_after < tests_before:
        found.extend(f"test file deleted: {p}" for p in deleted)
        found.append(f"fewer tests in the changed test files: {tests_before} -> {tests_after}")
    if asserts_after < asserts_before:
        found.append(f"fewer assertions in the changed test files: {asserts_before} -> {asserts_after}")

    code = [p for s, p in files if (CODE_FILE.search(p) or GATE_FILE.search(p)) and not SELF.search(p)]
    if code:
        diff = git(repo, "diff", "-U0", "-M", f"{base}...{head}", "--", *code)  # a rename carries no lines
        per_file = {}          # path -> {suppression name: net added}
        hunks = []             # (path, removed threshold lines, added threshold lines)
        current, rem, add = None, [], []

        def close_hunk():
            if current and (rem or add):
                hunks.append((current, rem, add))

        for line in diff.split("\n"):  # git ends lines with \n only; splitlines() would also cut at form feeds
            if line.startswith("diff --git "):
                close_hunk()
                current, rem, add = line.split(" b/", 1)[-1], [], []
                continue
            if line.startswith(("--- ", "+++ ")):
                continue
            if line.startswith("@@"):
                close_hunk()
                rem, add = [], []
                continue
            if not line or line[0] not in "+-" or current is None:
                continue
            text, sign = line[1:], (1 if line[0] == "+" else -1)
            counts = per_file.setdefault(current, {})
            for name, rx in SUPPRESSIONS.items():
                n = len(rx.findall(text))
                if n:
                    counts[name] = counts.get(name, 0) + sign * n
            if (TEST_FILE.search(current) or GATE_FILE.search(current)) and THRESHOLD.search(text) \
                    and NUMBER.search(text):
                stripped = COMMENT.sub("", text).strip()
                if sign > 0 and stripped.startswith(("#", "//", ";")):
                    continue  # a commented-out threshold is a removed one
                (add if sign > 0 else rem).append(stripped)
        close_hunk()
        for path, removed_t, added_t in hunks:
            for old in removed_t:
                if old in added_t:
                    continue  # moved or re-indented, same value
                shape = NUMBER.sub("#", old)
                new_line = next((x for x in added_t if NUMBER.sub("#", x) == shape), None)
                if new_line is None and any(same_threshold(old, x) for x in added_t):
                    continue  # reflowed or a new argument: the same threshold words with the same values
                if new_line is not None:
                    found.append(f"threshold changed in {path}: '{old}' -> '{new_line}'")
                else:
                    found.append(f"threshold removed in {path}: '{old}'")
        for path in sorted(per_file):
            for name, net in sorted(per_file[path].items()):
                if net > 0:
                    found.append(f"{net} new '{name}' in {path}")
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    try:
        base = git(a.repo, "rev-parse", "--verify", f"{a.base}^{{commit}}").strip()
        head = git(a.repo, "rev-parse", "--verify", f"{a.head}^{{commit}}").strip()
        found = findings(a.repo, base, head)
        msgs = git(a.repo, "log", "--format=%B", f"{base}..{head}")
    except Exception as e:  # any failure to run is exit 2, never a verdict
        print(f"bar-check: cannot run: {e}", file=sys.stderr)
        return 2
    if not found:
        print("bar-check: pass: no lowered bar")
        return 0
    for f in found:
        print(f"bar-check: {f}")
    m = DECLARED.search(msgs)
    if m:
        print(f"bar-check: pass: declared by '{m.group(0).strip()}'")
        return 0
    print("bar-check: FAIL: the change lowers the test bar without saying why. Fix it, or add a commit line "
          "'Bar-lowered: <what>: <why>' (standard/test-standard.md).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
