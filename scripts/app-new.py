#!/usr/bin/env python3
"""Render an app template's committed files."""
import argparse
import keyword
import datetime
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile


class Fail(Exception):
    pass


PLACEHOLDER = re.compile(r"__[A-Z][A-Z_]*__")


def git(repo, *args):
    # Do not inherit the caller's task object store or index for another repo.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    p = subprocess.run(["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                        "-C", str(repo), *args], capture_output=True, env=env)
    if p.returncode:
        raise Fail("git: " + " ".join(p.stderr.decode(errors="replace").splitlines()))
    return p.stdout


def tree(repo, ref):
    sha = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    files = []
    for entry in git(repo, "ls-tree", "-r", "-z", sha).split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise Fail(f"unsupported template entry: {os.fsdecode(name)} ({mode})")
        decoded = os.fsdecode(name)
        files.append((decoded, git(repo, "cat-file", "blob", oid),
                      0o755 if mode == "100755" else 0o644))
    return sha, files


def replacements(a):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,29}", a.slug):
        raise Fail("slug must start with a letter and contain 2–30 lowercase letters, digits or hyphens")
    if keyword.iskeyword(a.slug):
        raise Fail(f"slug {a.slug} is a word of the Python language, and the app's package could not be imported")
    if a.slug.replace("-", "_") in sys.stdlib_module_names:
        raise Fail(f"slug {a.slug} is the name of a Python module, and the app's package would hide it")
    # the title also lands in HTML, in a JavaScript template string and in quoted YAML
    if not a.title.strip() or not a.title.isprintable() or any(c in a.title for c in '"\\`<>') or "${" in a.title or "*/" in a.title:
        raise Fail('title must not be empty and must contain no line break, tab, double quote, backslash, backtick, < or >, no ${ and no */')
    if not all(1024 <= p <= 65535 for p in (a.port, a.test_port)):
        raise Fail("ports must be integers from 1024 to 65535")
    if a.port == a.test_port:
        raise Fail("port and test-port must differ")
    values = {"__APP_SLUG__": a.slug, "__APP_PKG__": a.slug.replace("-", "_"),
              "__APP_TITLE__": a.title, "__APP_PORT__": str(a.port),
              "__APP_TEST_PORT__": str(a.test_port),
              "__APP_YEAR__": str(datetime.date.today().year)}  # LICENSE copyright year
    return values


def substitute(text, values):
    # One pass prevents free-text replacement values from becoming template input.
    tokens = sorted(values, key=len, reverse=True)
    return re.sub("|".join(map(re.escape, tokens)), lambda m: values[m[0]], text)


def as_text(data):
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def render_file(name, data, mode, values):
    name = substitute(name, values)
    path = PurePosixPath(name)
    if path.is_absolute() or any(p in (".", "..") for p in path.parts):
        raise Fail(f"unsafe rendered path: {name}")
    content = as_text(data)
    return name, data if content is None else substitute(content, values).encode(), mode


def leftovers(files):
    findings = []
    def unknown(text):
        return [m[0] for m in PLACEHOLDER.finditer(text)]
    for name, data, _ in files:
        if unknown(name):
            findings.append(f"{name}:0: leftover placeholder in path")
        content = as_text(data)
        if content is not None:
            for line, text in enumerate(content.splitlines(), 1):
                tokens = unknown(text)
                if tokens:
                    findings.append(f"{name}:{line}: leftover placeholder {', '.join(tokens)}")
    return findings


def check_paths(root, files):
    names = [name for name, _, _ in files]
    if len(names) != len(set(names)):
        raise Fail("rendered paths collide")
    for name in names:
        target = root / name
        if target.exists() or target.is_symlink():
            raise Fail(f"target already exists: {target}")
        for parent in target.parents:
            if parent == root.parent:
                break
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise Fail(f"target parent is not a directory or is a symlink: {parent}")
        if any(str(p) in names for p in PurePosixPath(name).parents):
            raise Fail(f"rendered paths collide: {name}")


def write_files(root, files, dry_run):
    """Write into a folder beside `root` and rename it at the end: a run that was stopped leaves no half-made app."""
    if not dry_run:
        root.parent.mkdir(parents=True, exist_ok=True)
        part = Path(tempfile.mkdtemp(prefix=f".{root.name}-", dir=root.parent))
        try:
            for name, data, mode in files:
                target = part / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as f:
                    f.write(data)
                target.chmod(mode)
            part.chmod(0o755)
            part.rename(root)
        except BaseException:
            shutil.rmtree(part, ignore_errors=True)
            raise
    for name, _, _ in files:
        print(f"{'would write' if dry_run else 'wrote'} {root / name}")


def cmd_render(a):
    values = replacements(a)
    dest = Path(a.dest).expanduser()
    if dest.exists() or dest.is_symlink():
        raise Fail(f"destination already exists: {dest}")
    repo = Path(a.template).expanduser()
    sha, source = tree(repo, a.ref)
    taken = {PurePosixPath(n).parts[0] for n, _, _ in source if "/" in n}
    for n, d, _ in source:   # a package the app installs must not be hidden either
        if PurePosixPath(n).match("requirements*.txt"):
            taken |= {x.lower().replace("-", "_") for x in re.findall(r"^([A-Za-z0-9_.-]+)==", d.decode(errors="replace"), re.M)}
    taken |= {x.split("_")[0] for x in taken if "_" in x and not x.startswith("_")}   # opentelemetry-api is imported as opentelemetry
    if {a.slug, values["__APP_PKG__"]} & taken:
        raise Fail(f"slug {a.slug} is the name of a folder or a package of the template; take another one")
    files = [render_file(n, d, m, values) for n, d, m in source]
    files.append(("TEMPLATE", f"template {repo.resolve().name}\ncommit {sha}\n".encode(), 0o644))
    check_paths(dest, files)
    write_files(dest, files, a.dry_run)
    findings = leftovers(files)
    for finding in findings:
        print(finding, file=sys.stderr)
    return 1 if findings else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("render")
    s.set_defaults(fn=cmd_render)
    s.add_argument("--template", required=True)
    s.add_argument("--ref", default="main")
    s.add_argument("--dest", required=True)
    s.add_argument("--slug", required=True)
    s.add_argument("--title", required=True)
    s.add_argument("--port", required=True, type=int)
    s.add_argument("--test-port", required=True, type=int)
    s.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (Fail, OSError) as e:
        print("app-new: " + " ".join(str(e).splitlines()), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
