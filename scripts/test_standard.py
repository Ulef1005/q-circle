"""The q-circle standard pages (standard/): every page is reachable, every link opens, and they name only what ships."""
import ast
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import handoff  # noqa: E402

STANDARD = ROOT / "standard"
PAGES = sorted(p for p in STANDARD.glob("*.md") if p.name != "README.md")
STAGES = ["idea-spec", "identity-design", "stack-data-model", "repo-checks", "deploy-monitoring", "backup-recovery",
          "ux-concept", "oss-release", "maintenance", "marketing", "code-refactor"]


def links(path):
    text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
    return [t for t in re.findall(r"\]\(([^)\s]+)\)", text) if not re.match(r"[a-z]+:", t)]


def anchors(path):
    heads = re.findall(r"^#+ (.+)$", path.read_text(), flags=re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in heads}


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.stem)
def test_a_page_has_settings_a_heading_and_a_summary(path):
    fm, body = handoff.parse_fm(path.read_text())
    assert fm["type"] == "standard" and set(fm) == {"title", "type"}
    assert body.strip().startswith(f"# {fm['title']}\n\n## Summary\n")


@pytest.mark.parametrize("path", [*PAGES, STANDARD / "README.md"], ids=lambda p: p.stem)
def test_every_link_opens(path):
    broken = []
    for link in links(path):
        name, _, anchor = link.partition("#")
        target = (path.parent / name).resolve() if name else path
        if not target.exists() or (anchor and target.suffix == ".md" and anchor not in anchors(target)):
            broken.append(link)
    assert not broken


def test_the_hub_links_every_page():
    hub = {(STANDARD / link.partition("#")[0]).name for link in links(STANDARD / "app-standard.md")}
    assert {p.name for p in PAGES} - {"app-standard.md"} <= hub


@pytest.mark.parametrize("stage", STAGES)
def test_a_stage_page_ends_with_its_checklist(stage):
    last = (STANDARD / f"{stage}.md").read_text().split("\n## ")[-1]
    assert last.startswith("Done When\n") and "- [ ] " in last


def test_the_labels_are_the_ones_on_the_site():
    tree = ast.parse((ROOT / "design/sources/labels.py").read_text())
    data = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("STATUS", "OTHER")}
    site = {w for row in [*data["STATUS"], *(r for _, rows in data["OTHER"] for r in rows)] for w in row[0]}
    table = (STANDARD / "planning.md").read_text().split("\n## Labels\n")[1].split("\n## ")[0]
    ours = {w for row in table.splitlines() if row.startswith("| ") and "Kept from GitHub" not in row
            for w in re.findall(r"`([^`]+)`", row)}
    assert len(site) > 20 and ours == site
