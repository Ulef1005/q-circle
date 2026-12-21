"""Frame check: the committed frames and site pages are exactly what design/sources makes.

python3 design/sources/frames_check.py [repo-root]
Copies design/ and site/ to a temporary folder, runs every generator there in its committed layout, and compares each
generated text file (html, css, svg, md, json) byte for byte with the committed one. Exit 1 on any difference or on a
file one side has and the other lacks. PNGs are not compared here: they are shot by Playwright (shoot.py) and checked
against the review round when a round is committed. Needs only the Python standard library, so it runs in CI.
"""
import filecmp, pathlib, shutil, subprocess, sys, tempfile

GENERATORS = [  # (script, out relative to design/)
    ("screens.py", "screens"), ("home.py", "screens"), ("walk.py", "screens"), ("basics.py", "screens"),
    ("start.py", "screens"), ("story.py", "screens"), ("compare.py", "screens"), ("ships.py", "screens"), ("labels.py", "screens"), ("research.py", "screens"), ("design.py", "screens"), ("testing.py", "screens"), ("run.py", "screens"), ("standard.py", "screens"), ("session.py", "screens"), ("rolespage.py", "screens"), ("landing.py", "screens"), ("notfound.py", "screens"), ("iconset.py", "icons"), ("components.py", "components"),
]
CHECKED = ("screens", "icons", "components")
TEXT = {".html", ".css", ".svg", ".md", ".json"}
GENERATED = {".html", ".css", ".svg"}   # in design/screens, icons, components; READMEs and manifest.json are hand-written


def text_files(root):
    return {p.relative_to(root) for p in root.rglob("*") if p.is_file() and p.suffix in TEXT}


def main(repo):
    repo = pathlib.Path(repo).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        shutil.copytree(repo / "design", tmp / "design")
        shutil.copytree(repo / "site", tmp / "site")
        # clear what the generators make, so a stray committed file shows up as "not generated"
        for d in CHECKED:
            for f in (tmp / "design" / d).rglob("*"):
                if f.is_file() and f.suffix in GENERATED:
                    f.unlink()
        for f in (tmp / "site").iterdir():
            if f.suffix == ".html" or f.name == "agent-guide.md":
                f.unlink()
        for script, out in GENERATORS:
            r = subprocess.run([sys.executable, str(tmp / "design" / "sources" / script), str(tmp / "design" / out), str(tmp / "design")],
                               capture_output=True, text=True)
            if r.returncode:
                print(f"{script} failed:\n{r.stdout}{r.stderr}")
                return 1
        bad = []
        pairs = [(repo / "design" / d, tmp / "design" / d) for d in CHECKED] + [(repo / "site", tmp / "site")]
        for committed, made in pairs:
            a, b = text_files(committed), text_files(made)
            bad += [f"not generated: {committed.name}/{p}" for p in sorted(a - b)]
            bad += [f"generated, not committed: {committed.name}/{p}" for p in sorted(b - a)]
            bad += [f"differs: {committed.name}/{p}" for p in sorted(a & b)
                    if not filecmp.cmp(committed / p, made / p, shallow=False)]
        n = sum(len(text_files(c)) for c, _ in pairs)
        if bad:
            print("\n".join(bad))
            print(f"frame check: {len(bad)} of {n} files out of step with design/sources. Rebuild, or take the change to a review round.")
            return 1
        print(f"frame check OK ({n} files match design/sources)")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2]))
