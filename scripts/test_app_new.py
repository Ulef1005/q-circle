"""CLI tests using isolated, committed template repositories."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).with_name("app-new.py")
TOKENS = "__APP_SLUG__ __APP_PKG__ __APP_TITLE__ __APP_PORT__ __APP_TEST_PORT__\n"


def isolated_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return {**env, "GIT_CONFIG_GLOBAL": "/dev/null", "PYTHONDONTWRITEBYTECODE": "1"}


def git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                           "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args],
                          env=isolated_env(), capture_output=True, text=True, check=True).stdout.strip()


def commit(repo):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "template")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def template(tmp_path):
    repo = tmp_path / "app-template"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "README.md").write_text(TOKENS)
    (repo / "CHANGELOG.md").write_text("Original changelog\n")
    (repo / "__APP_PKG__").mkdir()
    (repo / "__APP_PKG__/__APP_SLUG__.txt").write_text(TOKENS)
    (repo / "binary.dat").write_bytes(b"\0__APP_SLUG__\xff")
    (repo / "invalid.dat").write_bytes(b"\xff__APP_SLUG__")
    (repo / "run.sh").write_text("#!/bin/sh\necho __APP_SLUG__\n")
    (repo / "run.sh").chmod(0o755)
    commit(repo)
    return repo


def cli(template, tmp_path, extra=()):
    args = [sys.executable, str(SCRIPT), "render", "--template", str(template), "--slug", "demo-app",
            "--title", "Demo App", "--port", "9100", "--test-port", "9101", "--dest", str(tmp_path / "app")]
    return subprocess.run(args + list(extra), env=isolated_env(), capture_output=True, text=True)


def files(root):
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_year_placeholder(template, tmp_path):
    (template / "LICENSE").write_text("Copyright (c) __APP_YEAR__ Your Name\n")
    commit(template)
    assert cli(template, tmp_path).returncode == 0
    import datetime
    assert (tmp_path / "app/LICENSE").read_text() == f"Copyright (c) {datetime.date.today().year} Your Name\n"


def test_render(template, tmp_path):
    sha = git(template, "rev-parse", "HEAD")
    # Uncommitted changes must not affect rendering.
    (template / "README.md").write_text("uncommitted\n")
    result = cli(template, tmp_path)
    assert result.returncode == 0, result.stderr
    dest = tmp_path / "app"
    expected = "demo-app demo_app Demo App 9100 9101\n"
    assert (dest / "README.md").read_text() == expected
    assert (dest / "demo_app/demo-app.txt").read_text() == expected
    assert (dest / "binary.dat").read_bytes() == b"\0__APP_SLUG__\xff"
    assert (dest / "invalid.dat").read_bytes() == b"\xff__APP_SLUG__"
    assert (dest / "run.sh").stat().st_mode & 0o777 == 0o755
    assert (dest / "TEMPLATE").read_text() == f"template app-template\ncommit {sha}\n"
    assert (dest / "CHANGELOG.md").read_text() == "Original changelog\n"


def test_existing_dest(template, tmp_path):
    dest = tmp_path / "app"
    dest.mkdir()
    (dest / "keep").write_text("keep")
    result = cli(template, tmp_path)
    assert result.returncode == 2
    assert "destination already exists" in result.stderr
    assert files(dest) == {"keep"}


@pytest.mark.parametrize("extra", [
    ("--slug", "A-b"), ("--slug", "a"), ("--slug", "1a"), ("--slug", "a" * 31),
    ("--test-port", "9100"), ("--port", "1023"), ("--test-port", "65536"),
    ("--title", 'Bad "title'), ("--title", " "), ("--title", "Bad\ttitle"), ("--slug", "import"), ("--slug", "json"), ("--title", "Bad `title"), ("--title", "Bad ${title}"), ("--title", "Bad <b>"), ("--title", "Bad\\title"), ("--title", "Bad\ntitle"),
])
def test_invalid_input(template, tmp_path, extra):
    result = cli(template, tmp_path, extra=extra)
    assert result.returncode == 2
    assert "app-new:" in result.stderr
    assert not (tmp_path / "app").exists()


def test_unknown_placeholder(template, tmp_path):
    (template / "unknown.txt").write_text("fine\n__UNKNOWN_TOKEN__\n")
    (template / "__UNKNOWN_PATH__.txt").write_text("fine\n")
    commit(template)
    result = cli(template, tmp_path)
    assert result.returncode == 1
    assert "unknown.txt:2:" in result.stderr
    assert "__UNKNOWN_PATH__.txt:0:" in result.stderr
    assert (tmp_path / "app/unknown.txt").exists()


def test_dry_run(template, tmp_path):
    result = cli(template, tmp_path, ("--dry-run",))
    assert result.returncode == 0, result.stderr
    assert "would write" in result.stdout
    assert not (tmp_path / "app").exists()


def test_explicit_ref(template, tmp_path):
    sha = git(template, "rev-parse", "HEAD")
    (template / "README.md").write_text("new commit\n")
    commit(template)
    result = cli(template, tmp_path, extra=("--ref", sha))
    assert result.returncode == 0, result.stderr
    assert "Demo App" in (tmp_path / "app/README.md").read_text()
    assert f"commit {sha}\n" in (tmp_path / "app/TEMPLATE").read_text()


def test_path_collision(template, tmp_path):
    (template / "__APP_SLUG__").write_text("one")
    (template / "demo-app").write_text("two")
    commit(template)
    result = cli(template, tmp_path)
    assert result.returncode == 2
    assert "paths collide" in result.stderr
    assert not (tmp_path / "app").exists()


def test_renders_a_template_that_is_a_folder_of_a_bigger_repo(tmp_path):
    repo = tmp_path / "q-circle"
    (repo / "template/__APP_PKG__").mkdir(parents=True)
    (repo / "wiki").mkdir()
    (repo / "wiki/index.md").write_text("not part of the app\n")
    (repo / "template/README.md").write_text("# __APP_TITLE__\n")
    (repo / "template/__APP_PKG__/main.py").write_text("PORT = __APP_PORT__\n")
    git(repo, "init", "-q", "-b", "main")
    commit(repo)
    result = cli(repo / "template", tmp_path)
    assert result.returncode == 0, result.stderr
    assert files(tmp_path / "app") == {"README.md", "TEMPLATE", "demo_app/main.py"}
    assert (tmp_path / "app/README.md").read_text() == "# Demo App\n"


def test_a_slug_of_the_template_or_a_dependency_is_refused(template, tmp_path):
    (template / "design").mkdir()
    (template / "design/a.txt").write_text("x\n")
    (template / "requirements.txt").write_text("fastapi==1.0\n")
    commit(template)
    for slug in ("design", "fastapi"):
        result = cli(template, tmp_path, extra=("--slug", slug))
        assert result.returncode == 2, result.stderr
        assert "take another one" in result.stderr
        assert not (tmp_path / "app").exists()


def test_nothing_half_made_is_left(template, tmp_path):
    assert cli(template, tmp_path).returncode == 0
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".app-")]
