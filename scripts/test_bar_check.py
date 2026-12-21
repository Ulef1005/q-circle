"""Tests of scripts/bar-check.py: a change that lowers the test bar must say so."""
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bar_check", HERE / "bar-check.py")
bc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bc)

TEST_V1 = "def test_a():\n    assert 1 == 1\n    assert 2 == 2\n\n\ndef test_b():\n    assert True\n"
SKIP = "@pytest" + ".mark.skip"      # built at run time: this file is not scanned, but keep the source plain
NOQA = "# no" + "qa"


def g(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def make_repo(tmp_path, files=None):
    repo = tmp_path / "r"
    repo.mkdir()
    g(repo, "init", "-q", "-b", "main")
    g(repo, "config", "user.name", "t")
    g(repo, "config", "user.email", "t@t")
    for name, text in (files or {"test_x.py": TEST_V1, "code.py": "x = 1\n"}).items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    commit(repo, "base")
    return repo, head(repo)


def commit(repo, msg):
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg)


def head(repo):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def run(repo, base):
    return bc.main(["--repo", str(repo), "--base", base])


def test_clean_change_passes(tmp_path, capsys):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text(TEST_V1 + "\n\ndef test_c():\n    assert 3 == 3\n")
    commit(repo, "more")
    assert run(repo, base) == 0
    assert "no lowered bar" in capsys.readouterr().out


def test_removed_assertion_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text(TEST_V1.replace("    assert 2 == 2\n", ""))
    commit(repo, "weaken")
    assert run(repo, base) == 1
    assert "fewer assertions" in capsys.readouterr().out


def test_deleted_test_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text("def test_a():\n    assert 1 == 1\n    assert 2 == 2\n    assert True\n")
    commit(repo, "drop test_b")
    assert run(repo, base) == 1
    assert "fewer tests" in capsys.readouterr().out


def test_deleted_test_file_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").unlink()
    commit(repo, "drop file")
    assert run(repo, base) == 1
    assert "test file deleted: test_x.py" in capsys.readouterr().out


def test_moved_test_is_not_a_finding(tmp_path):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text("def test_a():\n    assert 1 == 1\n    assert 2 == 2\n")
    (repo / "test_y.py").write_text("def test_b():\n    assert True\n")
    commit(repo, "split")
    assert run(repo, base) == 0


def test_added_skip_and_suppression_fail(tmp_path, capsys):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text("import pytest\n" + TEST_V1.replace("def test_b", SKIP + "\ndef test_b"))
    (repo / "code.py").write_text("x = 1  " + NOQA + "\n")
    commit(repo, "quiet it")
    assert run(repo, base) == 1
    out = capsys.readouterr().out
    assert "pytest skip/xfail" in out and "'noqa'" in out


def test_threshold_change_in_gate_file_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"pytest.ini": "[pytest]\naddopts = --cov-fail-under=80\n", "code.py": "x = 1\n"})
    (repo / "pytest.ini").write_text("[pytest]\naddopts = --cov-fail-under=60\n")
    commit(repo, "lower coverage")
    assert run(repo, base) == 1
    assert "threshold changed in pytest.ini" in capsys.readouterr().out


def test_declaration_passes(tmp_path, capsys):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text(TEST_V1.replace("    assert 2 == 2\n", ""))
    commit(repo, "weaken\n\nBar-lowered: test_a's second assertion: it checked a constant, not the code")
    assert run(repo, base) == 0
    assert "declared by" in capsys.readouterr().out


def test_placeholder_declaration_does_not_count(tmp_path):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text(TEST_V1.replace("    assert 2 == 2\n", ""))
    commit(repo, "weaken\n\nBar-lowered: <what>: <why>")
    assert run(repo, base) == 1


def test_markdown_is_not_scanned(tmp_path):
    repo, base = make_repo(tmp_path)
    (repo / "notes.md").write_text("Use " + NOQA + " sparingly.\n")
    commit(repo, "docs")
    assert run(repo, base) == 0


def test_removed_suppression_balances(tmp_path):
    repo, base = make_repo(tmp_path, {"code.py": "x = 1  " + NOQA + "\n", "test_x.py": TEST_V1})
    (repo / "code.py").write_text("y = 2  " + NOQA + "\n")
    commit(repo, "move the suppression")
    assert run(repo, base) == 0


def test_bad_base_cannot_run(tmp_path, capsys):
    repo, _ = make_repo(tmp_path)
    assert run(repo, "nope") == 2
    assert "cannot run" in capsys.readouterr().err



def test_renamed_test_file_is_not_a_finding(tmp_path):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").rename(repo / "test_renamed.py")
    commit(repo, "rename")
    assert run(repo, base) == 0


def test_removed_threshold_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"pytest.ini": "[pytest]\naddopts = -q --cov-fail-under=80\n", "code.py": "x = 1\n"})
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -q\n")
    commit(repo, "drop coverage floor")
    assert run(repo, base) == 1
    assert "threshold" in capsys.readouterr().out


def test_threshold_in_coveragerc_is_scanned(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {".coveragerc": "[report]\nfail_under = 90\n", "code.py": "x = 1\n"})
    (repo / ".coveragerc").write_text("[report]\nfail_under = 70  # lowered\n")
    commit(repo, "lower")
    assert run(repo, base) == 1
    assert "threshold changed in .coveragerc" in capsys.readouterr().out


def test_unchanged_threshold_with_a_new_comment_passes(tmp_path):
    repo, base = make_repo(tmp_path, {".coveragerc": "[report]\nfail_under = 90\n", "code.py": "x = 1\n"})
    (repo / ".coveragerc").write_text("[report]\nfail_under = 90  # agreed with the owner\n")
    commit(repo, "comment")
    assert run(repo, base) == 0


def test_a_name_that_only_contains_a_threshold_word_is_not_one(tmp_path):
    repo, base = make_repo(tmp_path, {"test_x.py": "def test_a():\n    admin_count = 3\n    assert admin_count == 3\n"})
    (repo / "test_x.py").write_text("def test_a():\n    admin_count = 4\n    assert admin_count == 4\n")
    commit(repo, "new fixture value")
    assert run(repo, base) == 0


def test_a_suppression_removed_elsewhere_does_not_hide_a_new_one(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"a.py": "x = 1  " + NOQA + "\n", "b.py": "y = 2\n", "test_x.py": TEST_V1})
    (repo / "a.py").write_text("x = 1\n")
    (repo / "b.py").write_text("y = 2  " + NOQA + "\n")
    commit(repo, "move the problem")
    assert run(repo, base) == 1
    assert "'noqa' in b.py" in capsys.readouterr().out


def test_an_empty_declaration_does_not_borrow_the_next_line(tmp_path):
    repo, base = make_repo(tmp_path)
    (repo / "test_x.py").write_text(TEST_V1.replace("    assert 2 == 2\n", ""))
    commit(repo, "weaken\n\nBar-lowered:\nCo-Authored-By: someone")
    assert run(repo, base) == 1


def test_the_checkers_own_tests_are_counted(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"scripts/test_bar_check.py": TEST_V1, "code.py": "x = 1\n"})
    (repo / "scripts/test_bar_check.py").unlink()
    commit(repo, "drop the checker's tests")
    assert run(repo, base) == 1
    assert "test file deleted: scripts/test_bar_check.py" in capsys.readouterr().out


def test_a_renamed_file_keeps_its_suppression(tmp_path):
    repo, base = make_repo(tmp_path, {"mod.py": "import os  " + NOQA + "\nx = 1\n", "test_x.py": TEST_V1})
    g(repo, "mv", "mod.py", "renamed.py")
    commit(repo, "rename")
    assert run(repo, base) == 0


def test_a_camelcase_timeout_change_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"a.test.js": "test('x', () => {\n  setTimeout(done, 5000);\n  expect(1).toBe(1);\n});\n"})
    (repo / "a.test.js").write_text("test('x', () => {\n  setTimeout(done, 60000);\n  expect(1).toBe(1);\n});\n")
    commit(repo, "longer wait")
    assert run(repo, base) == 1
    assert "threshold changed" in capsys.readouterr().out


def test_a_reflowed_threshold_with_the_same_value_passes(tmp_path):
    repo, base = make_repo(tmp_path, {"test_x.py": TEST_V1 + "\n\ndef test_c():\n    run(cmd, timeout=30)\n    assert True\n"})
    (repo / "test_x.py").write_text(TEST_V1 + "\n\ndef test_c():\n    run(cmd, env=e, timeout=30)\n    assert True\n")
    commit(repo, "new argument")
    assert run(repo, base) == 0


def test_a_commented_out_threshold_is_removed(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {".coveragerc": "[report]\nfail_under = 90\n", "code.py": "x = 1\n"})
    (repo / ".coveragerc").write_text("[report]\n# fail_under = 90\n")
    commit(repo, "comment it out")
    assert run(repo, base) == 1
    assert "threshold removed" in capsys.readouterr().out


def test_a_threshold_swapped_for_another_with_the_same_value_fails(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"pytest.ini": "[pytest]\naddopts = -q --cov-fail-under=80\n", "code.py": "x = 1\n"})
    (repo / "pytest.ini").write_text("[pytest]\naddopts = -q --maxfail=80\n")
    commit(repo, "swap")
    assert run(repo, base) == 1
    assert "threshold" in capsys.readouterr().out


def test_a_form_feed_in_a_line_neither_hides_nor_crashes(tmp_path, capsys):
    repo, base = make_repo(tmp_path, {"a.py": "x = 1\n", "test_x.py": TEST_V1})
    (repo / "a.py").write_text("x = 1\nimport os\x0c  " + NOQA + "\ny = 2\x0c\n")
    commit(repo, "form feed")
    assert run(repo, base) == 1
    assert "'noqa' in a.py" in capsys.readouterr().out

if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", __file__]))
