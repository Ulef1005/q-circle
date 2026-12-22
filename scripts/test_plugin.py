"""The plugin, the release number and the agent coach agree with the rest of the repo."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text())


def test_the_marketplace_points_at_the_plugin():
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    (entry,) = market["plugins"]
    assert entry["name"] == PLUGIN["name"] == market["name"] == "q-circle"
    assert (ROOT / entry["source"] / ".claude-plugin/plugin.json").is_file()


def test_the_plugin_carries_the_current_guide():
    assert (ROOT / "plugin/skills/coach/agent-guide.md").read_bytes() == (ROOT / "site/agent-guide.md").read_bytes()


def test_a_plugin_skill_has_its_folder_name_and_links_inside_the_plugin():
    skills = sorted((ROOT / "plugin/skills").glob("*/SKILL.md"))
    assert [s.parent.name for s in skills] == ["coach", "setup"]
    for s in skills:
        text = s.read_text()
        assert f"\nname: {s.parent.name}\n" in text
        for link in re.findall(r"\]\(([^)#]+)\)", text):
            assert (s.parent / link).resolve().is_relative_to(ROOT / "plugin") and (s.parent / link).is_file()


def test_one_version_everywhere():
    newest = re.search(r"^## (\d+\.\d+\.\d+)", (ROOT / "CHANGELOG.md").read_text(), re.M).group(1)
    site = re.search(r'^VERSION = "([\d.]+)"', (ROOT / "design/sources/home.py").read_text(), re.M).group(1)
    assert PLUGIN["version"] == newest and newest.startswith(site + ".")


def test_every_path_the_coach_names_exists():
    table = (ROOT / "site/agent-guide.md").read_text().split("## Where everything is")[1].split("## Part 1")[0]
    cells = [r.split("|")[2] for r in table.splitlines() if r.count("|") == 3]
    paths = [x for c in cells for x in re.findall(r"`([^`]+)`", c) if "<" not in x]
    assert len(paths) > 10 and [p for p in paths if not (ROOT / p).exists()] == []


def test_other_agents_find_the_same_skills():
    assert (ROOT / ".agents/skills").resolve() == (ROOT / ".claude/skills").resolve()
