"""The website: every link inside the repo leads to a file and a section that exist, and no page names a script the repo lacks."""
import html
import pathlib
import re
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGES = sorted(SITE.glob("*.html"))
TRACKED = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
NAMES = {pathlib.Path(f).name.removesuffix(".example") for f in TRACKED}
NOT_OURS = {"install.sh", "f.toml"}  # Claude Code's installer; the loop variable in "cp scripts/$f.toml.example scripts/$f.toml"


def ids(page):
    return set(re.findall(r'\bid="([^"]+)"', page.read_text()))


def is_tracked(path):
    rel = path.resolve().relative_to(ROOT).as_posix()
    return any(f == rel or f.startswith(rel + "/") for f in TRACKED)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.stem)
def test_every_link_leads_somewhere(page):
    dead = []
    for link in {html.unescape(h) for h in re.findall(r'<a\b[^>]*\bhref="([^"]*)"', page.read_text())}:
        if re.match(r"(https?|mailto):", link):
            continue
        name, _, anchor = link.partition("#")
        target = page.parent / name if name else page
        if link in ("", "#") or not is_tracked(target) or (anchor and target.suffix == ".html" and anchor not in ids(target)):
            dead.append(link)
    assert not dead


@pytest.mark.parametrize("page", [*PAGES, SITE / "agent-guide.md"], ids=lambda p: p.name)
def test_every_script_it_names_is_in_the_repo(page):
    text = re.sub(r"https?://[^\s\"<]+", "", html.unescape(re.sub(r"<(script|style)\b.*?</\1>", "", page.read_text(), flags=re.S)))
    named = set(re.findall(r"[a-z][a-z_-]*\.(?:py|sh|toml)\b", text))
    assert named - NAMES - NOT_OURS == set()


def test_what_ships_links_to_the_files():
    links = re.findall(r'<dt[^>]*><a class="qc-link" href="\.\./([^"]+)"', (SITE / "ships.html").read_text())
    roles = {f for f in TRACKED if re.fullmatch(r"roles/[a-z-]+\.md", f)}
    skills = {f for f in TRACKED if re.fullmatch(r"\.claude/skills/[a-z-]+/SKILL\.md", f)} - {".claude/skills/q-circle-design/SKILL.md"}
    assert (roles | skills | {"scripts/gh-bot.py", "CLAUDE.md"}) - set(links) == set()
