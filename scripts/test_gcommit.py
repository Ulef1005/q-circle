"""Tests for gcommit.py (pytest; also runnable as `python3 scripts/test_gcommit.py`)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

G = str(Path(__file__).with_name("gcommit.py"))


def sh(cwd, *a):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True)


def repo():
    d = Path(tempfile.mkdtemp()).resolve()
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        sh(d, "git", *c)
    (d / "a.md").write_text("a\n")
    (d / "b.md").write_text("b\n")
    sh(d, "git", "add", "a.md", "b.md")
    sh(d, "git", "commit", "-qm", "init")
    (d / "msg.txt").write_text("subject\n")
    return d


def last_files(d):
    return sh(d, "git", "show", "--name-only", "--format=", "HEAD").stdout.split()


def test_commits_only_the_named_path():
    d = repo()
    (d / "a.md").write_text("a2\n")
    (d / "b.md").write_text("b2\n")
    r = sh(d, sys.executable, G, "msg.txt", "a.md")
    assert r.returncode == 0 and last_files(d) == ["a.md"]
    assert "b.md" in sh(d, "git", "status", "--short").stdout
    assert sh(d, "git", "diff", "--cached", "--name-only").stdout == ""


def test_refuses_when_the_index_holds_another_file():
    d = repo()
    (d / "a.md").write_text("a2\n")
    (d / "b.md").write_text("b2\n")
    sh(d, "git", "add", "b.md")
    r = sh(d, sys.executable, G, "msg.txt", "a.md")
    assert r.returncode == 1 and "b.md" in r.stderr


def test_refuses_sweeping_and_bad_input():
    d = repo()
    for bad in (".", "*", "-A", ":/"):
        assert sh(d, sys.executable, G, "msg.txt", bad).returncode == 1, bad
    assert sh(d, sys.executable, G, "missing.txt", "a.md").returncode == 1
    r = sh(d, sys.executable, G, "msg.txt", "a.md")
    assert r.returncode == 1 and "nothing to commit" in r.stderr
    assert sh(d, sys.executable, G, "msg.txt", "../x").returncode == 1
    assert sh(d, sys.executable, G).returncode == 2


def test_a_directory_path_commits_its_files():
    d = repo()
    (d / "sub").mkdir()
    (d / "sub" / "c.md").write_text("c\n")
    (d / "a.md").write_text("a2\n")
    assert sh(d, sys.executable, G, "msg.txt", "sub").returncode == 0
    assert last_files(d) == ["sub/c.md"]


def test_works_from_a_subdirectory():
    d = repo()
    (d / "sub").mkdir()
    (d / "sub" / "c.md").write_text("c\n")
    r = sh(d / "sub", sys.executable, G, str(d / "msg.txt"), "c.md")
    assert r.returncode == 0 and last_files(d) == ["sub/c.md"]


def test_a_symlink_is_committed_as_the_link():
    d = repo()
    os.symlink("a.md", d / "link")
    r = sh(d, sys.executable, G, "msg.txt", "link")
    assert r.returncode == 0 and last_files(d) == ["link"]
    assert sh(d, "git", "ls-tree", "HEAD", "link").stdout.startswith("120000")


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
