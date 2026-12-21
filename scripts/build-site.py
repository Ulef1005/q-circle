#!/usr/bin/env python3
"""Build the published website from site/ and design/, as plain files for GitHub Pages or any other web host.

python3 scripts/build-site.py <out> [--base /q-circle/] [--repo https://github.com/Ulef1005/q-circle]

The pages in site/ open straight from a clone, so they point at ../design/ and at files of the repo. This copies them into
<out>, brings along only the design files they use, and turns links to repo files into links to GitHub.
--base is the path the site is served under; only 404.html needs it, because a host shows that page at any address.
<out> must be new or empty.
"""
import argparse
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "https://github.com/Ulef1005/q-circle"
ATTR = re.compile(r'\b(href|src)="\.\./([^"#]*)(#[^"]*)?"')
CSS_URL = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""")


def convert(text, root, repo, used):
    """Point one page's ../ links at the copied design files or at GitHub; collect the design files in `used`."""
    def one(m):
        attr, path, anchor = m.group(1), m.group(2), m.group(3) or ""
        target = root / path
        if not target.exists():
            raise SystemExit(f"build-site: a page points at ../{path}, which is not in the repo")
        if path.startswith("design/") and target.is_file():
            used.add(path)
            return f'{attr}="{path}{anchor}"'
        return f'{attr}="{repo}/{"tree" if target.is_dir() else "blob"}/main/{path.rstrip("/")}{anchor}"'
    return ATTR.sub(one, text)


def with_css_files(used, root):
    """The files plus everything their stylesheets load, such as fonts."""
    todo, done = list(used), set()
    while todo:
        path = todo.pop()
        if path in done:
            continue
        done.add(path)
        if path.endswith(".css"):
            css = re.sub(r"/\*.*?\*/", "", (root / path).read_text(encoding="utf-8"), flags=re.S)
            for ref in CSS_URL.findall(css):
                if re.match(r"(data|https?):|#", ref):
                    continue
                target = ((root / path).parent / re.split(r"[?#]", ref)[0]).resolve()
                if not target.is_file() or root.resolve() not in target.parents:
                    raise SystemExit(f"build-site: {path} loads {ref}, which is not in the repo")
                todo.append(target.relative_to(root.resolve()).as_posix())
    return done


def build(out, base="/q-circle/", repo=REPO, root=ROOT):
    out = pathlib.Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"build-site: {out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    used = set()
    for page in sorted((root / "site").iterdir()):
        if page.suffix == ".html":
            text = convert(page.read_text(encoding="utf-8"), root, repo, used)
            if page.name == "404.html":
                text = text.replace("<head>", f'<head><base href="{base}">', 1)
            (out / page.name).write_text(text, encoding="utf-8")
        elif page.name != "README.md":
            shutil.copy(page, out / page.name)
    for path in sorted(with_css_files(used, root)):
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(root / path, out / path)
    (out / ".nojekyll").write_text("")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("out")
    p.add_argument("--base", default="/q-circle/", help="path the site is served under; / on its own domain")
    p.add_argument("--repo", default=REPO, help="public address of the repo")
    a = p.parse_args(argv)
    if not (a.base.startswith("/") and a.base.endswith("/")):
        p.error("--base starts and ends with /")
    out = build(a.out, a.base, a.repo.rstrip("/"))
    print(f"{out}: {sum(f.is_file() for f in out.rglob('*'))} files")


if __name__ == "__main__":
    sys.exit(main())
