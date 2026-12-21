#!/usr/bin/env python3
"""Tests for gh-bot.py: python3 scripts/test_gh_bot.py

A throwaway RSA key and env/file secret refs stand in for real credentials, a local HTTP server stands in for
GitHub and verifies the JWT signature, and a stub gh records what it was given. No network or password manager is touched."""
import base64
import http.server
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("gh-bot.py")
REPO = "your-name/reading-list"
TOKEN = "ghs_FAKE_INSTALLATION_TOKEN"


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def jwt_ok(self):
        auth = self.headers.get("Authorization", "")
        head, body, sig = auth.removeprefix("Bearer ").split(".")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "in").write_text(f"{head}.{body}")
            (Path(d) / "sig").write_bytes(unb64(sig))
            r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", self.server.pub, "-signature",
                                str(Path(d) / "sig"), str(Path(d) / "in")], capture_output=True)
        claims = json.loads(unb64(body))
        return r.returncode == 0 and claims["iss"] == "123456" and claims["exp"] - claims["iat"] <= 600

    def do_GET(self):
        self.server.calls.append(("GET", self.path, None))
        if self.path == f"/repos/{REPO}/installation":
            return self.answer(200, {"id": 42}) if self.jwt_ok() else self.answer(401, {})
        if self.path == "/installation/repositories":
            ok = self.headers.get("Authorization") == f"Bearer {TOKEN}"
            return self.answer(200, {"repositories": [{"full_name": REPO}]}) if ok else self.answer(401, {})
        self.answer(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(("POST", self.path, body))
        if ("workflows" in body.get("permissions", {}) and self.server.deny_workflows
                or body.get("permissions", {}).get("actions") == "write" and self.server.deny_actions):
            return self.answer(403, {})
        if self.path == "/app/installations/42/access_tokens" and self.jwt_ok() and not self.server.deny:
            return self.answer(201, {"token": TOKEN})
        self.answer(403, {})


RECORD_LINES = "Drafted-by: self\nReview-rounds: 1 (0; bug)"


def pr_json(rollup, body=RECORD_LINES, pr_files=("src/app.py",), changed_files=None, author="u",
            raw=None, commits=({"authors": [{"login": "u"}]},)):
    # the PR as `gh pr view --json number,...` prints it; ROLLUP is the statusCheckRollup as JSON text,
    # pr_files None leaves the files list out, RAW (a dict) overwrites fields once the PR is built,
    # COMMITS is the commit list (each with its authors)
    pr = {"number": 209, "headRefOid": "abcdef1234567890", "statusCheckRollup": json.loads(rollup), "body": body,
          "changedFiles": len(pr_files or []) if changed_files is None else changed_files,
          "author": {"login": author}, "commits": list(commits)}
    if pr_files is not None:
        pr["files"] = [{"path": p} for p in pr_files]
    pr.update(raw or {})
    return json.dumps(pr)


class Bot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = tempfile.TemporaryDirectory()
        k = Path(cls.keys.name)
        # -traditional: the key format GitHub gives out; the openssl of macOS writes it by default and has no such option
        make = ["openssl", "genrsa", "-traditional", "-out", str(k / "key.pem"), "2048"]
        if subprocess.run(make, capture_output=True).returncode:
            subprocess.run([a for a in make if a != "-traditional"], check=True, capture_output=True)
        subprocess.run(["openssl", "rsa", "-in", str(k / "key.pem"), "-pubout", "-out", str(k / "pub.pem")],
                       check=True, capture_output=True)
        cls.key, cls.pub = k / "key.pem", str(k / "pub.pem")

    @classmethod
    def tearDownClass(cls):
        cls.keys.cleanup()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.server = http.server.HTTPServer(("127.0.0.1", 0), FakeGitHub)
        self.server.pub, self.server.calls, self.server.deny = self.pub, [], False
        self.server.deny_workflows = self.server.deny_actions = False
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def stub(self, name, body):
        p = self.tmp / name
        p.write_text(f"#!/bin/sh\n{body}\n")
        p.chmod(p.stat().st_mode | stat.S_IXUSR)
        return str(p)

    def run_bot(self, *args, reader_fails=False, missing_config=False, gh_body=None, stdin=None):
        gh = self.stub("gh", gh_body or (f'echo "args:$*" > "{self.tmp}/gh.log"; echo "repo:$GH_REPO" >> "{self.tmp}/gh.log"\n'
                             f'[ "$GH_TOKEN" = "{TOKEN}" ] && echo token-ok >> "{self.tmp}/gh.log"; exit 3'))
        loop_cfg = self.tmp / "q-circle.toml"
        loop_cfg.write_text('[owner]\ngithub = "your-name"\n')
        config = self.tmp / "gh-bot.toml"
        if not missing_config:
            entry = f'app_id = "env:GH_APP_ID"\nprivate_key = {json.dumps(f"file:{self.key}")}\n'
            config.write_text(f'[bots."{REPO}"]\n{entry}')
        env = dict(os.environ, Q_CIRCLE_CONFIG=str(loop_cfg), GH_BOT_GH=gh, GH_BOT_CONFIG=str(config),
                   GH_BOT_API=f"http://127.0.0.1:{self.server.server_port}")
        if reader_fails:
            env.pop("GH_APP_ID", None)
        else:
            env["GH_APP_ID"] = "123456"
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env,
                              input=stdin)

    def batch_gh(self):
        # appends each call; fails on "issue view 99"
        # a merge's PR read answers with a green `check`, so batches that merge are about tokens, not the merge gate
        pr = json.loads(pr_json('[{"name":"check","conclusion":"SUCCESS"}]'))
        pr.update(number=1, headRefOid="0123456789ab")
        return (f'[ "$GH_TOKEN" = "{TOKEN}" ] || exit 9; echo "$*" >> "{self.tmp}/batch.log"\n'
                f"case \"$*\" in *statusCheckRollup*) printf '%s' '{json.dumps(pr)}'; exit 0;; esac\n"
                '[ "$*" = "issue view 99" ] && exit 4; exit 0')

    def mints(self):
        return len([c for c in self.server.calls if c[0] == "POST"])

    def test_runs_gh_with_the_token_in_its_environment_only(self):
        r = self.run_bot("--repo", REPO, "--", "issue", "comment", "12", "-b", "hi")
        self.assertEqual(r.returncode, 3)  # gh's own exit code passes through
        log = (self.tmp / "gh.log").read_text()
        self.assertIn("args:issue comment 12 -b hi", log)
        self.assertIn(f"repo:{REPO}", log)
        self.assertIn("token-ok", log)
        self.assertNotIn(TOKEN, r.stdout + r.stderr)
        self.assertNotIn("PRIVATE KEY", r.stdout + r.stderr)

    def test_token_is_narrowed_to_the_repo_with_issue_write(self):
        self.run_bot("--repo", REPO, "--", "issue", "list")
        post = [c for c in self.server.calls if c[0] == "POST"][0]
        self.assertEqual(post[2], {"repositories": ["reading-list"],
                                   "permissions": {"issues": "write", "pull_requests": "write", "metadata": "read"}})

    def test_pr_and_release_calls_add_contents_write(self):
        # a pr call also reads checks and their workflow runs (the merge gate; private repos hide them otherwise)
        base = {"issues": "write", "pull_requests": "write", "metadata": "read", "contents": "write"}
        for cmd, want in ((["pr", "merge", "101", "--merge"], {**base, "checks": "read", "actions": "read"}),
                          (["release", "create", "v1"], base)):
            self.server.calls.clear()
            self.run_bot("--repo", REPO, "--", *cmd)
            post = [c for c in self.server.calls if c[0] == "POST"][0]
            self.assertEqual(post[2]["permissions"], want, cmd)

    def test_branch_delete_adds_contents_write_other_api_calls_do_not(self):
        cases = [(["api", "-X", "DELETE", "repos/o/r/git/refs/heads/old"], True),
                 (["api", "repos/o/r/git/refs/heads/old"], False),
                 (["api", "-X", "DELETE", "repos/o/r/issues/1/labels/x"], False)]
        for cmd, want in cases:
            self.server.calls.clear()
            self.run_bot("--repo", REPO, "--", *cmd)
            post = [c for c in self.server.calls if c[0] == "POST"][0]
            self.assertEqual("contents" in post[2]["permissions"], want, cmd)

    def test_workflow_run_adds_actions_write_and_nothing_else_does(self):
        cases = [(["workflow", "run", "ci.yml"], True),
                 (["api", "-X", "POST", "repos/o/r/actions/workflows/7/dispatches", "-f", "ref=main"], True),
                 (["api", "repos/o/r/actions/workflows/7/dispatches", "-f", "ref=main"], True),
                 (["api", "--method=POST", "repos/o/r/actions/workflows/7/dispatches"], True),
                 (["run", "rerun", "55", "--failed"], True),
                 (["run", "rerun", "55"], True),
                 (["api", "-X", "POST", "repos/o/r/actions/runs/55/rerun-failed-jobs"], True),
                 (["api", "-X", "POST", "repos/o/r/actions/jobs/9/rerun"], True),
                 (["run", "view", "55"], False), (["run", "cancel", "55"], False),
                 (["api", "-X", "POST", "repos/o/r/actions/runs/55/cancel"], False),
                 (["api", "-X", "DELETE", "repos/o/r/actions/runs/55"], False),
                 (["api", "repos/o/r/actions/workflows"], False),
                 (["workflow", "list"], False), (["issue", "list"], False),
                 (["pr", "merge", "1"], False), (["api", "-X", "DELETE", "repos/o/r/git/refs/heads/x"], False)]
        for cmd, want in cases:
            self.server.calls.clear()
            self.run_bot("--repo", REPO, "--", *cmd)
            post = [c for c in self.server.calls if c[0] == "POST"][0]
            self.assertEqual(post[2]["permissions"].get("actions") == "write", want, cmd)

    def test_variable_writes_add_actions_variables_write_and_nothing_else_does(self):
        cases = [(["variable", "set", "GHCR_PUBLISH", "--body", "true"], True),
                 (["variable", "delete", "GHCR_PUBLISH"], True),
                 (["api", "-X", "PATCH", "repos/o/r/actions/variables/GHCR_PUBLISH", "-f", "value=true"], True),
                 (["api", "-X", "POST", "repos/o/r/actions/variables", "-f", "name=X"], True),
                 (["api", "repos/o/r/actions/variables", "-f", "name=X", "-f", "value=1"], True),
                 (["api", "--method=PATCH", "repos/o/r/actions/variables/X", "-f", "value=1"], True),
                 (["api", "-XDELETE", "repos/o/r/actions/variables/X"], True),
                 (["api", "repos/o/r/actions/variables/X", "-X", "GET", "--method=PATCH", "-f", "value=1"], True),
                 (["api", "-X", "GET", "repos/o/r/actions/variables", "-f", "per_page=5"], False),
                 (["api", "repos/o/r/actions/variables"], False),
                 (["variable", "list"], False), (["workflow", "run", "ci.yml"], False),
                 (["issue", "list"], False)]
        for cmd, want in cases:
            self.server.calls.clear()
            self.run_bot("--repo", REPO, "--", *cmd)
            post = [c for c in self.server.calls if c[0] == "POST"][0]
            self.assertEqual(post[2]["permissions"].get("actions_variables") == "write", want, cmd)

    def test_missing_variables_permission_is_named(self):
        self.server.deny = True
        r = self.run_bot("--repo", REPO, "--", "variable", "set", "X", "--body", "1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no Variables permission", r.stderr)
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.batch_gh(),
                         stdin="workflow run ci.yml\nvariable set X --body 1\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no Actions permission", r.stderr)

    def test_a_missing_permission_stops_a_batch_before_its_first_call(self):
        self.server.deny_actions = True
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.batch_gh(), stdin="issue list\nworkflow run ci.yml\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no Actions permission", r.stderr)
        self.assertFalse((self.tmp / "batch.log").exists())

    def test_batch_gives_no_call_the_permissions_of_another(self):
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.batch_gh(),
                         stdin="issue list\nworkflow run ci.yml\npr merge 1\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.mints(), 3)
        issue, workflow, merge = [c[2]["permissions"] for c in self.server.calls if c[0] == "POST"]
        self.assertNotIn("contents", issue)
        self.assertNotIn("actions", issue)
        self.assertEqual(workflow["actions"], "write")
        self.assertNotIn("contents", workflow)
        self.assertEqual(merge["contents"], "write")
        self.assertNotEqual(merge.get("actions"), "write")

    def test_a_graphql_query_from_a_file_is_refused(self):
        for args in (["-F", "query=@q.graphql"], ["-Fquery=@q.graphql"], ["--field=query=@q.graphql"], ["--input", "q.json"]):
            self.server.calls.clear()
            r = self.run_bot("--repo", REPO, "--", "api", "graphql", *args)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("GraphQL query", r.stderr)
        for args in (["-H", "Accept: x", "/graphql"], ["https://api.github.com/graphql"], ["graphql//"], ["graphql?x=1"],
                     ["api//graphql"], ["./graphql"], ["HTTPS://api.github.com/graphql"]):   # the endpoint in another place or form
            r = self.run_bot("--repo", REPO, "--", "api", *args, "-F", "query=@q.graphql")
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("GraphQL query", r.stderr)
        r = self.run_bot("--repo", REPO, "--", "api", "-X", "PATCH", f"repos/{REPO}/labels/graphql", "--input", "label.json")
        self.assertEqual(r.returncode, 3, r.stderr)   # reaches gh (the fake one exits 3): a label is not the endpoint

    def test_missing_actions_permission_is_named(self):
        self.server.deny = True
        r = self.run_bot("--repo", REPO, "--", "workflow", "run", "ci.yml")
        self.assertEqual(r.returncode, 1)
        self.assertIn("the GitHub App has no Actions permission; grant it in the App settings", r.stderr)
        r = self.run_bot("--repo", REPO, "--", "issue", "list")
        self.assertNotIn("Actions permission", r.stderr)

    def merge_gh(self, files, check="SUCCESS", body=RECORD_LINES, pr_files=("src/app.py",), author="u",
                 changed_files=None, raw=None, commits=({"authors": [{"login": "u"}]},)):
        # `pr view --json files` prints FILES (one per line); `pr view --json number,...` prints the PR with its `check`
        # (CHECK: a conclusion, "MISSING" for none, "FAIL" for an unreadable PR), its BODY, PR_FILES (None: no list),
        # CHANGED_FILES (default: how many PR_FILES), AUTHOR; every call is logged and succeeds
        rollup = "[]" if check == "MISSING" else f'[{{"__typename":"CheckRun","name":"check","conclusion":"{check}"}}]'
        (self.tmp / "pr.json").write_text(pr_json(rollup, body, pr_files, changed_files, author, raw, commits))
        body = (f'[ "$GH_TOKEN" = "{TOKEN}" ] || exit 9; echo "$*" >> "{self.tmp}/merge.log"\n'
                f'case "$*" in *statusCheckRollup*) [ "{check}" = FAIL ] && exit 1; cat "{self.tmp}/pr.json"; exit 0;; esac\n'
                f'if [ "$1 $2" = "pr view" ]; then printf "%s" "{files}"; [ "{files}" = FAIL ] && exit 1; fi; exit 0')
        return body

    def merge_perms(self, *cmd, files=""):
        self.server.calls.clear()
        r = self.run_bot("--repo", REPO, "--", *cmd, gh_body=self.merge_gh(files))
        posts = [c[2]["permissions"] for c in self.server.calls if c[0] == "POST"]
        return r, posts

    def test_merge_of_a_workflow_changing_pr_gets_workflows_write(self):
        r, posts = self.merge_perms("pr", "merge", "209", "--squash", "--delete-branch",
                                    files=".github/workflows/check.yml\nREADME.md\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(posts), 2)
        self.assertNotIn("workflows", posts[0])
        self.assertEqual(posts[1], {"issues": "write", "pull_requests": "write", "metadata": "read",
                                    "contents": "write", "checks": "read", "actions": "read", "workflows": "write"})
        self.assertEqual((self.tmp / "merge.log").read_text().splitlines(),
                         ["pr view 209 --json files -q .files[].path",
                          "pr view 209 --json number,headRefOid,statusCheckRollup,body,files,changedFiles,author,commits",
                          "pr merge 209 --squash --delete-branch --match-head-commit abcdef1234567890"])

    def test_merge_of_any_other_pr_stays_without_workflows(self):
        for files in ("README.md\ngithub/workflows/x.yml\nsrc/.github/workflows/y.yml\n", ""):
            r, posts = self.merge_perms("pr", "merge", "7", "--merge", files=files)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(posts), 1, files)
            self.assertNotIn("workflows", posts[0], files)

    def test_unreadable_files_leave_workflows_out(self):
        r, posts = self.merge_perms("pr", "merge", "7", files="FAIL")
        self.assertEqual(len(posts), 1)
        self.assertNotIn("workflows", posts[0])

    def test_workflows_write_only_for_merges(self):
        for cmd in (["pr", "view", "209"], ["pr", "create", "-t", "x"], ["issue", "list"],
                    ["pr", "close", "209"], ["pr", "merge"], ["pr", "merge", "--squash"]):
            r, posts = self.merge_perms(*cmd, files=".github/workflows/check.yml")
            self.assertEqual(len(posts), 1, cmd)
            self.assertNotIn("workflows", posts[0], cmd)

    def test_merge_selector_skips_flags_and_their_values(self):
        r, posts = self.merge_perms("pr", "merge", "--squash", "--body", "fixes 12", "-t", "subject", "209",
                                    files=".github/workflows/check.yml")
        self.assertEqual(len(posts), 2)
        self.assertIn("pr view 209 --json", (self.tmp / "merge.log").read_text())

    def test_merge_selector_skips_the_repo_flag(self):
        r, posts = self.merge_perms("pr", "merge", "-R", REPO, "209", "--squash",
                                    files=".github/workflows/check.yml")
        self.assertEqual(len(posts), 2)
        self.assertIn("pr view 209 --json", (self.tmp / "merge.log").read_text())

    def test_batch_merge_of_a_workflow_pr_mints_once_more(self):
        self.server.calls.clear()
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.merge_gh(".github/workflows/a.yml"),
                         stdin="issue list\npr merge 208 --squash\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        posts = [c[2]["permissions"] for c in self.server.calls if c[0] == "POST"]
        self.assertEqual(len(posts), 3)   # the list, the merge, the merge with workflows
        self.assertEqual([p.get("workflows") for p in posts], [None, None, "write"])

    def test_missing_workflows_permission_is_named(self):
        self.server.deny_workflows = True
        r, posts = self.merge_perms("pr", "merge", "209", files=".github/workflows/check.yml")
        self.assertEqual(r.returncode, 1)
        self.assertIn("the GitHub App has no Workflows permission", r.stderr)
        self.assertNotIn("merge 209", (self.tmp / "merge.log").read_text())

    # The merge gate: a merge needs `check` green on the PR's head commit.
    def merge_with(self, *cmd, check, **kw):
        return self.run_bot("--repo", REPO, "--", *cmd, gh_body=self.merge_gh("", check=check, **kw))

    def merged(self):
        log = self.tmp / "merge.log"  # missing when gh never ran
        return [ln for ln in log.read_text().splitlines() if ln.startswith("pr merge")] if log.exists() else []

    def test_merge_with_a_green_check_goes_through(self):
        r = self.merge_with("pr", "merge", "209", "--squash", check="SUCCESS")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.merged(), ["pr merge 209 --squash --match-head-commit abcdef1234567890"])

    def test_merge_with_a_red_pending_or_missing_check_is_refused(self):
        for check, word in (("FAILURE", "failure"), ("", "unknown"), ("CANCELLED", "cancelled"), ("MISSING", "missing")):
            r = self.merge_with("pr", "merge", "209", "--squash", check=check)
            self.assertEqual(r.returncode, 1, check)
            self.assertIn("merge of PR #209 refused", r.stderr)
            self.assertIn("abcdef123456", r.stderr)      # the head commit
            self.assertIn(f"is {word}, not success", r.stderr)
            self.assertEqual(self.merged(), [], check)

    def test_unreadable_pr_refuses_the_merge(self):
        r = self.merge_with("pr", "merge", "209", check="FAIL")
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot read pull request 209", r.stderr)
        self.assertEqual(self.merged(), [])

    def test_merge_without_a_pr_is_refused(self):
        r = self.merge_with("pr", "merge", "--squash", check="SUCCESS")
        self.assertEqual(r.returncode, 1)
        self.assertIn("must name its pull request", r.stderr)

    def test_local_merges_a_red_check_and_says_so_in_the_message(self):
        r = self.merge_with("pr", "merge", "209", "--squash", "--local", "--body", "Docs: none, x", check="FAILURE")
        self.assertEqual(r.returncode, 0, r.stderr)
        merged = (self.tmp / "merge.log").read_text().split("pr merge", 1)[1]
        self.assertNotIn("--local", merged.split("--body")[0])  # gh never gets the gh-bot flag
        self.assertIn("Docs: none, x", merged)
        self.assertIn("Merged on a local run of the ci tier", merged)
        self.assertIn("abcdef123456 was failure", merged)

    def test_local_reads_a_body_file_and_adds_its_note(self):
        body = self.tmp / "body.txt"
        body.write_text("Squash body\n\nDocs: none, x\n")
        r = self.merge_with("pr", "merge", "209", "--local", "--body-file", str(body), check="MISSING")
        self.assertEqual(r.returncode, 0, r.stderr)
        merged = (self.tmp / "merge.log").read_text().split("pr merge", 1)[1]
        self.assertIn("--body Squash body", merged)
        self.assertIn("was missing (gh-bot --local", merged)
        self.assertNotIn("--body-file", merged)

    def test_local_with_a_green_check_merges_unchanged(self):
        r = self.merge_with("pr", "merge", "209", "--local", check="SUCCESS")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.merged(), ["pr merge 209 --match-head-commit abcdef1234567890"])

    def test_batch_stops_before_a_refused_merge(self):
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.merge_gh("", check="FAILURE"),
                         stdin="issue list\npr merge 209 --squash\nissue list\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("merge of PR #209 refused", r.stderr)
        self.assertIn("batch stopped at line 2", r.stderr)
        self.assertEqual(self.merged(), [])

    def test_merge_pins_the_checked_head_and_refuses_another(self):
        r = self.merge_with("pr", "merge", "209", "--match-head-commit", "abcdef1234567890", check="SUCCESS")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.merged(), ["pr merge 209 --match-head-commit abcdef1234567890"])
        r = self.merge_with("pr", "merge", "209", "--match-head-commit", "0000000", check="SUCCESS")
        self.assertEqual(r.returncode, 1)
        self.assertIn("is not PR #209's head abcdef1234567890", r.stderr)

    def refused_for_the_record(self, r):
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("merge of PR #209 refused", r.stderr)
        for word in ("Drafted-by:", "Review-rounds:", "Review: self, small"):
            self.assertIn(word, r.stderr)
        self.assertEqual(self.merged(), [])

    def test_a_code_pr_without_record_lines_is_refused_even_with_a_green_check(self):
        r = self.merge_with("pr", "merge", "209", "--squash", check="SUCCESS", body="Fixes x")
        self.refused_for_the_record(r)

    def test_local_does_not_skip_the_record_lines(self):
        r = self.merge_with("pr", "merge", "209", "--squash", "--local", check="FAILURE", body="Fixes x")
        self.refused_for_the_record(r)

    def test_local_with_record_lines_merges_a_red_check_as_before(self):
        r = self.merge_with("pr", "merge", "209", "--squash", "--local", check="FAILURE")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.merged()), 1)

    def test_only_one_of_drafted_by_and_review_rounds_is_refused(self):
        for body in ("Drafted-by: self", "Review-rounds: 1 (0; bug)"):
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body=body)
            self.refused_for_the_record(r)

    def test_review_self_small_on_its_own_line_merges(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="Fixes x\n\nReview: self, small, 4 tool calls")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.merged()), 1)

    def test_record_lines_mentioned_mid_line_do_not_count(self):
        for body in ("see Drafted-by: and Review-rounds: later", "we did Review: self, small",
                     "see Drafted-by: self\nand Review-rounds: 1"):
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body=body)
            self.refused_for_the_record(r)

    def test_a_null_body_is_refused(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body=None)
        self.refused_for_the_record(r)

    def test_a_docs_only_pr_needs_no_record_lines(self):
        docs = ["README.md", "docs/guide.md", "docs/guide.html", "docs/img/x.png", "design/a.png", "design/x.svg",
                "design/x/y.svg", "design/s.css", "LICENSE", "LICENSE-MIT", "LICENSE.txt", "LICENSE.md", "CHANGELOG",
                "CHANGELOG.txt", "CHANGELOG.md", "wiki/x.md", "docs/a.jpeg", "design/b.gif", "docs/c.pdf",
                "LICENSE-APACHE.md"]
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=docs)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.merged()), 1)

    def test_files_that_only_look_like_docs_are_code(self):
        for pr_files in (["CHANGELOG_gen.py"], ["LICENSE.sh"], ["LICENSE.py"], ["requirements.txt"], ["docs/conf.py"],
                         ["design/build.js"], ["design/x.sh"], ["scripts/x-private-patterns.txt"],
                         ["src/design/x.py"], ["notes.txt"], ["docs/deploy.ps1"], ["docs/Makefile"],
                         ["docs/requirements.txt"], ["design/render.php"], ["scripts/CHANGELOG-release"],
                         ["src/LICENSE"], ["sub/CHANGELOG.txt"]):
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=pr_files)
            self.refused_for_the_record(r)

    def test_docs_only_at_the_repo_root_and_any_code_file_makes_a_code_pr(self):
        for pr_files in (["src/docs/x.py"], ["README.md", "app.js"]):
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=pr_files)
            self.refused_for_the_record(r)

    def test_dependabot_prs_need_no_record_lines(self):
        bot = [{"authors": [{"login": "dependabot[bot]"}]}]
        for kw in ({"author": "app/dependabot"}, {"author": "dependabot[bot]"}):
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["package.json", "src/app.js"],
                                commits=bot, **kw)
            self.assertEqual(r.returncode, 0, (kw, r.stderr))
            self.assertEqual(len(self.merged()), 1, kw)
            (self.tmp / "merge.log").unlink()

    def test_a_dependabot_pr_with_another_commit_author_needs_the_record_lines(self):
        for commits in ([{"authors": [{"login": "dependabot[bot]"}]}, {"authors": [{"login": "u"}]}], []):
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["package.json", "src/app.js"],
                                author="app/dependabot", commits=commits)
            self.refused_for_the_record(r)

    def test_a_dependabot_pr_with_null_commits_falls_to_the_record_lines(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", pr_files=["package.json"],
                            author="app/dependabot", raw={"commits": None})
        self.assertEqual(r.returncode, 0, r.stderr)
        (self.tmp / "merge.log").unlink(missing_ok=True)
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["package.json"],
                            author="app/dependabot", raw={"commits": None})
        self.refused_for_the_record(r)

    def test_a_placeholder_record_value_does_not_count(self):
        for body in ("Drafted-by: <chain step name>\nReview-rounds: 1 (0; bug)", "Drafted-by: self\nReview-rounds: <n>",
                     "Drafted-by: TBD\nReview-rounds: 1 (0; bug)", "Drafted-by: tbd\nReview-rounds: 1 (0; bug)",
                     "Drafted-by: ...\nReview-rounds: 1 (0; bug)", "Drafted-by: ?\nReview-rounds: 1 (0; bug)",
                     "Drafted-by: n\nReview-rounds: 1 (0; bug)", "Drafted-by: N\nReview-rounds: 1 (0; bug)",
                     "Drafted-by: self\nReview-rounds: TBD"):
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body=body)
            self.refused_for_the_record(r)

    def test_a_real_value_that_starts_like_a_placeholder_counts(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="Drafted-by: no one else\nReview-rounds: 1 (0; bug)")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.merged()), 1)

    def test_format_and_separator_characters_in_a_code_path_are_escaped(self):
        for path, escaped, raw in (("src/a‮b.py", "\\u202e", "‮"), ("src/a b.py", "\\u2028", " ")):
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=[path])
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertEqual(self.merged(), [])
            self.assertIn(escaped, r.stderr)
            self.assertNotIn(raw, r.stderr)

    def test_a_non_dependabot_pr_ignores_malformed_commits(self):
        for raw in ({"commits": "x"}, {"commits": [{"authors": "x"}]}):
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", author="u", raw=raw)
            self.assertEqual(r.returncode, 0, (raw, r.stderr))
            self.assertEqual(len(self.merged()), 1, raw)

    def test_a_non_ascii_code_path_prints_unchanged(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["src/café.py"])
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.merged(), [])
        self.assertIn("src/café.py", r.stderr)

    def test_a_dependabot_branch_by_another_author_needs_the_record_lines(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["package.json", "src/app.js"],
                            author="u")
        self.refused_for_the_record(r)

    def test_a_cut_off_file_list_counts_as_code(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["README.md"], changed_files=150)
        self.refused_for_the_record(r)

    def test_a_missing_files_list_refuses_the_merge_as_unreadable(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", pr_files=None)
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot read pull request", r.stderr)
        self.assertEqual(self.merged(), [])

    def test_batch_stops_before_a_code_pr_without_record_lines(self):
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.merge_gh("", check="SUCCESS", body=""),
                         stdin="issue list\npr merge 209 --squash\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("merge of PR #209 refused", r.stderr)
        self.assertIn("batch stopped at line 2", r.stderr)
        self.assertEqual(self.merged(), [])

    def test_a_record_line_needs_a_value(self):
        for body in ("Drafted-by:\nReview-rounds: 1 (0; bug)", "Drafted-by: self\nReview-rounds:",
                     "Drafted-by:   \nReview-rounds:  "):
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", body=body)
            self.refused_for_the_record(r)
        (self.tmp / "merge.log").unlink(missing_ok=True)
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="Drafted-by: x\nReview-rounds: 1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.merged()), 1)

    def test_malformed_pr_data_refuses_the_merge_clearly(self):
        for raw in ({"files": ["src/a.py"]}, {"files": [{"path": 7}]}, {"author": "u"}, {"body": 5},
                    {"changedFiles": "3"}, {"statusCheckRollup": {"a": 1}}, {"statusCheckRollup": ["x"]},
                    {"statusCheckRollup": [{"__typename": "CheckRun", "name": "check", "conclusion": 5}]},
                    {"statusCheckRollup": [{"__typename": "CheckRun", "name": "check", "state": 5}]},
                    {"statusCheckRollup": [{"__typename": "CheckRun", "name": "check", "status": [1]}]},
                    {"author": {"login": "app/dependabot"}, "commits": "x"},
                    {"author": {"login": "app/dependabot"}, "commits": ["x"]},
                    {"author": {"login": "app/dependabot"}, "commits": [{"authors": "x"}]},
                    {"author": {"login": "app/dependabot"}, "commits": [{"authors": ["x"]}]}):
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.merge_with("pr", "merge", "209", check="SUCCESS", raw=raw)
            self.assertEqual(r.returncode, 1, (raw, r.stderr))
            self.assertIn("malformed", r.stderr, raw)
            self.assertIn("the merge is refused", r.stderr, raw)
            self.assertNotIn("Traceback", r.stderr, raw)
            self.assertEqual(self.merged(), [], raw)

    def test_a_code_path_with_control_characters_is_escaped(self):
        r = self.merge_with("pr", "merge", "209", check="SUCCESS", body="", pr_files=["src/\x1b[31mx.py"])
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.merged(), [])
        self.assertNotIn("\x1b", r.stderr)
        self.assertIn("\\x1b", r.stderr)

    def test_a_leading_flag_cannot_skip_the_merge_check(self):
        for lead in (["-R", REPO], ["--repo", REPO]):
            r = self.merge_with(*lead, "pr", "merge", "209", check="FAILURE")
            self.assertEqual(r.returncode, 1)
            self.assertIn("start with the gh command", r.stderr)
            self.assertEqual(self.merged(), [])

    def test_merge_written_so_the_gate_could_misread_it_is_refused(self):
        for cmd in (["pr", "-R", REPO, "merge", "209"], ["pr", "merge", "-db", "100", "209"],
                    ["pr", "merge", "209", "--body=x"], ["pr", "merge", "--", "209"]):
            r = self.merge_with(*cmd, check="SUCCESS")
            self.assertEqual(r.returncode, 1, cmd)
            self.assertEqual(self.merged(), [], cmd)

    def test_every_check_run_on_the_head_must_pass(self):
        rollup = ('[{"name":"check","conclusion":"FAILURE","startedAt":"2026-01-01T10:00:00Z"},'
                  '{"name":"check","conclusion":"SUCCESS","startedAt":"2026-01-01T11:00:00Z"}]')
        gh = self.merge_gh("", check="SUCCESS")
        (self.tmp / "pr.json").write_text(pr_json(rollup))
        r = self.run_bot("--repo", REPO, "--", "pr", "merge", "209", gh_body=gh)
        self.assertEqual(r.returncode, 1)
        self.assertIn("is failure, success, not success", r.stderr)
        rollup = rollup.replace("FAILURE", "QUEUED").replace('"conclusion":"QUEUED"', '"status":"QUEUED"')
        (self.tmp / "pr.json").write_text(pr_json(rollup))
        r = self.run_bot("--repo", REPO, "--", "pr", "merge", "209", gh_body=gh)
        self.assertEqual(r.returncode, 1)
        self.assertIn("is queued, success, not success", r.stderr)

    def test_a_drafts_skipped_run_does_not_block_the_ready_run(self):
        gh = self.merge_gh("", check="SUCCESS")
        for rollup, rc in (('[{"name":"check","conclusion":"SKIPPED"},{"name":"check","conclusion":"SUCCESS"}]', 0),
                           ('[{"name":"check","conclusion":"SKIPPED"}]', 1),
                           ('[{"name":"check","conclusion":"SKIPPED"},{"name":"check","conclusion":"FAILURE"}]', 1)):
            (self.tmp / "pr.json").write_text(pr_json(rollup))
            (self.tmp / "merge.log").unlink(missing_ok=True)
            r = self.run_bot("--repo", REPO, "--", "pr", "merge", "209", gh_body=gh)
            self.assertEqual(r.returncode, rc, (rollup, r.stderr))
            self.assertEqual(bool(self.merged()), rc == 0, rollup)

    def test_merge_flag_values_are_not_read_as_flags(self):
        r = self.merge_with("pr", "merge", "209", "--squash", "--body", "- LOG_LEVEL=debug\n- fix", "-t", "--", check="SUCCESS")
        self.assertEqual(r.returncode, 0, r.stderr)
        for bad in (["-F/tmp/x"], ["-bbody"], ["--match-head-commit", "abcdef1234567890", "--match-head-commit", "0000"]):
            r = self.merge_with("pr", "merge", "209", *bad, check="SUCCESS")
            self.assertEqual(r.returncode, 1, bad)

    def test_local_as_a_flag_value_is_not_the_override(self):
        r = self.merge_with("pr", "merge", "209", "-b", "--local", "-s", check="FAILURE")
        self.assertEqual(r.returncode, 1)
        self.assertIn("refused", r.stderr)
        self.assertEqual(self.merged(), [])

    def test_a_value_flag_without_its_value_is_refused(self):
        for cmd in (["pr", "merge", "209", "--match-head-commit"], ["pr", "merge", "209", "--local", "--body"]):
            r = self.merge_with(*cmd, check="FAILURE")
            self.assertEqual(r.returncode, 1, cmd)
            self.assertIn("has no value", r.stderr, cmd)

    def test_local_note_goes_into_the_body_flag_not_a_subject_value(self):
        r = self.merge_with("pr", "merge", "209", "--local", "-t", "-b", "--body", "fix", check="FAILURE")
        self.assertEqual(r.returncode, 0, r.stderr)
        merged = (self.tmp / "merge.log").read_text().split("pr merge", 1)[1]
        self.assertIn("-t -b --body fix", merged)
        self.assertIn("Merged on a local run", merged)

    def test_auto_merge_and_api_merges_are_refused(self):
        r = self.merge_with("pr", "merge", "209", "--squash", "--auto", check="SUCCESS")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--auto` is refused", r.stderr)
        self.assertEqual(self.merged(), [])
        r = self.merge_with("api", "-X", "PUT", f"repos/{REPO}/pulls/209/merge", check="SUCCESS")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not through the API", r.stderr)
        r = self.merge_with("pr", "merge", "209", "--disable-auto", check="FAILURE")
        self.assertEqual(r.returncode, 0, r.stderr)
        # as a flag value they are text, not switches
        r = self.merge_with("pr", "merge", "209", "-s", "-b", "--disable-auto", check="FAILURE")
        self.assertEqual(r.returncode, 1)
        self.assertIn("is failure, not success", r.stderr)
        r = self.merge_with("pr", "merge", "209", "-s", "-b", "--auto", check="SUCCESS")
        self.assertEqual(r.returncode, 0, r.stderr)
        for api in ([f"repos/{REPO}/pulls/209/merge?x=1"], ["graphql", "-f", "query=mutation { mergePullRequest(input: {}) { clientMutationId } }"],
                    ["-X", "POST", f"repos/{REPO}/merges"]):
            r = self.merge_with("api", *api, check="SUCCESS")
            self.assertEqual(r.returncode, 1, api)

    def test_other_pr_calls_may_name_merge(self):
        for cmd in (["pr", "edit", "42", "--add-label", "merge"], ["pr", "list", "--label", "merge"]):
            r = self.merge_with(*cmd, check="SUCCESS")
            self.assertEqual(r.returncode, 0, (cmd, r.stderr))

    def test_check_lists_reach_without_printing_the_token(self):
        r = self.run_bot("--repo", REPO, "--check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"token reaches: {REPO}", r.stdout)
        self.assertNotIn(TOKEN, r.stdout + r.stderr)
        self.assertFalse((self.tmp / "gh.log").exists())

    def test_unreadable_secret_names_the_reference(self):
        r = self.run_bot("--repo", REPO, "--check", reader_fails=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("env:GH_APP_ID", r.stderr)

    def test_github_refusal_is_reported_and_gh_not_run(self):
        self.server.deny = True
        r = self.run_bot("--repo", REPO, "--", "issue", "list")
        self.assertEqual(r.returncode, 1)
        self.assertIn("GitHub answered 403", r.stderr)
        self.assertFalse((self.tmp / "gh.log").exists())

    def test_repo_without_config_entry_is_refused(self):
        r = self.run_bot("--repo", "your-name/other", "--check")
        self.assertEqual(r.returncode, 1)
        self.assertIn('no [bots."your-name/other"] entry', r.stderr)
        self.assertEqual(self.server.calls, [])

    def test_missing_config_tells_how_to_create_it(self):
        r = self.run_bot("--repo", REPO, "--check", missing_config=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("gh-bot.toml.example", r.stderr)

    def test_batch_runs_every_call_on_one_token(self):
        f = self.tmp / "calls.txt"
        f.write_text('# set-up\nlabel create "needs triage" --color ededed\n\ngh issue list --limit 5\n')
        r = self.run_bot("--repo", REPO, "--batch", str(f), gh_body=self.batch_gh())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.tmp / "batch.log").read_text().splitlines(),
                         ["label create needs triage --color ededed", "issue list --limit 5"])
        self.assertEqual(self.mints(), 1)
        self.assertIn("[2/2] line 4", r.stderr)
        self.assertNotIn(TOKEN, r.stdout + r.stderr)

    def test_batch_stops_at_the_first_failing_call(self):
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.batch_gh(),
                         stdin="issue list\nissue view 99\nissue close 3\n")
        self.assertEqual(r.returncode, 4)
        self.assertIn("batch stopped at line 2 (gh exit 4); 1 of 3 calls done", r.stderr)
        self.assertEqual(len((self.tmp / "batch.log").read_text().splitlines()), 2)

    def test_batch_with_bad_quoting_runs_nothing(self):
        r = self.run_bot("--repo", REPO, "--batch", "-", gh_body=self.batch_gh(), stdin='issue list\nissue comment 1 -b "open\n')
        self.assertEqual(r.returncode, 1)
        self.assertIn("batch line 2", r.stderr)
        self.assertEqual(self.server.calls, [])

    def test_missing_batch_file_is_reported(self):
        r = self.run_bot("--repo", REPO, "--batch", str(self.tmp / "missing.txt"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot read batch file", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_batch_excludes_other_modes(self):
        r = self.run_bot("--repo", REPO, "--batch", "-", "--check", stdin="issue list\n")
        self.assertEqual(r.returncode, 2)

    def test_needs_check_or_gh_arguments(self):
        r = self.run_bot("--repo", REPO)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
