"""The role pages fit the scripts and the skill that read them."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import handoff  # noqa: E402

SHIPPED = ("wiki-agent", "product", "architect", "marketing", "design", "app-session")
ASKED = ("product", "architect", "marketing", "design")           # an advisor, and a session may hold it
SECTIONS = ("Summary", "Role", "Artifacts", "Limits", "Storage", "Start Prompt")
SKILL = ROOT / ".claude/skills/ask-role/SKILL.md"
ADVISOR = ROOT / ".claude/agents/role-advisor.md"


def page(role):
    return (ROOT / "roles" / f"{role}.md").read_text()


def aliases(role):
    line = re.search(r"^- \*\*Aliases:\*\*(.*)$", page(role), re.M)
    return re.findall(r"`([^`]+)`", line.group(1))


@pytest.mark.parametrize("role", SHIPPED)
def test_a_role_page_has_its_sections_and_a_start_prompt(role):
    fm, body = handoff.parse_fm(page(role))
    assert fm["type"] == "role" and body.strip().startswith("# " + fm["title"])
    have = re.findall(r"^## (.+)$", body, re.M)
    assert [s for s in SECTIONS if s not in have] == []
    assert "```" in body.split("\n## Start Prompt\n")[1]
    for field in ("Purpose", "Kind", "Aliases", "Default model", "Works with"):
        assert f"- **{field}:**" in body, field


def test_no_two_roles_share_an_alias():
    names = [a.lower() for role in SHIPPED for a in aliases(role)]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("role", ASKED)
def test_a_role_can_be_asked_and_held(role):
    text = page(role)
    assert re.search(r"^### Advisor\n.*?^```\n.*?<app>.*?^```$", text, re.M | re.S)
    # the pattern project-brief.py uses to print the role line
    line = re.search(r"Start Prompt role line.*?\n```[^\n]*\n(.*?)\n```", text, re.S).group(1)
    assert "<session-name>" in line and f"roles/{role}.md" in line


def test_the_advisor_can_only_read():
    fm, _ = handoff.parse_fm(ADVISOR.read_text())
    assert fm["name"] == "role-advisor"
    assert {t.strip() for t in fm["tools"].split(",")} == {"Read", "Grep", "Glob"}


def test_the_skill_starts_the_advisor_and_names_files_that_exist():
    text = SKILL.read_text()
    assert "`role-advisor`" in text and (ROOT / "wiki/templates/decision-log.md").is_file()


@pytest.mark.parametrize("path", [ROOT / "roles" / f"{r}.md" for r in SHIPPED] + [SKILL, ADVISOR], ids=lambda p: p.stem)
def test_every_script_named_exists(path):
    missing = [s for s in re.findall(r"scripts/[\w-]+\.py", path.read_text()) if not (ROOT / s).is_file()]
    assert missing == []


def test_a_role_made_from_the_template_can_be_asked_and_held():
    text = (ROOT / "wiki/templates/role.md").read_text()
    for field in ("Purpose", "Kind", "Aliases", "Default model", "Works with"):
        assert f"- **{field}:**" in text, field
    assert re.search(r"^### Advisor\n.*?^```\n.*?<app>.*?^```$", text, re.M | re.S)
    assert "<session-name>" in re.search(r"Start Prompt role line.*?\n```[^\n]*\n(.*?)\n```", text, re.S).group(1)


def test_the_index_lists_every_role_page():
    index = (ROOT / "wiki/index.md").read_text()
    assert [r for r in SHIPPED if f"(../roles/{r}.md)" not in index] == []


@pytest.mark.parametrize("path", sorted(ROOT.glob("roles/*.md")) + sorted(ROOT.glob(".claude/skills/*/*.md")), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_the_bot_and_the_deploy_check_are_named_with_what_they_need(path):
    text = path.read_text()
    assert not re.search(r"gh-bot\.py (?!--repo)(?:pr|issue|api|release)\b", text)
    assert not re.search(r"clearance\.py check-deploy(?! <owner>/<repo> <sha> --as)", text)
