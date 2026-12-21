#!/usr/bin/env python3
"""red-check: prove that the tests a change adds or edits fail without the change (standard/test-standard.md).

    red-check.py --base <commit> [--head HEAD] [--python PY] [--pythonpath DIR ...]

The Test Standard says a test for new behaviour, and a regression test for a bug fix, is first seen failing on the code
without the change. This script checks it instead of taking the session's word.

How it works:
- It reads the Python test files (test_*.py, *_test.py) that differ between --base and --head, and picks the test
  functions (module level, or methods of a Test* class) that are new or whose source changed.
- When the range changes nothing but tests, it stops: a test added for behaviour that already exists passes on the
  base by design.
- Otherwise it makes a detached worktree of --head in a temporary folder, puts every changed non-test file back to its
  --base state (files the change added are removed), keeps the tests at --head, and runs only the picked tests there.
- Every picked test must fail or error there. A test that passes, or is skipped, fails the check.

Exemptions: a test whose source (its decorators included), or the line just above it, holds `# red-exempt: <reason>`
is not run. A commit in the range with a line `Red-check: skip <reason>` skips the whole check and says so.
JavaScript tests are not checked yet: the script names them and says so, without failing.

Exit: 0 pass or nothing to check, 1 a test did not fail on the base, 2 the check could not run (a broken run never
passes silently).
"""
import argparse
import ast
import io
import tokenize
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

PY_TEST = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$")
JS_TEST = re.compile(r"(^|/)[^/]*\.(test|spec)\.(m?js|cjs|ts|tsx)$")
EXEMPT = re.compile(r"#\s*red-exempt:\s*\S")
SKIP_TRAILER = re.compile(r"^Red-check:[ \t]*skip[ \t]+\S", re.M)
# prose beside a test is not a change to prove: a change of prose and tests only is "only tests changed"
PROSE = re.compile(r"\.(md|rst)$")  # .txt may be data another gate reads


class CannotRun(Exception):
    pass


def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", str(repo), "-c", "core.quotePath=false", *args],
                       capture_output=True, text=True, errors="replace")
    if check and r.returncode:
        raise CannotRun(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r


def changed_files(repo, base, head):
    """[(status, path)] between base and head, renames split into delete + add."""
    out = git(repo, "diff", "--name-status", "--no-renames", "-z", f"{base}...{head}").stdout
    parts = [p for p in out.split("\0") if p]
    if len(parts) % 2:
        raise CannotRun("git diff --name-status gave an odd number of fields")
    return [(parts[i], parts[i + 1]) for i in range(0, len(parts), 2)]


def show(repo, rev, path):
    r = git(repo, "show", f"{rev}:{path}", check=False)
    return r.stdout if r.returncode == 0 else None


def test_functions(src):
    """{node_id_suffix: (source, line_above)} for test functions in a module's source; {} when it does not parse."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {}
    lines = src.splitlines()

    def entry(node):
        first = min([d.lineno for d in node.decorator_list] + [node.lineno])
        seg = "\n".join(lines[first - 1:node.end_lineno])
        above = lines[first - 2] if first >= 2 else ""
        return seg, above

    found = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            found[node.name] = entry(node)
        elif isinstance(node, ast.ClassDef) and (node.name.startswith("Test") or any(
                (b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "")).endswith("TestCase")
                for b in node.bases)):  # pytest collects a unittest.TestCase subclass whatever its name
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith("test"):
                    found[f"{node.name}::{sub.name}"] = entry(sub)
    return found


def is_exempt(seg, above):
    """A `# red-exempt: <reason>` comment in the test or on the line above it; the text inside a string never counts."""
    if above.strip().startswith("#") and EXEMPT.search(above):
        return True
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(seg + "\n").readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return False
    return any(tok.type == tokenize.COMMENT and EXEMPT.search(tok.string) for tok in toks)


def pick_tests(repo, base, head, files):
    """(picked node ids, exempt node ids) for new or changed Python tests."""
    picked, exempt = [], []
    for status, path in files:
        if status == "D" or not PY_TEST.search(path):
            continue
        new_src = show(repo, head, path)
        if new_src is None:
            continue
        try:
            ast.parse(new_src)
        except SyntaxError as e:
            raise CannotRun(f"{path} does not parse at the head: {e}")
        old = test_functions(show(repo, base, path) or "")
        for name, (seg, above) in test_functions(new_src).items():
            if name in old and old[name][0] == seg:
                continue
            node = f"{path}::{name}"
            (exempt if is_exempt(seg, above) else picked).append(node)
    return picked, exempt


def results(junit, picked):
    """{node id: outcome} from a junit file; a node id missing from it gets the outcome of its file's collection."""
    outcome = {}
    file_error = set()
    root = ET.parse(junit).getroot()
    for case in root.iter("testcase"):
        cls, name = case.get("classname", ""), case.get("name", "")
        name = name.split("[", 1)[0]
        state = "passed"
        for tag, label in (("failure", "failed"), ("error", "error"), ("skipped", "skipped")):
            if case.find(tag) is not None:
                state = label
                break
        if case.get("line") is None and state == "error":
            # a collection error: no line, and classname + name spell the module (e.g. "scripts" + "test_x")
            file_error.add(".".join(p for p in (cls, name) if p))
            continue
        mod_parts = cls.split(".")
        for n in range(len(mod_parts), 0, -1):
            path = "/".join(mod_parts[:n]) + ".py"
            rest = mod_parts[n:]
            node = "::".join([path, *rest, name])
            if node in picked:
                prev = outcome.get(node)
                # parametrized: the change may add cases to a test whose old cases still pass, so one case that
                # fails or errors on the base is enough to call the test red
                red = [s for s in (prev, state) if s in ("failed", "error")]
                outcome[node] = red[0] if red else (prev or state)
                break
    for node in picked:
        if node not in outcome:
            mod = node.split("::", 1)[0][:-3].replace("/", ".")
            outcome[node] = "error" if mod in file_error else "missing"
    return outcome


def run(repo, base, head, python, pythonpath, pytest_args):
    repo = Path(git(repo, "rev-parse", "--show-toplevel").stdout.strip())
    base = git(repo, "rev-parse", "--verify", f"{base}^{{commit}}").stdout.strip()
    head = git(repo, "rev-parse", "--verify", f"{head}^{{commit}}").stdout.strip()
    msgs = git(repo, "log", "--format=%B", f"{base}..{head}").stdout
    if SKIP_TRAILER.search(msgs):
        line = SKIP_TRAILER.search(msgs).group(0)
        print(f"red-check: skipped by the commit line '{line.strip()}'")
        return 0
    files = changed_files(repo, base, head)
    js = [p for s, p in files if s != "D" and JS_TEST.search(p)]
    if js:
        print(f"red-check: JavaScript tests are not checked yet: {', '.join(js)}")
    code = [(s, p) for s, p in files if not (PY_TEST.search(p) or JS_TEST.search(p))]  # restored to the base
    picked, exempt = pick_tests(repo, base, head, files)
    for node in exempt:
        print(f"red-check: exempt (red-exempt comment): {node}")
    if not picked:
        print("red-check: no new or changed Python test to check")
        return 0
    if all(PROSE.search(p) for _s, p in code):
        print(f"red-check: only tests changed ({len(picked)} test(s)); tests for existing behaviour pass on the base, "
              "so there is nothing to prove")
        return 0

    tmp = Path(tempfile.mkdtemp(prefix="red-check-"))
    wt = tmp / "wt"
    try:
        git(repo, "worktree", "add", "--detach", "-q", str(wt), head)
        for status, path in code:
            target = wt / path
            if status == "A":
                if target.is_file() or target.is_symlink():
                    target.unlink()
            else:
                r = subprocess.run(["git", "-C", str(wt), "checkout", base, "--", path],
                                   capture_output=True, text=True)
                if r.returncode:
                    raise CannotRun(f"cannot put {path} back to the base: {r.stderr.strip()}")
        env = dict(os.environ)
        if pythonpath:
            env["PYTHONPATH"] = os.pathsep.join(str(wt / p) for p in pythonpath)
        # one pytest run per test file: a file that cannot be imported on the base stops a run that names node ids,
        # and would hide the other files' outcomes
        by_file = {}
        for node in picked:
            by_file.setdefault(node.split("::", 1)[0], []).append(node)
        outcome = {}
        for i, (path, nodes) in enumerate(sorted(by_file.items())):
            junit = tmp / f"junit-{i}.xml"
            cmd = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:randomly", f"--junitxml={junit}",
                   "-o", "junit_family=xunit1", *pytest_args, *nodes]
            r = subprocess.run(cmd, cwd=wt, env=env, capture_output=True, text=True)
            if not junit.is_file():
                raise CannotRun(f"pytest wrote no result for {path} (exit {r.returncode}): "
                                f"{(r.stdout + r.stderr).strip()[-800:]}")
            outcome.update(results(junit, set(nodes)))
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)

    green = [n for n in picked if outcome[n] in ("passed", "skipped", "missing")]
    for n in picked:
        print(f"red-check: {outcome[n]:8} on the base  {n}")
    if green:
        print(f"red-check: FAIL: {len(green)} of {len(picked)} new or changed test(s) did not fail without the change. "
              "A test that passes either way proves nothing: fix it, or mark it `# red-exempt: <reason>` when it "
              "cannot fail on the base (a refactor guard).")
        return 1
    print(f"red-check: pass: all {len(picked)} new or changed test(s) fail without the change")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pythonpath", action="append", default=[], help="folder, relative to the repo, for PYTHONPATH")
    ap.add_argument("pytest_args", nargs="*", help="extra pytest arguments, after --")
    a = ap.parse_args(argv)
    try:
        python = os.path.abspath(a.python) if os.sep in a.python else (shutil.which(a.python) or a.python)
        return run(a.repo, a.base, a.head, python, a.pythonpath, a.pytest_args)
    except Exception as e:  # any failure to run is exit 2, never a verdict
        print(f"red-check: cannot run: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
