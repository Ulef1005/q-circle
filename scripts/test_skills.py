"""The skills fit the scripts, pages and hooks they name."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import handoff  # noqa: E402

SKILLS = ROOT / ".claude/skills"
SESSION = ("start-agent", "stop-agent", "handoff-read", "project-start", "project-open", "project-review")
BUILD = ("app-new", "issue-slicer", "design-builder", "reviewer-chain")
FILES = sorted(SKILLS.glob("*/*.md"))


def skill(name):
    return (SKILLS / name / "SKILL.md").read_text()


@pytest.mark.parametrize("folder", sorted(p.parent for p in SKILLS.glob("*/SKILL.md")), ids=lambda p: p.name)
def test_a_skill_has_its_folder_name_and_a_description(folder):
    fm, _ = handoff.parse_fm((folder / "SKILL.md").read_text())
    assert fm["name"] == folder.name
    assert 80 < len(fm["description"]) <= 1024


def test_the_skills_are_there():
    assert [s for s in SESSION + BUILD if not (SKILLS / s / "SKILL.md").is_file()] == []


def in_an_app(name):
    """A script a skill puts into an app's repo: it ships in that skill's templates folder."""
    return any(SKILLS.glob(f"*/templates/{Path(name).name}"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_linked_file_exists(path):
    links = [x for x in re.findall(r"\]\(([^)#]+)\)", path.read_text()) if "://" not in x]
    assert [x for x in links if not (path.parent / x).exists()] == []


@pytest.mark.parametrize("path", FILES + sorted((ROOT / "roles").glob("*.md")), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_skill_named_exists(path):
    named = re.findall(r"`/?([a-z]+(?:-[a-z]+)+)(?: [^`]*)?`(?= skill|, step| for `)", path.read_text())
    named += re.findall(r"\((?:`)?(project-[a-z]+|app-new|reviewer-chain|start-agent|handoff-read|design-builder)(?:`)?\)", path.read_text())
    assert [n for n in named if not (SKILLS / n / "SKILL.md").is_file()] == []


def test_the_app_new_call_is_one_the_script_takes(tmp_path):
    call = re.search(r"python3 scripts/app-new\.py (.+)", skill("app-new")).group(1)
    used = set(re.findall(r"--[a-z-]+", call))
    out = subprocess.run([sys.executable, str(ROOT / "scripts/app-new.py"), "render", "--help"], capture_output=True, text=True).stdout
    assert {"--template", "--dest", "--slug", "--title", "--port", "--test-port"} <= used
    assert [o for o in used if o not in out] == []


@pytest.mark.parametrize("name", ["reviewer-chain", "coder-chain"])
def test_the_chain_options_named_exist(name):
    text = skill("reviewer-chain") if name == "reviewer-chain" else (ROOT / ".claude/agents/coder.md").read_text()
    source = (ROOT / f"scripts/{name}.py").read_text()
    used = set(re.findall(r"--[a-z][a-z-]+", "\n".join(re.findall(r"`[^`]*`|```.*?```", text, re.S))))
    assert used and [o for o in used if f'"{o}"' not in source] == []


def test_the_base_copy_is_checked(tmp_path):
    tool, base = SKILLS / "design-builder/templates/tokens_base.py", SKILLS / "design-builder/base/tokens.css"
    run = lambda *a: subprocess.run([sys.executable, str(tool), *map(str, a)], capture_output=True, text=True)  # noqa: E731
    assert run("check", tmp_path).returncode == 1
    assert run("sync", tmp_path, base).returncode == 0
    assert run("check", tmp_path, base).returncode == 0
    copy = tmp_path / "tokens/tokens.css"
    assert copy.read_bytes().endswith(base.read_bytes())
    copy.write_text(copy.read_text().replace("44px", "40px"))
    assert run("check", tmp_path).returncode == 1


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_script_template_and_role_page_named_exists(path):
    named = re.findall(r"(?:scripts|wiki/templates|roles)/[\w-]+\.(?:py|md)", path.read_text())
    assert [n for n in named if not (ROOT / n).is_file() and not in_an_app(n)] == []


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_subcommand_named_exists(path):
    for script, sub in re.findall(r"scripts/(handoff|session-worktree|clearance)\.py ([a-z][a-z-]+)", path.read_text()):
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / f"{script}.py"), "--help"], capture_output=True, text=True)
        assert re.search(rf"\b{sub}\b", out.stdout + out.stderr), f"{script}.py {sub}"


def test_the_stop_skill_names_the_sections_the_handoff_check_wants():
    rows = re.findall(r"^\| ([A-Z][A-Za-z ]+) \|", skill("stop-agent"), re.M)
    want = [s[3:] for s in handoff.SECTIONS] + ["Do Not Touch"]
    assert [r for r in rows if r != "Section"] == want


def test_the_contract_names_the_start_and_stop_skills():
    text = (ROOT / "CLAUDE.md").read_text()
    start, stop = (re.search(rf"^### {h}\n(.*?)(?=^##)", text, re.M | re.S).group(1) for h in ("Start", "Stop"))
    assert "/start-agent" in start and "/project-open" in start and "/stop-agent" in stop


def test_the_settings_switch_the_hooks_on():
    hooks = json.loads((ROOT / ".claude/settings.json").read_text())["hooks"]
    used = {}
    for event, groups in hooks.items():
        for group in groups:
            for h in group["hooks"]:
                name = re.search(r"\$CLAUDE_PROJECT_DIR/(scripts/[\w-]+\.py)", h["command"]).group(1)
                assert (ROOT / name).is_file()
                if not h["command"].startswith("python3 "):
                    assert (ROOT / name).stat().st_mode & 0o111, f"{name} is run directly and is not executable"
                used.setdefault(name, set()).add(event)
    assert used["scripts/commit-guard.py"] == {"PreToolUse"}
    assert used["scripts/session-start-guard.py"] == {"PreToolUse", "PostToolUse", "SessionStart", "UserPromptSubmit",
                                                     "PreCompact"}
    assert used["scripts/image-reread-guard.py"] == {"PreToolUse", "PostToolUse", "SessionStart"}
    assert used["scripts/git-output-hint.py"] == {"PostToolUse"}
