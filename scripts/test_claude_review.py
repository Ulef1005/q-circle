#!/usr/bin/env python3
"""Tests for claude-review.py: python3 scripts/test_claude_review.py

A throwaway git repo and a stub `claude` (via $CLAUDE_BIN) stand in for the real thing; the real claude is never called."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_common as RC  # noqa: E402

SCRIPT = Path(__file__).with_name("claude-review.py")

STUB = r'''#!/usr/bin/env python3
import json, os, sys
mode = os.environ.get("STUB_MODE", "ok")
open(os.environ["STUB_LOG"], "w").write(json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:],
    "patch": os.path.exists(".review/change.patch")}))
if mode == "limit":
    print(json.dumps({"is_error": True, "result": "Claude usage limit reached"})); sys.exit(1)
if mode == "empty":
    print(json.dumps({"is_error": False, "result": ""})); sys.exit(0)
print(json.dumps({"is_error": False, "result": "model line: stub\nfinding", "usage": {"input_tokens": 5, "output_tokens": 2}}))
'''


def git(repo, *a):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=repo, check=True, capture_output=True)


class ClaudeReview(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "demo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "a.txt").write_text("one\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "init")
        (self.repo / "a.txt").write_text("two\n")
        git(self.repo, "commit", "-q", "-am", "second")
        self.stub = self.tmp / "claude"
        self.stub.write_text(STUB)
        self.stub.chmod(self.stub.stat().st_mode | stat.S_IXUSR)
        self.log = self.tmp / "stub.json"
        self.out = self.tmp / "out"

    def run_review(self, mode="ok", *extra):
        env = dict(os.environ, CLAUDE_BIN=str(self.stub), STUB_LOG=str(self.log), STUB_MODE=mode)
        return subprocess.run([sys.executable, str(SCRIPT), str(self.repo), "HEAD", "--out", str(self.out), *extra],
                              capture_output=True, text=True, env=env)

    def test_report_is_written_and_the_model_gets_only_read_tools(self):
        r = self.run_review()
        self.assertEqual(r.returncode, 0, r.stderr)
        report = Path(r.stdout.strip().splitlines()[-1])
        self.assertIn("finding", report.read_text())
        self.assertIn("claude-haiku-5-5", report.read_text())
        seen = json.loads(self.log.read_text())
        argv = seen["argv"]
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Grep,Glob")
        self.assertEqual(argv[argv.index("--model") + 1], "claude-haiku-5-5")
        self.assertEqual(argv[argv.index("--effort") + 1], "max")
        self.assertIn("--no-session-persistence", argv)
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "")   # no settings file from the reviewed tree
        self.assertNotIn("--settings", argv)   # no settings at all
        self.assertIn("--strict-mcp-config", argv)
        self.assertTrue(seen["patch"])
        self.assertNotEqual(Path(seen["cwd"]).resolve(), self.repo.resolve())   # the throwaway copy, never the real repo

    def test_the_prompt_carries_the_test_question(self):
        self.assertEqual(self.run_review().returncode, 0)
        argv = json.loads(self.log.read_text())["argv"]
        self.assertIn(RC.TEST_QUESTION, argv[argv.index("-p") + 1])

    def test_effort_and_model_can_be_chosen(self):
        self.assertEqual(self.run_review("ok", "--model", "claude-sonnet-5-5", "--effort", "high").returncode, 0)
        argv = json.loads(self.log.read_text())["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "claude-sonnet-5-5")
        self.assertEqual(argv[argv.index("--effort") + 1], "high")

    def test_usage_limit_exits_75_and_an_empty_answer_exits_1(self):
        self.assertEqual(self.run_review("limit").returncode, 75)
        self.assertEqual(self.run_review("empty").returncode, 1)

    def test_the_throwaway_copy_is_removed(self):
        self.run_review()
        self.assertEqual([p for p in self.out.iterdir() if p.name.endswith(".src")], [])


if __name__ == "__main__":
    unittest.main()
