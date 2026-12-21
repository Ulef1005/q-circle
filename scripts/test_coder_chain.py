#!/usr/bin/env python3
"""Tests for coder-chain.py: python3 scripts/test_coder_chain.py

A stub `opencode` (via $OPENCODE_BIN) answers from a file, so no network and no model is involved."""
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ["MODEL_CHAINS"] = str(Path(__file__).with_name("fixtures") / "model-chains-test.toml")
SCRIPT = Path(__file__).with_name("coder-chain.py")
FENCE = "`" * 3
FIRST, SECOND, ROUTED = "openrouter/tencent/hy4", "openrouter/amazon/nova", "openrouter/tencent/hy4-flash"
LIMIT_EVENT = {"type": "error", "error": {"type": "x", "message": "429 quota exhausted"}}


def say(text):
    return [{"type": "text", "part": {"text": text}}]


GOOD = """diff --git a/pkg/calc.py b/pkg/calc.py
--- a/pkg/calc.py
+++ b/pkg/calc.py
@@ -1,2 +1,5 @@
 def add(a, b):
     return a + b
+
+def sub(a, b):
+    return a - b
"""


class AgentModel(unittest.TestCase):
    def test_prints_the_coder_agent_model(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "--agent-model"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "haiku"), r.stderr)

    def test_done_file_is_written_on_a_refused_run_and_replaces_an_old_one(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out"; out.mkdir()
            (out / "DONE").write_text('{"exit": 0, "patch": "old"}\n')
            brief = Path(d) / "brief.md"; brief.write_text("x")
            r = subprocess.run([sys.executable, str(SCRIPT), d, "--brief", str(brief), "--files", "no-such-file.py",
                                "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stderr)
            data = json.loads((out / "DONE").read_text())
            self.assertEqual(data, {"exit": 2, "patch": None, "answered_by": None, "family": None, "failed_steps": []})
            self.assertEqual(list(out.glob(".DONE.*")), [])

    def test_a_cut_prompt_is_named_not_reported_as_no_diff_block(self):
        spec = importlib.util.spec_from_file_location("coder_chain_t", SCRIPT)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        with self.assertRaises(mod.Fail) as cm:
            mod.diff_attempt(None, None, "I read <truncated 70883 bytes> and cannot answer", [], [])
        self.assertIn("cut the prompt", str(cm.exception))
        self.assertIn("70883", str(cm.exception))
        with self.assertRaises(mod.Fail) as cm:   # a runner that returned no text at all
            mod.diff_attempt(None, None, None, [], [])
        self.assertIn("no diff block", str(cm.exception))

    def test_docstring_tells_a_caller_how_to_get_past_the_foreground_limit(self):
        text = SCRIPT.read_text()
        self.assertIn("run_in_background: true", text)
        self.assertIn("--wait OUT", text)
        self.assertIn("<out>/DONE", text)

    def test_empty_path_and_wrong_version_are_errors(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import importlib.util
        spec = importlib.util.spec_from_file_location("coder_chain_mod", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with self.assertRaisesRegex(mod.mc.ConfigError, "empty chain file path"):
            mod.agent_model("")
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
            f.write("[coder_agent]\nmodel = \"sonnet\"\n")
        try:
            for version in ("99", "true", "1.0"):
                Path(f.name).write_text(f"version = {version}\n[coder_agent]\nmodel = \"sonnet\"\n")
                with self.assertRaisesRegex(mod.mc.ConfigError, "version"):
                    mod.agent_model(f.name)
        finally:
            os.unlink(f.name)

    def test_shipped_chain_file_names_a_valid_model(self):
        shipped = Path(__file__).with_name("model-chains.toml")
        r = subprocess.run([sys.executable, str(SCRIPT), "--agent-model"], capture_output=True, text=True,
                           env={**os.environ, "MODEL_CHAINS": str(shipped)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(r.stdout.strip(), ("sonnet", "opus", "haiku", "fable"))

    def test_answers_even_when_the_draft_chain_is_broken(self):
        base = Path(os.environ["MODEL_CHAINS"]).read_text()
        broken = re.sub(r'runner = "opencode"', 'runner = "nonesuch"', base)
        self.assertNotEqual(broken, base, "the fixture has no opencode step to break")
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
            f.write(broken)
        try:
            r = subprocess.run([sys.executable, str(SCRIPT), "--agent-model"], capture_output=True, text=True,
                               env={**os.environ, "MODEL_CHAINS": f.name})
        finally:
            os.unlink(f.name)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "haiku"), r.stderr)

    def test_missing_or_unknown_model_is_an_error(self):
        text = Path(os.environ["MODEL_CHAINS"]).read_text()
        self.assertIn("\n[coder_agent]", text, "the fixture has no [coder_agent] table")
        head = text.split("\n[coder_agent]")[0]
        for body in ("", "\n[coder_agent]\nmodel = \"gpt\"\n", "\n[[coder_agent]]\nmodel = \"sonnet\"\n",
                     "\ncoder_agent = \"sonnet\"\n"):
            with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
                f.write((head + body) if not body.startswith("\ncoder_agent =") else (body.strip() + "\n" + head))
            try:
                r = subprocess.run([sys.executable, str(SCRIPT), "--agent-model"], capture_output=True, text=True,
                                   env={**os.environ, "MODEL_CHAINS": f.name})
            finally:
                os.unlink(f.name)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("[coder_agent]", r.stderr)
            self.assertNotIn("Traceback", r.stderr)


def load_script(name="hd"):
    import importlib.util
    sys.path.insert(0, str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Draft(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        (self.repo / "pkg").mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        (self.repo / "pkg" / "calc.py").write_text("def add(a, b):\n    return a + b\n")
        (self.repo / "other.py").write_text("x = 1\n")
        (self.repo / ".env").write_text("TOKEN=abc\n")
        (self.tmp / "brief.txt").write_text("Add sub().\n")
        self.out = self.tmp / "out"
        self.opencode_bin = None

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def opencode(self, lines, rc=0, stderr=""):
        """A stub opencode that answers with the same JSON events on every call and records argv and cwd."""
        (self.tmp / "oc.out").write_text("".join(json.dumps(x) + "\n" for x in lines))
        s = self.tmp / "opencode"
        s.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{self.tmp}/oc.argv"\npwd >> "{self.tmp}/oc.cwd"\n'
                     f'cat "{self.tmp}/oc.out"; echo "{stderr}" >&2; exit {rc}\n')
        s.chmod(s.stat().st_mode | stat.S_IXUSR)
        self.opencode_bin = str(s)

    def opencode_seq(self, answers):
        """A stub opencode whose n-th call gives answers[n] = (events, rc); the last answer repeats."""
        (self.tmp / "answers.json").write_text(json.dumps(answers))
        s = self.tmp / "opencode"
        s.write_text("#!/usr/bin/env python3\nimport json, os, sys\n"
                     f"d = {str(self.tmp)!r}\n"
                     "open(d + '/oc.argv', 'a').write(chr(10).join(sys.argv[1:]) + chr(10))\n"
                     "n = int(open(d + '/n').read()) if os.path.exists(d + '/n') else 0\n"
                     "open(d + '/n', 'w').write(str(n + 1))\n"
                     "events, rc = json.load(open(d + '/answers.json'))[min(n, len(json.load(open(d + '/answers.json'))) - 1)]\n"
                     "[print(json.dumps(e)) for e in events]\n"
                     "sys.exit(rc)\n")
        s.chmod(0o755)
        self.opencode_bin = str(s)

    def run_draft(self, *extra, files=("pkg/calc.py",)):
        env = dict(os.environ, MODEL_CHAINS=str(Path(__file__).with_name("fixtures") / "model-chains-test.toml"),
                   OPENCODE_BIN=self.opencode_bin or str(self.tmp / "no-opencode"), OPENROUTER_API_KEY="fake-fake-fake-fake-fake",
                   CLAUDE_BIN=str(self.tmp / "no-claude"))
        args = ["--brief", str(self.tmp / "brief.txt"), "--out", str(self.out)]
        if files:
            args += ["--files", *files]
        if "--engine" not in extra:
            args += ["--engine", "opencode"]
        return subprocess.run([sys.executable, str(SCRIPT), str(self.repo), *args, *extra], capture_output=True,
                              text=True, env=env)

    def patches(self):
        return sorted(self.out.glob("*.patch")) if self.out.exists() else []

    def answer_diff(self, diff):
        self.opencode(say(f"{FENCE}diff\n{diff}{FENCE}"))

    def test_fenced_diff_with_wrong_counts_is_repaired_and_normalised(self):
        wrong = GOOD.replace("@@ -1,2 +1,5 @@", "@@ -1,2 +1,9 @@")  # the model miscounted the new side
        self.opencode(say(f"Here:\n{FENCE}diff\n{wrong}{FENCE}\n"))
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.patches()[0].read_text()
        self.assertIn("@@ -1,2 +1,5 @@", text)  # regenerated from the applied copy: right counts
        self.assertIn("+def sub(a, b):", text)
        self.assertEqual((self.repo / "pkg" / "calc.py").read_text(), "def add(a, b):\n    return a + b\n")  # repo untouched
        self.assertIn("recount", next(self.out.glob("*.md")).read_text())

    def numbered_file(self):
        body = "".join(f"v{i} = {i}\n" for i in range(1, 31))
        (self.repo / "pkg" / "calc.py").write_text(body)
        return body

    def test_a_hand_written_hunk_with_wrong_counts_and_no_trailing_context_applies_by_text(self):
        # a hand-written hunk: counts off by one and the hunk ends on a changed line, so
        # git apply refuses it even with --recount; the old text occurs once, so it applies by text
        body = self.numbered_file()
        bad = ("diff --git a/pkg/calc.py b/pkg/calc.py\n--- a/pkg/calc.py\n+++ b/pkg/calc.py\n@@ -10,9 +10,4 @@\n"
               " v10 = 10\n v11 = 11\n-v12 = 12\n+v12 = 120\n+v12b = 121\n")
        self.answer_diff(bad)
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.patches()[0].read_text()
        self.assertIn("+v12 = 120", text)
        self.assertIn("-v12 = 12\n", text)
        self.assertIn("+v12b = 121\n", text)
        self.assertIn(" v13 = 13\n", text)   # git's own diff of the result: the line after the change is untouched
        self.assertIn("matching the hunks' text", next(self.out.glob("*.md")).read_text())
        self.assertEqual((self.repo / "pkg" / "calc.py").read_text(), body)

    def test_text_that_occurs_twice_is_not_applied_by_text(self):
        (self.repo / "pkg" / "calc.py").write_text("a = 1\nb = 2\nx = 0\na = 1\nb = 2\nx = 0\nend = 9\n")
        bad = ("diff --git a/pkg/calc.py b/pkg/calc.py\n--- a/pkg/calc.py\n+++ b/pkg/calc.py\n@@ -1,9 +1,9 @@\n"
               " a = 1\n-b = 2\n+b = 3\n")
        self.answer_diff(bad)
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not apply", r.stderr)

    def test_text_apply_unit_cases(self):
        spec = importlib.util.spec_from_file_location("cc_text_apply", SCRIPT)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        sec = lambda h, body: "diff --git a/f b/f\n--- a/f\n+++ b/f\n" + h + "\n" + body
        # a short old line that also ends a longer line still matches the one real line
        self.assertEqual(m.content_apply(sec("@@ -1,9 +1,9 @@", "-a = 1\n+a = 2\n"), "ba = 1\na = 1\n"), "ba = 1\na = 2\n")
        # a malformed header, and a no-newline marker, are left to git
        self.assertIsNone(m.content_apply(sec("@@ nonsense", "-a = 1\n+a = 2\n"), "a = 1\n"))
        self.assertIsNone(m.content_apply(sec("@@ -1 +1 @@", "-a = 1\n+a = 2\n\\ No newline at end of file\n"), "a = 1\n"))
        self.assertIsNone(m.content_apply(sec("@@ -1 +1 @@junk", "-a = 1\n+a = 2\n"), "a = 1\n"))
        self.assertEqual(m.content_apply(sec("@@ -1 +1 @@ def f():", "-a = 1\n+a = 2\n"), "a = 1\n"), "a = 2\n")
        self.assertIsNone(m.eof_additions(sec("@@ -1 +1,2 @@", " a\n+b\n\\ No newline at end of file\n"), "a\n", "f"))
        # headers that name another file never reach the text apply
        self.assertFalse(m.plain_section("diff --git a/f b/f\n--- a/g\n+++ b/g\n@@ -1 +1 @@\n-a\n+b\n", "f"))
        self.assertTrue(m.plain_section("diff --git a/f b/f\nindex 1..2 100644\n--- a/f\n+++ b/f\n@@ -1 +1 @@\n-a\n+b\n", "f"))

    def test_wrong_start_line_and_counts_are_repaired(self):
        # a model that numbers hunks from the snippet it was shown (@@ -1,13 +1,13 @@ for code at line 160)
        for header in ("@@ -160,2 +160,5 @@", "@@ -1,13 +1,13 @@", "@@ -90,9 +90,1 @@"):
            bad = GOOD.replace("@@ -1,2 +1,5 @@", header)
            for old in self.out.glob("*") if self.out.exists() else []:
                old.unlink()
            self.answer_diff(bad)
            r = self.run_draft()
            self.assertEqual(r.returncode, 0, (header, r.stderr))
            self.assertIn("@@ -1,2 +1,5 @@", self.patches()[0].read_text())

    def test_the_prompt_names_the_files_and_the_run_happens_in_its_own_dir(self):
        self.answer_diff(GOOD)
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        argv = (self.tmp / "oc.argv").read_text()
        self.assertIn("EDITABLE pkg/calc.py", argv)
        self.assertIn("--agent\ndrafter", argv)
        self.assertNotIn("TOKEN=abc", argv)
        self.assertNotIn("fake-fake", argv)   # the key goes in the environment, never on the command line
        self.assertTrue((self.tmp / "oc.cwd").read_text().strip().endswith("/run"))

    def test_secret_files_and_bad_paths_are_refused_before_a_model_runs(self):
        self.opencode(say("x"))
        for files in ([".env"], ["../x"], ["/etc/passwd"], ["missing.py"]):
            r = self.run_draft(files=files)
            self.assertEqual(r.returncode, 2, files)
            self.assertIn("refused", r.stderr)
        self.assertFalse((self.tmp / "oc.argv").exists())  # opencode never started

    def test_new_file_must_not_exist_and_no_files_is_usage_error(self):
        self.opencode(say("x"))
        self.assertEqual(self.run_draft("--new", "other.py").returncode, 2)
        self.assertEqual(self.run_draft(files=()).returncode, 2)

    def test_diff_outside_the_allowed_files_is_rejected(self):
        self.answer_diff(GOOD.replace("pkg/calc.py", "other.py"))
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertIn("not allowed", r.stderr)
        self.assertEqual(self.patches(), [])

    def test_rename_binary_and_mode_changes_are_rejected(self):
        for extra in ("rename from pkg/calc.py\nrename to pkg/c.py\n", "old mode 100644\nnew mode 100755\n",
                      "GIT binary patch\nliteral 0\n"):
            self.answer_diff(GOOD.replace("--- a/", extra + "--- a/", 1))
            r = self.run_draft()
            self.assertEqual(r.returncode, 1, extra)
            self.assertEqual(self.patches(), [], extra)

    def test_applied_result_is_judged_not_the_headers(self):
        # a section without a `diff --git` header, a deletion, a symlink, a context edit
        ctx = "diff --git a/other.py b/other.py\n--- a/other.py\n+++ b/other.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
        bare = "--- a/other.py\n+++ b/other.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
        delete = ("diff --git a/pkg/calc.py b/pkg/calc.py\ndeleted file mode 100644\n--- a/pkg/calc.py\n+++ /dev/null\n"
                  "@@ -1,2 +0,0 @@\n-def add(a, b):\n-    return a + b\n")
        link = "diff --git a/ln b/ln\nnew file mode 120000\n--- /dev/null\n+++ b/ln\n@@ -0,0 +1 @@\n+/etc/passwd\n"
        mismatched = GOOD.replace("diff --git a/pkg/calc.py b/pkg/calc.py\n--- a/pkg/calc.py\n+++ b/pkg/calc.py",
                                  "diff --git a/pkg/calc.py b/pkg/calc.py\n--- a/other.py\n+++ b/other.py")
        for name, body, extra in (("context edit", GOOD + ctx, ["--context", "other.py"]),
                                  ("bare section", GOOD + bare, ["--context", "other.py"]),
                                  ("deletion", delete, []), ("symlink", GOOD + link, ["--new", "ln"]),
                                  ("mismatched names", mismatched, ["--context", "other.py"])):
            self.out.exists() and [f.unlink() for f in self.out.glob("*")]
            self.answer_diff(body)
            r = self.run_draft(*extra)
            self.assertEqual(r.returncode, 1, (name, r.stderr))
            self.assertEqual(self.patches(), [], name)

    def test_crlf_files_keep_their_line_endings(self):
        (self.repo / "pkg" / "calc.py").write_bytes(b"def add(a, b):\r\n    return a + b\r\n")
        self.answer_diff(GOOD.replace("\n", "\r\n"))
        r = self.run_draft()
        patches = self.patches()
        if r.returncode == 0:  # applies: the context lines keep their CR
            self.assertIn(b"\r\n", patches[0].read_bytes())
        else:  # fails in the drafter, never later in the session
            self.assertEqual(patches, [])

    def test_symlinked_dirs_git_internals_and_odd_names(self):
        outside = self.tmp / "outside"; outside.mkdir(); (outside / "f.py").write_text("y = 2\n")
        (self.repo / "link").symlink_to(outside)
        (self.repo / "tokenizer.py").write_text("t = 1\n")
        self.opencode(say("x"))
        for files in (["link/f.py"], [".git/config"]):
            self.assertEqual(self.run_draft(files=files).returncode, 2, files)
        self.opencode(say("no diff here"))
        r = self.run_draft(files=["tokenizer.py"])
        self.assertEqual(r.returncode, 1)  # accepted as an input (not a secret name), then no diff in the answer

    def test_falls_back_to_the_next_step_when_the_first_is_out_of_usage(self):
        self.opencode_seq([([LIMIT_EVENT], 1), (say(f"{FENCE}diff\n{GOOD}{FENCE}"), 0)])
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("trying the next engine", r.stderr)
        argv = (self.tmp / "oc.argv").read_text()
        self.assertIn("--title\ncoder-chain draft\n", argv)  # no second model is asked to name the session
        self.assertIn(FIRST, argv)
        self.assertIn(SECOND, argv)
        self.assertIn("Second draft model", next(self.out.glob("*.md")).read_text())
        self.assertIn("author family: amazon", r.stderr)

    def test_every_step_out_of_usage_exits_75(self):
        self.opencode([LIMIT_EVENT], rc=1)
        r = self.run_draft()
        self.assertEqual(r.returncode, 75, r.stderr)
        argv = (self.tmp / "oc.argv").read_text()
        self.assertIn(FIRST, argv)
        self.assertIn(SECOND, argv)

    def test_another_failure_moves_on_too(self):
        self.opencode_seq([(say(""), 0), (say(f"{FENCE}diff\n{GOOD}{FENCE}"), 0)])
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(SECOND, (self.tmp / "oc.argv").read_text())
        self.assertIn("Steps tried before:", next(self.out.glob("*.md")).read_text())

    def test_engine_claude_skips_the_opencode_steps(self):
        self.opencode(say("should not run"))
        r = self.run_draft("--engine", "claude")
        self.assertEqual(r.returncode, 2, r.stderr)   # the stub claude does not exist: a clean error
        self.assertFalse((self.tmp / "oc.argv").exists())
        self.assertNotIn("Traceback", r.stderr)

    def test_an_engine_with_no_step_is_a_usage_error_not_a_quota_stop(self):
        self.opencode(say("should not run"))
        r = self.run_draft("--engine", "opencode", "--model", ROUTED)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("has runner opencode", r.stderr)
        self.assertNotIn("quota", r.stderr)

    def test_the_chain_order_is_the_files_order(self):
        hd = load_script()
        self.assertEqual([m for _, m, _ in hd.CHAIN], [FIRST, SECOND, ROUTED])
        self.assertEqual(hd.DEFAULT_MODEL, FIRST)

    def test_default_runs_the_first_step_first(self):
        self.answer_diff(GOOD)
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(FIRST, (self.tmp / "oc.argv").read_text())
        self.assertNotIn(SECOND, (self.tmp / "oc.argv").read_text())
        self.assertIn("author family: tencent", r.stderr)
        self.assertIn("--author tencent", r.stderr)

    def test_model_names_the_step_where_the_chain_starts(self):
        self.answer_diff(GOOD)
        r = self.run_draft("--model", SECOND)
        self.assertEqual(r.returncode, 0, r.stderr)
        argv = (self.tmp / "oc.argv").read_text()
        self.assertIn(SECOND, argv)
        self.assertNotIn(FIRST + "\n", argv)
        self.assertIn("author family: amazon", r.stderr)

    def test_a_model_outside_the_chain_runs_alone_and_never_falls_back(self):
        self.opencode([LIMIT_EVENT], rc=1)
        r = self.run_draft("--model", "openrouter/google/made-up")
        self.assertEqual(r.returncode, 75)
        argv = (self.tmp / "oc.argv").read_text()
        self.assertIn("openrouter/google/made-up", argv)
        self.assertNotIn(SECOND, argv)

    def test_a_chain_model_with_another_effort_keeps_its_steps_family(self):
        hd = load_script()
        hd.CHAIN = [("claude", "openrouter/@preset/my-preset", "amazon"), ("claude", "openrouter/x/y#high", "tencent")]
        self.assertEqual(hd.build_engines("openrouter/@preset/my-preset#high", "auto")[0][2], "amazon")
        self.assertEqual(hd.build_engines("openrouter/x/y#low", "auto")[0][2], "tencent")
        self.assertEqual(hd.build_engines("openrouter/anthropic/z", "auto")[0][2], "claude")   # outside the chain: from the vendor

    def test_an_unknown_family_gives_no_author_option(self):
        self.answer_diff(GOOD)
        r = self.run_draft("--model", "openrouter/someone/else")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("author family: unknown", r.stderr)
        self.assertNotIn("--author", r.stderr)

    def test_opencode_tool_calls_are_reported_and_the_run_dir_holds_only_the_agent(self):
        self.opencode([{"type": "tool_use", "part": {"tool": "write"}}])
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertTrue((self.tmp / "oc.cwd").read_text().strip().endswith("/run"))

    def test_new_file_written_with_an_a_path_is_repaired(self):
        new = ("diff --git a/pkg/__init__.py b/pkg/__init__.py\nnew file mode 100644\n--- a/pkg/__init__.py\n"
               "+++ b/pkg/__init__.py\n@@ -0,0 +1 @@\n+\"\"\"Pkg.\"\"\"\n")
        self.answer_diff(GOOD + new)
        r = self.run_draft("--new", "pkg/__init__.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("new file mode", self.patches()[0].read_text())

    def test_missing_opencode_is_a_clean_error(self):
        r = self.run_draft()
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_a_diff_with_wrong_context_that_appends_at_the_end_is_appended(self):
        # the model mangled a very long line it used as context; the section only adds at the end
        bad = GOOD.replace(" def add(a, b):\n     return a + b\n", " def nope():\n     pass\n")
        self.answer_diff(bad)
        r = self.run_draft()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("+def sub(a, b):", self.patches()[0].read_text())
        self.assertIn("Appended at the end", next(self.out.glob("*.md")).read_text())
        self.assertEqual((self.repo / "pkg" / "calc.py").read_text(), "def add(a, b):\n    return a + b\n")

    def test_wrong_context_in_the_middle_is_still_rejected(self):
        (self.repo / "pkg" / "calc.py").write_text("def add(a, b):\n    return a + b\n\nTAIL = 1\n")
        self.answer_diff(GOOD.replace(" def add(a, b):\n     return a + b\n", " def nope():\n     pass\n"))
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not apply", r.stderr)

    def test_a_deleting_diff_with_wrong_context_is_rejected(self):
        self.answer_diff(GOOD.replace(" def add(a, b):\n     return a + b\n", " def nope():\n-    pass\n"))
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not apply", r.stderr)

    def test_an_absolute_context_path_says_how_to_fix_it(self):
        self.opencode(say("x"))
        r = self.run_draft("--context", str(self.tmp / "brief.txt"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("relative to the repo", r.stderr)

    def test_a_diff_that_does_not_apply_is_rejected(self):
        # header numbers that lie (count 33 for one context line) must not pass as "ends at EOF"
        (self.repo / "pkg" / "calc.py").write_text("".join(f"l{i} = {i}\n" for i in range(1, 41)))
        bad = ("diff --git a/pkg/calc.py b/pkg/calc.py\n--- a/pkg/calc.py\n+++ b/pkg/calc.py\n@@ -8,33 +8,36 @@\n"
               " nope = 10\n+def sub(a, b):\n+    return a - b\n")
        self.answer_diff(bad)
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertIn("does not apply", r.stderr)

    def test_an_lf_diff_against_a_crlf_file_is_not_appended(self):
        (self.repo / "pkg" / "calc.py").write_bytes(b"def add(a, b):\r\n    return a + b\r\n")
        self.answer_diff(GOOD.replace(" def add(a, b):\n     return a + b\n", " def nope():\n     pass\n"))
        r = self.run_draft()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.patches(), [])

    def test_one_section_applies_and_another_is_appended(self):
        ok = "diff --git a/other.py b/other.py\n--- a/other.py\n+++ b/other.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
        bad = GOOD.replace(" def add(a, b):\n     return a + b\n", " def nope():\n     pass\n")
        self.answer_diff(bad + ok)
        r = self.run_draft(files=["pkg/calc.py", "other.py"])
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.patches()[0].read_text()
        self.assertIn("+x = 2", text)
        self.assertIn("+def sub(a, b):", text)
        self.assertNotIn("recount", next(self.out.glob("*.md")).read_text())

    def test_new_file_is_created_in_the_patch(self):
        new = ("diff --git a/pkg/__init__.py b/pkg/__init__.py\nnew file mode 100644\n--- /dev/null\n"
               "+++ b/pkg/__init__.py\n@@ -0,0 +1 @@\n+\"\"\"Pkg.\"\"\"\n")
        self.answer_diff(GOOD + new)
        r = self.run_draft("--new", "pkg/__init__.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("new file mode", self.patches()[0].read_text())

    def test_empty_answer_and_plan_only_answers_fail(self):
        for text in ("", "I created a plan in implementation_plan.md"):
            self.opencode(say(text))
            r = self.run_draft()
            self.assertEqual(r.returncode, 1)
            self.assertEqual(self.patches(), [])

    def test_workdir_is_deleted_afterwards(self):
        self.answer_diff(GOOD)
        self.run_draft()
        self.assertEqual([p for p in self.out.iterdir() if p.name.endswith(".src")], [])


class KeyedDraft(unittest.TestCase):
    """run_opencode with a step key: a fake opencode, no network; the key comes from a stubbed key_env."""

    def run_with(self, fake_body, key_env, extra_file=None):
        import importlib.util
        from unittest import mock
        spec = importlib.util.spec_from_file_location("coder_chain_keyed", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "opencode"
            fake.write_text("#!/usr/bin/env python3\nimport json, os\n" + fake_body)
            fake.chmod(0o755)
            run_dir = Path(d) / "run"
            run_dir.mkdir()
            if extra_file:
                (run_dir / extra_file).write_text("{}")
            with mock.patch.dict(os.environ, {"OPENCODE_BIN": str(fake)}), mock.patch.object(mod.mc, "key_env", key_env):
                return mod.run_opencode("p", "openrouter/a/b", run_dir, 1)

    SAY = "print(json.dumps({'type': 'text', 'part': {'text': TEXT}}))\n"

    def test_the_key_reaches_the_run(self):
        r = self.run_with("TEXT = str(len(os.environ['OPENROUTER_API_KEY']))\n" + self.SAY,
                          lambda c, m, **k: {"OPENROUTER_API_KEY": "sk-or-test-123"})
        self.assertEqual((r["kind"], r["text"]), ("ok", "14"))

    def test_a_printed_key_is_refused_and_nothing_is_kept(self):
        for body in ("TEXT = os.environ['OPENROUTER_API_KEY']\n" + self.SAY,
                     "import sys\nsys.stderr.write(os.environ['OPENROUTER_API_KEY'])\nTEXT = 'x'\n" + self.SAY):
            r = self.run_with(body, lambda c, m, **k: {"OPENROUTER_API_KEY": "sk-or-test-123"})
            self.assertEqual(r["kind"], "refused")
            self.assertIn("rotate", r["summary"])
            self.assertNotIn("sk-or-test", json.dumps(r))

    def test_an_unreadable_key_or_a_project_config_is_refused_not_missing(self):
        def unreadable(c, m, **k):
            raise sys.modules["model_chain"].SecretError("cannot read env:SOME_KEY")
        r = self.run_with("TEXT = 'x'\n" + self.SAY, unreadable)
        self.assertEqual(r["kind"], "refused")
        r = self.run_with("TEXT = 'x'\n" + self.SAY, lambda c, m, **k: {"OPENROUTER_API_KEY": "k"}, extra_file="opencode.json")
        self.assertEqual(r["kind"], "refused")
        self.assertIn("opencode.json", r["summary"])



class WaitTest(unittest.TestCase):
    def wait(self, out, seconds="0"):
        return subprocess.run([sys.executable, str(SCRIPT), "--wait", str(out), "--for", seconds], capture_output=True, text=True, timeout=60)

    def test_wait_answers_the_runs_exit_and_its_done_line(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "DONE").write_text('{"exit": 4, "patch": null}\n')
            r = self.wait(d)
            self.assertEqual((r.returncode, json.loads(r.stdout)["exit"]), (4, 4))

    def test_wait_answers_10_while_the_run_has_not_ended_or_the_file_is_half_written(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.wait(d).returncode, 10)
            (Path(d) / "DONE").write_text('{"exit"')
            r = self.wait(d, "1")
            self.assertEqual(r.returncode, 10)
            self.assertIn("still running", r.stdout)

    def test_wait_refuses_a_nan_timeout_and_survives_an_endless_number(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.wait(d, "nan").returncode, 2)
            (Path(d) / "DONE").write_text('{"exit": 1e999}')
            self.assertEqual(self.wait(d).returncode, 10)

    def test_wait_keeps_waiting_until_done_appears_even_with_a_broken_chain_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "DONE").write_text("null")
            p = subprocess.Popen([sys.executable, str(SCRIPT), "--wait", d, "--for", "30"], stdout=subprocess.PIPE,
                                 text=True, env={**os.environ, "MODEL_CHAINS": str(Path(d) / "gone.toml")})
            time.sleep(1)
            self.assertIsNone(p.poll())
            (Path(d) / "DONE").write_text('{"exit": 0}')
            p.communicate(timeout=30)
            self.assertEqual(p.returncode, 0)


def _load():
    import importlib.util
    sys.path.insert(0, str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location("coder_chain_edit", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CollectEdits(unittest.TestCase):
    """Edit mode's judge of what a model wrote."""

    def setUp(self):
        self.mod = _load()
        self.d = Path(tempfile.mkdtemp())
        self.texts = {"pkg/calc.py": "def add(a, b):\n    return a + b\n", "ctx.py": "C = 1\n"}
        self.mod.seed_run_dir(self.d, self.texts)
        (self.d / ".opencode" / "agents").mkdir(parents=True)
        (self.d / ".opencode" / "agents" / "drafter.md").write_text(self.mod.DRAFTER_EDIT_AGENT)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d, ignore_errors=True)

    def collect(self, key=(), shrink=False):
        has = lambda data: any(k.encode() in data for k in key)
        return self.mod.collect_edits(self.d, self.texts, ["pkg/calc.py"], ["pkg/new.py"], ["ctx.py"], has, shrink)

    def test_an_edit_and_a_new_file_are_taken(self):
        (self.d / "pkg/calc.py").write_text("def add(a, b):\n    return a + b\n\ndef sub(a, b):\n    return a - b\n")
        (self.d / "pkg/new.py").write_text("X = 2\n")
        changes, notes = self.collect()
        self.assertEqual(sorted(changes), ["pkg/calc.py", "pkg/new.py"])
        self.assertEqual(notes, [])

    def test_nothing_changed_is_empty(self):
        self.assertEqual(self.collect(), ({}, []))

    def test_each_escape_is_refused(self):
        cases = [
            lambda: (self.d / "other.py").write_text("y\n"),
            lambda: os.symlink("/etc/hosts", self.d / "pkg/link.py"),
            lambda: (self.d / "opencode.json").write_text("{}"),
            lambda: (self.d / ".opencode" / "x.json").write_text("{}"),
            lambda: (self.d / ".opencode" / "agents" / "drafter.md").write_text("allow all"),
            lambda: (self.d / "ctx.py").write_text("C = 2\n"),
            lambda: (self.d / "pkg/calc.py").write_bytes(b"\xff\xfe binary"),
        ]
        for i, make in enumerate(cases):
            self.setUp()
            make()
            with self.assertRaises(self.mod.Fail, msg=f"case {i}"):
                self.collect()

    def test_a_key_in_a_file_is_a_key_leak(self):
        (self.d / "pkg/calc.py").write_text("KEY = 'sk-or-test-123'\n")
        with self.assertRaises(self.mod.KeyLeak):
            self.collect(key=["sk-or-test-123"])

    def test_a_key_already_in_an_unchanged_file_is_no_leak(self):
        self.texts["ctx.py"] = "DUMMY = 'sk-or-test-123'\n"
        self.mod.seed_run_dir(self.d, self.texts)
        (self.d / ".opencode" / "agents").mkdir(parents=True)
        (self.d / ".opencode" / "agents" / "drafter.md").write_text(self.mod.DRAFTER_EDIT_AGENT)
        self.assertEqual(self.collect(key=["sk-or-test-123"]), ({}, []))

    def test_a_cut_off_rewrite_is_refused_unless_allowed(self):
        self.texts["pkg/calc.py"] = "".join(f"x{i} = {i}\n" for i in range(50))
        self.mod.seed_run_dir(self.d, self.texts)
        (self.d / ".opencode" / "agents").mkdir(parents=True)
        (self.d / ".opencode" / "agents" / "drafter.md").write_text(self.mod.DRAFTER_EDIT_AGENT)
        (self.d / "pkg/calc.py").write_text("x0 = 0\n# rest unchanged\n")
        with self.assertRaisesRegex(self.mod.Fail, "shrank"):
            self.collect()
        changes, _ = self.collect(shrink=True)
        self.assertIn("pkg/calc.py", changes)

    def test_a_deleted_editable_file_is_kept_with_a_note(self):
        (self.d / "pkg/calc.py").unlink()
        changes, notes = self.collect()
        self.assertEqual(changes, {})
        self.assertIn("deleted pkg/calc.py", notes[0])

    def test_crlf_survives_the_copy(self):
        self.texts["pkg/calc.py"] = "a = 1\r\nb = 2\r\n"
        self.mod.seed_run_dir(self.d, self.texts)
        self.assertEqual((self.d / "pkg/calc.py").read_bytes(), b"a = 1\r\nb = 2\r\n")



class EditModeEndToEnd(unittest.TestCase):
    """The chain with a fake opencode that edits the copies in its run directory."""

    setUp = Draft.setUp
    tearDown = Draft.tearDown
    run_draft = Draft.run_draft
    patches = Draft.patches

    def fake_opencode(self, action, text="done"):
        """`action`: python run in the run directory for each call; `calls` counts the calls."""
        (self.tmp / "action.py").write_text(action)
        s = self.tmp / "opencode"
        s.write_text("#!/usr/bin/env python3\nimport json, os, sys\n"
                     f"open({str(self.tmp / 'oc.argv')!r}, 'a').write(chr(10).join(sys.argv) + chr(10))\n"
                     f"n = len(open({str(self.tmp / 'oc.argv')!r}).read().split('--agent')) - 1\n"
                     f"exec(open({str(self.tmp / 'action.py')!r}).read())\n"
                     f"print(json.dumps({{'type': 'text', 'part': {{'text': {text!r}}}}}))\n")
        s.chmod(0o755)
        self.opencode_bin = str(s)

    def test_an_edit_becomes_the_patch(self):
        self.fake_opencode("open('pkg/calc.py', 'a').write('\\ndef sub(a, b):\\n    return a - b\\n')\n")
        r = self.run_draft("--engine", "opencode")
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.patches()[0].read_text()
        self.assertIn("+def sub(a, b):", text)
        self.assertIn("edit mode", next(self.out.glob("*.md")).read_text())
        self.assertNotIn("def sub", (self.repo / "pkg/calc.py").read_text())   # the source repo is untouched
        self.assertEqual([p for p in self.out.iterdir() if p.name.endswith(".src")], [])

    def test_a_step_that_changes_nothing_moves_on_to_the_next(self):
        # step 1 does nothing, step 2 edits
        self.fake_opencode("if n >= 2:\n    open('pkg/calc.py', 'a').write('Y = 3\\n')\n")
        r = self.run_draft("--engine", "opencode")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"{FIRST}: the model changed no file", next(self.out.glob("*.md")).read_text())
        self.assertIn("author family: amazon", r.stderr)

    def test_an_escape_moves_on_and_every_step_failing_is_exit_1(self):
        self.fake_opencode("open('stray.py', 'w').write('x\\n')\n")
        r = self.run_draft("--engine", "opencode")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("no step produced a usable patch", r.stderr)
        self.assertEqual(self.patches(), [])

    def test_a_diff_answer_without_edits_still_works(self):
        self.fake_opencode("pass\n", text=f"{FENCE}diff\n{GOOD}{FENCE}")
        r = self.run_draft("--engine", "opencode")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("+def sub(a, b):", self.patches()[0].read_text())

    def test_test_failure_retries_the_same_step_with_the_output(self):
        # first call writes a broken sub(), the retry (whose prompt holds the test output) a working one
        self.fake_opencode("good = 'IT FAILED THE TEST' in sys.argv[-1]\n"
                           "open('pkg/calc.py', 'a').write('\\ndef sub(a, b):\\n    return a ' + ('-' if good else '+') + ' b\\n')\n")
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", "--allow-empty"], cwd=self.repo, check=True)
        test = f"{sys.executable} -c \"import sys; sys.path.insert(0, 'pkg'); import calc; sys.exit(0 if calc.sub(3, 1) == 2 else 1)\""
        r = self.run_draft("--engine", "opencode", "--test", test)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = next(self.out.glob("*.md")).read_text()
        self.assertIn("passed after 1 retry", rep)
        self.assertIn("return a - b", self.patches()[0].read_text())
        wts = subprocess.run(["git", "worktree", "list"], cwd=self.repo, capture_output=True, text=True).stdout
        self.assertEqual(len(wts.strip().splitlines()), 1)   # the test worktree is gone

    def test_a_test_that_never_passes_writes_the_last_patch_with_exit_4(self):
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", "--allow-empty"], cwd=self.repo, check=True)
        r = self.run_draft("--engine", "opencode", "--test", "false", "--retries", "1")
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIn("FAILED", next(self.out.glob("*.md")).read_text())
        self.assertEqual(len(self.patches()), 1)

    def test_a_hanging_test_is_killed_with_its_children(self):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", "--allow-empty"], cwd=self.repo, check=True)
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        marker = self.tmp / "child-alive"
        test = f"sh -c 'sleep 90; touch {marker}' & sleep 90"
        r = self.run_draft("--engine", "opencode", "--test", test, "--retries", "0", "--test-limit", "0.05")
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIn("process group was killed", sorted(self.out.glob("*.log"))[0].read_text())
        out = subprocess.run(["pgrep", "-f", str(marker)], capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "")

    def test_a_staged_rename_is_mirrored_in_the_test_tree(self):
        (self.repo / "pkg" / "old.py").write_text("A = 1\n")
        subprocess.run(["git", "add", "pkg/old.py", "pkg/calc.py"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], cwd=self.repo, check=True)
        subprocess.run(["git", "mv", "pkg/old.py", "pkg/renamed.py"], cwd=self.repo, check=True)
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test", "test ! -e pkg/old.py && test -e pkg/renamed.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_link_replaced_by_a_file_is_not_written_through(self):
        target = self.repo / "target.txt"
        target.write_text("TARGET\n")
        os.symlink("target.txt", self.repo / "cfg")
        subprocess.run(["git", "add", "target.txt", "cfg", "pkg/calc.py"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], cwd=self.repo, check=True)
        (self.repo / "cfg").unlink(); (self.repo / "cfg").write_text("FILE\n")   # type change in the working tree
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test",
                           "test ! -L cfg && grep -q FILE cfg && grep -q TARGET target.txt")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_an_unstaged_rename_is_mirrored_too(self):
        (self.repo / "pkg" / "old.py").write_text("A = 1\n")
        subprocess.run(["git", "add", "pkg/old.py", "pkg/calc.py"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], cwd=self.repo, check=True)
        (self.repo / "pkg" / "old.py").rename(self.repo / "pkg" / "renamed.py")
        subprocess.run(["git", "add", "-N", "pkg/renamed.py"], cwd=self.repo, check=True)
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test", "test ! -e pkg/old.py && test -e pkg/renamed.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_file_that_replaced_a_directory_is_mirrored(self):
        (self.repo / "conf").mkdir()
        (self.repo / "conf" / "x.py").write_text("X = 1\n")
        subprocess.run(["git", "add", "conf/x.py", "pkg/calc.py"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], cwd=self.repo, check=True)
        (self.repo / "conf" / "x.py").unlink(); (self.repo / "conf").rmdir(); (self.repo / "conf").write_text("FILE\n")
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test", "test -f conf && grep -q FILE conf")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_stale_test_worktree_entry_does_not_block_a_new_run(self):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", "--allow-empty"], cwd=self.repo, check=True)
        gone = self.tmp / "gone" / "testwt-0"
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(gone), "HEAD"], cwd=self.repo, check=True)
        import shutil as _sh
        _sh.rmtree(self.tmp / "gone")   # a killed run: the registration stays, the directory is gone
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test", "true")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_killed_runs_test_worktree_is_swept(self):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init", "--allow-empty"], cwd=self.repo, check=True)
        stale = self.out / "repo-old.src" / "testwt-repo-old-999999-0"   # pid 999999: a run that is gone
        stale.parent.mkdir(parents=True)
        subprocess.run(["git", "worktree", "add", "-q", "--detach", str(stale), "HEAD"], cwd=self.repo, check=True)
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test", "true")
        self.assertEqual(r.returncode, 0, r.stderr)
        wts = subprocess.run(["git", "worktree", "list"], cwd=self.repo, capture_output=True, text=True).stdout
        self.assertNotIn("testwt-repo-old", wts)

    def test_bad_limits_are_refused(self):
        self.fake_opencode("pass\n")
        r = self.run_draft("--deadline", "0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("must be at least 1", r.stderr)
        for bad in ("0", "nan", "inf", "-1", "1e308"):
            r = self.run_draft("--test-limit", bad)
            self.assertEqual(r.returncode, 2, bad)

    def test_test_without_a_commit_is_refused_cleanly(self):
        self.fake_opencode("open('pkg/calc.py', 'a').write('Z = 1\\n')\n")
        r = self.run_draft("--engine", "opencode", "--test", "true")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("--test needs a throwaway worktree", r.stderr)
        self.assertNotIn("Traceback", r.stderr)



class KeyedClaudeDraft(unittest.TestCase):
    """run_claude: a fake claude, no network; the key comes from a stubbed key_env."""

    def run_with(self, fake_body, model="openrouter/a/b", edit=False):
        import importlib.util
        from unittest import mock
        spec = importlib.util.spec_from_file_location("coder_chain_claude", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "claude"
            fake.write_text("#!/usr/bin/env python3\nimport json, os, sys\n" + fake_body)
            fake.chmod(0o755)
            run_dir = Path(d) / "run"
            run_dir.mkdir()
            env = {"CLAUDE_BIN": str(fake), "ANTHROPIC_AUTH_TOKEN": "foreign"}
            with mock.patch.dict(os.environ, env), mock.patch.object(mod.mc, "key_env", lambda c, m, **k: {"OPENROUTER_API_KEY": "sk-or-test-123"}):
                return mod.run_claude("p", model, run_dir, 1, edit=edit)

    SAY = "print(json.dumps({'result': TEXT, 'is_error': False, 'num_turns': 1}))\n"

    def test_the_run_gets_the_key_the_base_url_and_its_tools(self):
        r = self.run_with("TEXT = ' '.join([os.environ['ANTHROPIC_API_KEY'][-3:], os.environ['ANTHROPIC_BASE_URL'], "
                          "str('ANTHROPIC_AUTH_TOKEN' in os.environ), sys.argv[sys.argv.index('--tools') + 1], "
                          "sys.argv[sys.argv.index('--model') + 1]])\n" + self.SAY, edit=True)
        self.assertEqual(r["kind"], "ok")
        self.assertEqual(r["text"], "123 https://openrouter.ai/api False Read,Edit,Write a/b")

    def test_diff_mode_has_no_tools(self):
        r = self.run_with("TEXT = repr(sys.argv[sys.argv.index('--tools') + 1])\n" + self.SAY)
        self.assertEqual((r["kind"], r["text"]), ("ok", "''"))

    def test_a_printed_key_is_refused(self):
        r = self.run_with("TEXT = os.environ['ANTHROPIC_API_KEY']\n" + self.SAY)
        self.assertEqual(r["kind"], "refused")
        self.assertNotIn("sk-or-test", json.dumps({k: v for k, v in r.items() if k != "env"}))

    def test_a_non_openrouter_non_claude_model_is_skipped(self):
        r = self.run_with(self.SAY, model="gemini-4-pro-high")
        self.assertEqual(r["kind"], "unusable")

    def test_a_local_claude_model_runs_on_your_login_without_a_key(self):
        r = self.run_with("TEXT = ' '.join([str('ANTHROPIC_API_KEY' in os.environ), str('ANTHROPIC_AUTH_TOKEN' in os.environ), "
                          "str('--bare' in sys.argv), sys.argv[sys.argv.index('--model') + 1], "
                          "sys.argv[sys.argv.index('--effort') + 1]])\n" + self.SAY, model="claude-sonnet-5-5#medium")
        self.assertEqual((r["kind"], r["text"]), ("ok", "False False False claude-sonnet-5-5 medium"))

    def test_a_login_usage_limit_is_a_limit(self):
        r = self.run_with("print(json.dumps({'result': 'Claude AI usage limit reached', 'is_error': True}))\nsys.exit(1)\n", model="claude-sonnet-5-5")
        self.assertEqual(r["kind"], "limit")

    def test_a_failed_run_is_not_ok_even_in_edit_mode(self):
        r = self.run_with("print(json.dumps({'result': 'boom', 'is_error': True}))\nsys.exit(1)\n", edit=True)
        self.assertEqual(r["kind"], "empty")

    def test_a_non_json_success_is_not_ok_in_edit_mode(self):
        r = self.run_with("print('429 rate limit exceeded')\n", edit=True)
        self.assertEqual(r["kind"], "limit")

    def test_a_guardrail_refusal_is_a_limit(self):
        r = self.run_with("print(json.dumps({'result': 'API key budget limit exceeded (daily limit)', 'is_error': True}))\n")
        self.assertEqual(r["kind"], "limit")

class ContextPinTest(unittest.TestCase):
    def test_git_helper_pins_three_context_lines(self):
        spec = importlib.util.spec_from_file_location("coder_chain_pin", SCRIPT)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            mod.git(repo, "init", "-q")
            mod.git(repo, "config", "diff.context", "1")
            (repo / "f").write_text("".join(f"{i}\n" for i in range(1, 21)))
            mod.git(repo, "add", "f")
            (repo / "f").write_text("".join(("X" if i == 10 else str(i)) + "\n" for i in range(1, 21)))
            out = mod.git(repo, "diff").stdout
            self.assertEqual(sum(1 for line in out.splitlines() if line.startswith(" ")), 6)


if __name__ == "__main__":
    unittest.main()
