"""The app template (template/), made into an app as app-new.py does it. The app's own tests run in the app."""
import importlib.util
import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template"
spec = importlib.util.spec_from_file_location("app_new", ROOT / "scripts/app-new.py")
app_new = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_new)


@pytest.fixture(scope="module")
def app():
    """The rendered files of the working copy: {path: (bytes, mode)}."""
    values = app_new.replacements(SimpleNamespace(slug="reading-list", title="Reading List", port=8100, test_port=8101))
    names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "."], cwd=TEMPLATE, capture_output=True,
                           text=True, check=True).stdout.split("\0")
    found = [(n, (TEMPLATE / n).read_bytes(), (TEMPLATE / n).stat().st_mode & 0o777) for n in names if n and (TEMPLATE / n).is_file()]
    files = [app_new.render_file(*f, values) for f in found]
    assert app_new.leftovers(files) == []
    return {name: (data, mode) for name, data, mode in files}


def test_every_script_can_be_read(app):
    shell = [n for n, (data, _) in app.items() if data.startswith(b"#!/usr/bin/env bash")]
    assert {"scripts/check.sh", "deploy/promote.sh", "deploy/refresh-test-data.sh", "scripts/reading-list-test-deploy.sh"} <= set(shell)
    for name in shell:
        assert subprocess.run(["bash", "-n"], input=app[name][0]).returncode == 0, name
        assert app[name][1] & 0o100, f"{name} is not executable"
    for name, (data, _) in app.items():
        if name.endswith(".py"):
            compile(data, name, "exec")


def test_the_labels_are_the_ones_in_the_standard(app):
    table = (ROOT / "standard/planning.md").read_text().split("\n## Labels\n")[1].split("\n## ")[0]
    ours = {w for row in table.splitlines() if row.startswith("| ") for w in re.findall(r"`([^`]+)`", row)}
    labels = json.loads(app[".github/labels.json"][0])
    assert {label["name"] for label in labels} == ours and len(labels) == len(ours)


def test_every_issue_form_uses_labels_that_exist(app):
    labels = {label["name"] for label in json.loads(app[".github/labels.json"][0])}
    forms = {n: data.decode() for n, (data, _) in app.items() if n.startswith(".github/ISSUE_TEMPLATE/") and n.endswith(".md")}
    assert {Path(n).name for n in forms} == {"bug.md", "enhancement.md", "idea.md"}
    for name, text in forms.items():
        used = {w.strip() for w in re.search(r"^labels: (.+)$", text, re.M)[1].split(",")}
        assert used <= labels and "needs-triage" in used, name


def test_q_circle_has_the_same_idea_form():
    assert (ROOT / ".github/ISSUE_TEMPLATE/idea.md").read_text() == (TEMPLATE / ".github/ISSUE_TEMPLATE/idea.md").read_text()


def test_the_design_files_are_those_of_the_design_builder():
    builder = ROOT / ".claude/skills/design-builder"
    assert (TEMPLATE / "scripts/tokens_base.py").read_text() == (builder / "templates/tokens_base.py").read_text()
    assert (TEMPLATE / "design/tokens/tokens.css").read_text().endswith((builder / "base/tokens.css").read_text())
