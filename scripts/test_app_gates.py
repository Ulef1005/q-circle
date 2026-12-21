#!/usr/bin/env python3
"""Offline q-circle standard fixtures: python3 scripts/test_app_gates.py."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import repolib as R

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("repo_status", HERE / "repo-status.py")
status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(status)


class AppGates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "demo"
        self.repo.mkdir()
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "REPO_REGISTRY": str(self.root / "registry.toml"),
                    "Q_CIRCLE_WORKSPACE": str(self.root),
                    "Q_CIRCLE_WORKTREES": str(self.root / "_worktrees")}
        self.git("init", "-q", "-b", "main")
        self.write("scripts/check.sh", "#!/bin/sh\nexit 0\n")
        self.write("CHANGELOG.md", "Initial version\n")
        self.commit()
        self.registry()

    def git(self, *args):
        p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                            "-c", "core.hooksPath=/dev/null", *args], cwd=self.repo,
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def write(self, path, content):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content if isinstance(content, bytes) else content.encode())

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "fixture")

    def registry(self, kind='kind = "app"', checks="scripts/check.sh", extra=""):
        (self.root / "registry.toml").write_text(
            f'[[managed]]\nname = "demo"\npath = "{self.repo}"\n'
            f'integration = "main"\nchecks = "{checks}"\n{kind}\n{extra}\n')

    def findings(self):
        p = subprocess.run([sys.executable, HERE / "repo-status.py", "--json"],
                           env=self.env, capture_output=True, text=True)
        self.assertIn(p.returncode, (0, 1), p.stderr)
        findings = json.loads(p.stdout)
        self.assertEqual(p.returncode, int(any(f["level"] == "block" for f in findings)))
        return [f for f in findings if f["item"].startswith("app-")]

    def failure(self, item):
        findings = self.findings()
        self.assertEqual(len(findings), 1, findings)
        self.assertEqual((findings[0]["repo"], findings[0]["item"], findings[0]["level"]),
                         ("demo", item, "block"))

    def test_passing_app(self):
        self.assertEqual(self.findings(), [])

    def test_wrong_checks(self):
        self.registry(checks="true")
        self.failure("app-checks")

    def test_checks_with_environment_prefix(self):
        self.registry(checks="PRIVATE_PATTERNS_FILE=$HOME/x/patterns.txt scripts/check.sh")
        self.assertEqual(self.findings(), [])

    def test_checks_with_command_prefix(self):
        self.registry(checks="true && scripts/check.sh")
        self.failure("app-checks")

    def test_missing_check_script(self):
        self.git("rm", "scripts/check.sh")
        self.commit()
        self.failure("app-checks")

    def test_missing_changelog(self):
        self.git("rm", "CHANGELOG.md")
        self.commit()
        self.failure("app-changelog")

    def test_text_placeholder(self):
        self.write("README.md", "__APP_NAME__\n")
        self.commit()
        self.failure("app-placeholder")
        self.assertIn("README.md: __APP_NAME__", self.findings()[0]["detail"])

    def test_binary_placeholders(self):
        self.write("nul.bin", b"__APP_NAME__\0")
        self.commit()
        self.assertEqual(self.findings(), [])

    def test_placeholder_in_text_that_is_not_utf8(self):
        self.write("latin1.txt", b"__APP_NAME__\xff")
        self.commit()
        self.failure("app-placeholder")

    def test_build_tokens_are_not_placeholders(self):
        self.write("sw.js", "const V = '__ASSET_VERSION__'; /*#__PURE__*/ f()\n")
        self.commit()
        self.assertEqual(self.findings(), [])

    def test_python_dunders(self):
        self.write("demo.py", "def __init__(self): pass\n")
        self.commit()
        self.assertEqual(self.findings(), [])

    def test_integration_tip_not_working_tree(self):
        self.write("README.md", "__APP_NAME__\n")
        self.commit()
        self.write("README.md", "clean working tree content\n")
        self.failure("app-placeholder")

    def test_uncommitted_files_do_not_satisfy_gates(self):
        self.git("rm", "CHANGELOG.md")
        self.commit()
        self.write("CHANGELOG.md", "not tracked\n")
        self.failure("app-changelog")

    def test_integration_tip_not_head(self):
        self.git("checkout", "-q", "--detach")
        self.write("README.md", "__APP_NAME__\n")
        self.git("rm", "CHANGELOG.md", "scripts/check.sh")
        self.commit()
        self.assertEqual(self.findings(), [])

    def test_non_app(self):
        self.registry(kind="", checks="true")
        self.git("rm", "CHANGELOG.md", "scripts/check.sh")
        self.write("README.md", "__APP_NAME__\n")
        self.commit()
        self.assertEqual(self.findings(), [])

    def test_unknown_kind(self):
        self.registry(kind='kind = "service"')
        with patch.object(R, "REGISTRY", self.root / "registry.toml"):
            with self.assertRaisesRegex(R.Fail, "unknown kind"):
                R.load_registry()


if __name__ == "__main__":
    unittest.main()
