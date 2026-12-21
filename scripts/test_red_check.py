"""Tests of scripts/red-check.py: new or changed tests must fail on the code without the change."""
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("red_check", HERE / "red-check.py")
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

CODE_V1 = "def add(a, b):\n    return a + b\n"
CODE_V2 = "def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n"
TEST_V1 = "from calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"


def g(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def make_repo(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    g(repo, "init", "-q", "-b", "main")
    g(repo, "config", "user.name", "t")
    g(repo, "config", "user.email", "t@t")
    (repo / "calc.py").write_text(CODE_V1)
    (repo / "test_calc.py").write_text(TEST_V1)
    commit(repo, "base")
    return repo


def commit(repo, msg):
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", msg)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def head_of(repo):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def check(repo, base):
    return rc.main(["--repo", str(repo), "--base", base, "--pythonpath", "."])


def test_new_test_that_fails_on_base_passes(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_sub():\n    from calc import sub\n    assert sub(3, 1) == 2\n")
    commit(repo, "add sub")
    assert check(repo, base) == 0
    out = capsys.readouterr().out
    assert "test_calc.py::test_sub" in out and "pass: all 1" in out


def test_new_test_that_passes_on_base_fails(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    # this test does not exercise the change, so it passes without it
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_add_again():\n    assert add(2, 2) == 4\n")
    commit(repo, "add sub, weak test")
    assert check(repo, base) == 1
    assert "did not fail without the change" in capsys.readouterr().out


def test_changed_test_is_picked(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b + 0\n")
    (repo / "test_calc.py").write_text(TEST_V1.replace("== 3", "== 3 and add(0, 0) == 0"))
    commit(repo, "refactor add, edit test")
    assert check(repo, base) == 1
    assert "test_calc.py::test_add" in capsys.readouterr().out


def test_red_exempt_comment_skips_the_test(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(
        TEST_V1 + "\n\n# red-exempt: guards existing behaviour during the refactor\ndef test_add_again():\n"
        "    assert add(2, 2) == 4\n")
    commit(repo, "exempt")
    assert check(repo, base) == 0
    assert "exempt (red-exempt comment)" in capsys.readouterr().out


def test_only_tests_changed_is_nothing_to_prove(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_add_zero():\n    assert add(0, 0) == 0\n")
    commit(repo, "more tests")
    assert check(repo, base) == 0
    assert "only tests changed" in capsys.readouterr().out


def test_skip_trailer_skips(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_add_again():\n    assert add(2, 2) == 4\n")
    commit(repo, "rename\n\nRed-check: skip mass rename, behaviour unchanged")
    assert check(repo, base) == 0
    assert "skipped by the commit line" in capsys.readouterr().out


def test_new_code_file_is_removed_on_base(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "extra.py").write_text("def mul(a, b):\n    return a * b\n")
    (repo / "test_extra.py").write_text("from extra import mul\n\n\ndef test_mul():\n    assert mul(2, 3) == 6\n")
    commit(repo, "new module")
    assert check(repo, base) == 0  # the import fails on the base: the test errors, which counts as red
    assert "error" in capsys.readouterr().out


def test_class_methods_are_picked(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(
        TEST_V1 + "\n\nclass TestSub:\n    def test_sub(self):\n        from calc import sub\n        assert sub(3, 1) == 2\n")
    commit(repo, "class test")
    assert check(repo, base) == 0
    assert "test_calc.py::TestSub::test_sub" in capsys.readouterr().out


def test_bad_base_cannot_run(tmp_path, capsys):
    repo = make_repo(tmp_path)
    assert check(repo, "no-such-ref") == 2
    assert "cannot run" in capsys.readouterr().err


def test_worktree_is_removed(tmp_path):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_sub():\n    from calc import sub\n    assert sub(3, 1) == 2\n")
    commit(repo, "add sub")
    assert check(repo, base) == 0  # the run reached the worktree and finished
    out = subprocess.run(["git", "-C", str(repo), "worktree", "list"], capture_output=True, text=True).stdout
    assert len(out.strip().splitlines()) == 1


def test_parametrized_case_failing_counts_as_red(tmp_path):
    junit = tmp_path / "j.xml"
    junit.write_text('<testsuites><testsuite>'
                     '<testcase classname="test_x" name="test_p[1]"><failure/></testcase>'
                     '<testcase classname="test_x" name="test_p[2]"/>'
                     '</testsuite></testsuites>')
    assert rc.results(junit, {"test_x.py::test_p"}) == {"test_x.py::test_p": "failed"}



def test_collection_error_in_one_file_does_not_hide_another(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "extra.py").write_text("X = 1\n")
    (repo / "test_extra.py").write_text("from extra import X\n\n\ndef test_x():\n    assert X == 1\n")
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_add_again():\n    assert add(2, 2) == 4\n")
    commit(repo, "new module plus a weak test")
    assert check(repo, base) == 1  # test_extra cannot import on the base, but test_add_again still runs and passes
    out = capsys.readouterr().out
    assert "passed   on the base  test_calc.py::test_add_again" in out
    assert "error    on the base  test_extra.py::test_x" in out


def test_marker_inside_a_string_is_not_an_exemption(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(
        TEST_V1 + '\n\ndef test_add_again():\n    note = "# red-exempt: not a comment"\n    assert add(2, 2) == 4\n')
    commit(repo, "string marker")
    assert check(repo, base) == 1
    assert "exempt (red-exempt comment)" not in capsys.readouterr().out


def test_unittest_testcase_methods_are_picked(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(
        TEST_V1 + "\n\nimport unittest\n\n\nclass SubCase(unittest.TestCase):\n    def test_sub(self):\n"
        "        from calc import sub\n        self.assertEqual(sub(3, 1), 2)\n")
    commit(repo, "unittest class")
    assert check(repo, base) == 0
    assert "test_calc.py::SubCase::test_sub" in capsys.readouterr().out


def test_a_prose_edit_beside_a_test_is_not_code(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "notes.md").write_text("a note\n")
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_add_zero():\n    assert add(0, 0) == 0\n")
    commit(repo, "test plus a note")
    assert check(repo, base) == 0
    assert "only tests changed" in capsys.readouterr().out


def test_a_test_file_that_does_not_parse_cannot_run(tmp_path, capsys):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "calc.py").write_text(CODE_V2)
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_broken(:\n")
    commit(repo, "broken")
    assert check(repo, base) == 2
    assert "does not parse" in capsys.readouterr().err


def test_a_data_file_is_restored_to_the_base(tmp_path, capsys):
    repo = make_repo(tmp_path)
    (repo / "limits.toml").write_text("n = 1\n")
    commit(repo, "data")
    base = head_of(repo)
    (repo / "limits.toml").write_text("n = 2\n")
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_limit():\n    assert open('limits.toml').read() == 'n = 2\\n'\n")
    commit(repo, "raise the limit")
    assert check(repo, base) == 0  # fails on the base, because the toml is put back
    assert "only tests changed" not in capsys.readouterr().out


def test_a_skip_line_needs_a_reason_on_the_same_line(tmp_path):
    repo = make_repo(tmp_path)
    base = head_of(repo)
    (repo / "test_calc.py").write_text(TEST_V1 + "\n\ndef test_again():\n    assert add(2, 2) == 4\n")
    (repo / "calc.py").write_text(CODE_V1 + "\n# touched\n")
    commit(repo, "no reason\n\nRed-check: skip\nCo-Authored-By: x")
    assert check(repo, base) == 1  # the skip line is empty, so the check runs and the test passes on the base

if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", __file__]))
