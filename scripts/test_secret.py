"""Tests for secret.py and loopconfig.py: references, the password-manager command, and the settings file."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import secret  # noqa: E402


def test_env_ref(monkeypatch):
    monkeypatch.setenv("TL_TEST_KEY", "  abc123\n")
    assert secret.read("env:TL_TEST_KEY") == "abc123"


def test_env_ref_missing(monkeypatch):
    monkeypatch.delenv("TL_TEST_KEY", raising=False)
    with pytest.raises(secret.SecretError, match="env:TL_TEST_KEY: empty value"):
        secret.read("env:TL_TEST_KEY")


def test_file_ref(tmp_path):
    f = tmp_path / "key.pem"
    f.write_text("-----KEY-----\n")
    assert secret.read(f"file:{f}") == "-----KEY-----"


def test_file_ref_missing(tmp_path):
    with pytest.raises(secret.SecretError, match="cannot read file:"):
        secret.read(f"file:{tmp_path / 'nope'}")


def test_command_ref_replaces_placeholder(tmp_path):
    tool = tmp_path / "pm"
    tool.write_text("#!/bin/sh\n[ \"$1\" = get ] && [ \"$2\" = vault/item ] && echo s3cret\n")
    tool.chmod(0o755)
    assert secret.read("vault/item", command=[str(tool), "get", "{ref}"]) == "s3cret"


def test_command_ref_appends_without_placeholder(tmp_path):
    tool = tmp_path / "pm"
    tool.write_text("#!/bin/sh\necho \"got:$1\"\n")
    tool.chmod(0o755)
    assert secret.read("item", command=[str(tool)]) == "got:item"


def test_command_failure_never_shows_output(tmp_path):
    tool = tmp_path / "pm"
    tool.write_text("#!/bin/sh\necho leaked-value; exit 3\n")
    tool.chmod(0o755)
    with pytest.raises(secret.SecretError) as e:
        secret.read("item", command=[str(tool)])
    assert "exited 3" in str(e.value) and "leaked-value" not in str(e.value)


def test_no_command_configured():
    with pytest.raises(secret.SecretError, match="no \\[secrets\\] command"):
        secret.read("vault/item", command=[])


def test_cli_prints_only_the_value(monkeypatch):
    env = dict(os.environ, TL_TEST_KEY="v4lue")
    p = subprocess.run([sys.executable, str(HERE / "secret.py"), "read", "env:TL_TEST_KEY"],
                       capture_output=True, text=True, env=env)
    assert p.returncode == 0 and p.stdout == "v4lue"


def test_cli_usage():
    p = subprocess.run([sys.executable, str(HERE / "secret.py")], capture_output=True, text=True)
    assert p.returncode == 2


def test_loopconfig_reads_file_and_expands_workspace(tmp_path):
    cfg = tmp_path / "q-circle.toml"
    cfg.write_text('[owner]\nname = "Sam"\ngithub = "sam"\n[paths]\nworkspace = "%s"\n' % tmp_path)
    code = ("import loopconfig as c; print(c.OWNER, c.GITHUB_OWNER, c.WORKSPACE, c.WORKTREES, "
            "c.repo_path('my-app'))")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=HERE,
                       env=dict(os.environ, Q_CIRCLE_CONFIG=str(cfg), PYTHONPATH=str(HERE)))
    assert p.returncode == 0, p.stderr
    assert p.stdout.split() == ["Sam", "sam", str(tmp_path), str(tmp_path / "_worktrees"), str(tmp_path / "my-app")]


def test_loopconfig_defaults_without_file(tmp_path):
    code = "import loopconfig as c; print(c.OWNER == 'the owner', c.WORKSPACE == c.MAIN.parent)"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=HERE,
                       env=dict(os.environ, Q_CIRCLE_CONFIG=str(tmp_path / "none.toml"), PYTHONPATH=str(HERE)))
    assert p.stdout.split() == ["True", "True"], p.stderr


@pytest.mark.parametrize("text", ["[owner]\ngithub = your-name\n", 'paths = "x"\n', '[secrets]\ncommand = "op read {ref}"\n'])
def test_broken_settings_stop_scripts_but_not_the_guard(tmp_path, text):
    cfg = tmp_path / "q-circle.toml"
    cfg.write_text(text)
    env = dict(os.environ, Q_CIRCLE_CONFIG=str(cfg))
    p = subprocess.run([sys.executable, str(HERE / "loopconfig.py")], capture_output=True, text=True, env=env)
    assert p.returncode == 1 and "loopconfig:" in p.stderr
    event = '{"tool_name": "Bash", "tool_input": {"command": "git commit -am x"}, "cwd": "/"}'
    p = subprocess.run([sys.executable, str(HERE / "commit-guard.py")], input=event, capture_output=True, text=True, env=env)
    assert p.returncode == 2, p.stderr


def test_a_worktree_uses_the_main_checkouts_settings(tmp_path):
    main = tmp_path / "q-circle"
    (main / "scripts").mkdir(parents=True)
    (main / "scripts" / "loopconfig.py").write_text((HERE / "loopconfig.py").read_text())
    run = lambda *a: subprocess.run(["git", "-C", str(main), "-c", "user.name=t", "-c", "user.email=t@example.com", *a],  # noqa: E731
                                    check=True, capture_output=True)
    run("init", "-q")
    run("add", "scripts")
    run("commit", "-qm", "x")
    run("worktree", "add", "-q", str(tmp_path / "trees" / "session"), "-b", "s")
    (main / "q-circle.toml").write_text('[owner]\ngithub = "sam"\n')
    env = {k: v for k, v in os.environ.items() if k not in ("Q_CIRCLE_CONFIG", "PYTHONPATH")}
    code = "import loopconfig as c; print(c.GITHUB_OWNER, c.REPO_NAME, c.WORKSPACE)"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                       cwd=tmp_path / "trees" / "session" / "scripts")
    assert p.stdout.split() == ["sam", "q-circle", str(tmp_path.resolve())], p.stderr
