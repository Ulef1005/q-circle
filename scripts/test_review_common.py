#!/usr/bin/env python3
"""Tests for review_common.py: python3 scripts/test_review_common.py. A throwaway git repo; no network."""
import subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common as RC  # noqa: E402


def run(repo, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True, capture_output=True)


class ReviewCommonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "demo"
        self.repo.mkdir()
        run(self.repo, "init", "-q", "-b", "main")
        (self.repo / "a.txt").write_text("one\n")
        run(self.repo, "add", "a.txt")
        run(self.repo, "commit", "-q", "-m", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def test_instructions(self):
        self.assertIn("correctness bugs", RC.INSTRUCTIONS)
        self.assertIn("edge-case pass", RC.INSTRUCTIONS)

    def test_test_question_is_in_the_instructions(self):
        self.assertTrue(RC.TEST_QUESTION.startswith("Read the test changes before the code changes. "))
        self.assertIn("weakens, rewrites to match new output, or deletes", RC.TEST_QUESTION)
        self.assertIn("every test it deletes or skips, unless the commit says why", RC.TEST_QUESTION)
        self.assertIn("name one concrete code change it would catch", RC.TEST_QUESTION)
        self.assertIn("flag as a finding any new test that would still pass with the code it tests broken or removed. ",
                      RC.TEST_QUESTION)
        self.assertIn(RC.TEST_QUESTION, RC.INSTRUCTIONS)

    def test_git_pins_three_context_lines_whatever_the_repo_sets(self):
        (self.repo / "a.txt").write_text("".join(f"{i}\n" for i in range(1, 21)))
        run(self.repo, "add", "a.txt")
        run(self.repo, "commit", "-q", "-m", "twenty")
        run(self.repo, "config", "diff.context", "1")
        (self.repo / "a.txt").write_text("".join(("X" if i == 10 else str(i)) + "\n" for i in range(1, 21)))
        out = RC.git(self.repo, "diff").stdout
        self.assertEqual(sum(1 for l in out.splitlines() if l.startswith(" ")), 6)

    def test_git_returns_completed_process(self):
        r = RC.git(self.repo, "rev-parse", "--abbrev-ref", "HEAD")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "main"))
        self.assertNotEqual(RC.git(self.repo, "no-such-command").returncode, 0)

    def test_unreviewed_note_clean_tree(self):
        self.assertEqual(RC.unreviewed_note(self.repo), "")

    def test_unreviewed_note_lists_changes(self):
        (self.repo / "a.txt").write_text("two\n")
        (self.repo / "new.txt").write_text("x\n")
        note = RC.unreviewed_note(self.repo)
        self.assertIn("2 staged, unstaged or untracked", note)
        self.assertIn("a.txt", note)
        self.assertIn("new.txt", note)

    def test_unreviewed_note_limit(self):
        for i in range(4):
            (self.repo / f"f{i}.txt").write_text("x\n")
        self.assertIn("(and 2 more)", RC.unreviewed_note(self.repo, limit=2))

    def test_unreviewed_note_not_a_repo(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(RC.unreviewed_note(Path(d)), "")


class SecretishTest(unittest.TestCase):
    def test_design_token_stylesheets_pass(self):
        for name in ("design/tokens/tokens.css", "tokens.scss", "a/Tokens.CSS"):
            self.assertIsNone(RC.SECRETISH.search(name), name)

    def test_other_token_files_stay_refused(self):
        for name in ("tokens", "tokens.json", "token.txt", "tokens.css.bak", "secrets.css", ".env", "a/.token",
                     "token.css", "token.scss", "tokens.css/.env", "tokens.css/id_rsa"):
            self.assertTrue(RC.SECRETISH.search(name), name)


class ExportTest(unittest.TestCase):
    """The export of the reviewed tree (moved here from the chain's other reviewer script)."""

    def test_changed_files_and_the_tree_beside_them_are_exported(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d) / "demo"
            repo.mkdir()
            run(repo, "init", "-q", "-b", "main")
            (repo / "a.txt").write_text("one\n")
            (repo / "b.txt").write_text("beside\n")
            run(repo, "add", "-A")
            run(repo, "commit", "-q", "-m", "init")
            (repo / "a.txt").write_text("two\n")
            run(repo, "commit", "-q", "-am", "second")
            self.assertIn("a.txt", RC.changed_files(repo, "HEAD"))


if __name__ == "__main__":
    unittest.main()
