"""check.sh: landing a change to pages only skips the tests and the design steps; everything else runs them all."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ID = {f"GIT_{who}_{what}": v for who in ("AUTHOR", "COMMITTER") for what, v in (("NAME", "Sam"), ("EMAIL", "sam@example.com"))}
CLEAN = {k: v for k, v in os.environ.items() if k not in ("CHECK_BASE", "CI", "GITHUB_ACTIONS")}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env={**CLEAN, **ID}).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A repo with check.sh whose steps only print their names."""
    (tmp_path / "scripts").mkdir()
    text = (ROOT / "scripts/check.sh").read_text()
    head, tail = text.split("\nstep files files\n")
    fake = "\nstep() { echo \"ran $1\"; }\nstep files files\n"
    (tmp_path / "scripts/check.sh").write_text(head + fake + tail)
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "scripts")
    git(tmp_path, "commit", "-q", "-m", "one")
    return tmp_path


def ran(repo, *files, **env):
    base = git(repo, "rev-parse", "HEAD")
    for f in files:
        (repo / f).parent.mkdir(parents=True, exist_ok=True)
        (repo / f).write_text("x\n")
        git(repo, "add", f)
    if files:
        git(repo, "commit", "-q", "-m", "two")
    env = {"CHECK_BASE": base, **env}
    out = subprocess.run(["bash", "scripts/check.sh"], cwd=repo, capture_output=True, text=True, check=True,
                         env={**CLEAN, **{k: v for k, v in env.items() if v}}).stdout
    return [line[4:] for line in out.splitlines() if line.startswith("ran ")]


ALL = ["files", "private", "tests", "tokens", "frames", "secrets"]
PAGES = ["files", "private", "secrets"]


def test_pages_only_skips_the_tests_and_the_design_steps(repo):
    assert ran(repo, "wiki/ideas/a.md", "roles/product/x/product-x.md", "wiki/ideas/größe.md") == PAGES


@pytest.mark.parametrize("extra", ["scripts/x.py", "wiki/x.py", "README.md", "standard/wiki/x.md", "site/x.html"])
def test_any_other_file_runs_everything(repo, extra):
    assert ran(repo, "wiki/ideas/a.md", extra) == ALL


@pytest.mark.parametrize("env", [{"CHECK_BASE": ""}, {"CI": "true"}, {"GITHUB_ACTIONS": "true"}, {"CHECK_BASE": "no-such-commit"}])
def test_a_full_run_github_or_an_unknown_base_runs_everything(repo, env):
    assert ran(repo, "wiki/ideas/a.md", **env) == ALL


def test_no_change_runs_everything(repo):
    assert ran(repo) == ALL
