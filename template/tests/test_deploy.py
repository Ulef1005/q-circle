"""The deploy files, run against a made-up server: a temporary home folder, a stand-in for ssh and one for systemctl."""
import http.server
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
APP = "__APP_SLUG__"
PKG = "__APP_PKG__"


def script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)


class Server:
    """Two checkouts of a small origin, with stand-ins that write down how they were called."""

    def __init__(self, tmp_path):
        self.home, self.log, self.origin = tmp_path / "home", tmp_path / "calls", tmp_path / "origin"
        self.log.write_text("")
        stubs = tmp_path / "bin"
        script(stubs / "systemctl", '#!/bin/sh\necho "systemctl $*" >> "$CALLS"\n')
        script(stubs / "ssh", '#!/bin/sh\necho "ssh $*" >> "$CALLS"\nshift\nexec "$@"\n')
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "APP_", "DEPLOY_"))}
        self.env |= {"HOME": str(self.home), "PATH": f"{stubs}:{os.environ['PATH']}", "CALLS": str(self.log), "GIT_CONFIG_GLOBAL": "/dev/null",
                     "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        self.origin.mkdir()
        self.git(self.origin, "init", "-q", "-b", "main")
        (self.origin / ".gitignore").write_text(".venv\n__pycache__\n")
        (self.origin / "requirements.txt").write_text("")
        # The health check itself has its own test; here it only says that it was asked.
        for name in ("with_secrets.py", "health.py"):
            script(self.origin / "deploy" / name, f'import os, sys\nopen(os.environ["CALLS"], "a").write("{name} " + " ".join(sys.argv[1:]) + "\\n")\n'
                                                  'sys.exit(int(os.environ.get("HEALTH_EXIT", 0)))\n')
        self.first = self.commit("1.0.0")
        for name in (APP, APP + "-test"):
            self.git(self.home.parent, "clone", "-q", str(self.origin), str(self.home / name))
            script(self.home / name / ".venv/bin/python", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
            script(self.home / name / ".venv/bin/pip", '#!/bin/sh\necho "pip $*" >> "$CALLS"\n')
            (self.home / ".local/share" / name).mkdir(parents=True)

    def git(self, folder, *args):
        return subprocess.run(["git", "-C", str(folder), *args], env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, version):
        (self.origin / PKG).mkdir(exist_ok=True)
        (self.origin / PKG / "__init__.py").write_text(f'__version__ = "{version}"\n')
        self.git(self.origin, "add", ".")
        self.git(self.origin, "commit", "-q", "-m", version)
        return self.git(self.origin, "rev-parse", "HEAD")

    def head(self, name):
        return self.git(self.home / name, "rev-parse", "HEAD")

    def run(self, path, *args, **env):
        self.log.write_text("")
        done = subprocess.run([str(path), *args], env=self.env | env, capture_output=True, text=True)
        return done, self.log.read_text()

    def approve(self, commit):
        with (self.home / ".local/share" / APP / "approvals.log").open("a") as f:
            f.write(f"approved {commit}\n")


@pytest.fixture
def server(tmp_path):
    return Server(tmp_path)


# ---- scripts/<app>-test-deploy.sh ----

TEST_DEPLOY = ROOT / f"scripts/{APP}-test-deploy.sh"


def test_the_test_deploy_script_names_only_test():
    text = TEST_DEPLOY.read_text()
    assert not re.search(rf"\$HOME/{re.escape(APP)}(?!-test\b)", text)
    assert not re.search(rf"(?<![\w-]){re.escape(APP)}\.service", text)
    assert "promote" not in text


def test_a_commit_reaches_test_and_not_prod(server):
    new = server.commit("1.1.0")
    done, calls = server.run(TEST_DEPLOY, new[:10], DEPLOY_HOST="you@server")
    assert done.returncode == 0, done.stderr
    assert server.head(APP + "-test") == new and server.head(APP) == server.first
    assert f"systemctl --user restart {APP}-test.service" in calls and f"{APP}.service" not in calls
    assert re.search(rf"with_secrets.py \S+/{re.escape(APP)}-test/deploy/{re.escape(APP)}-test.env.tpl -- .*health.py __APP_TEST_PORT__ 1.1.0", calls)


def test_a_commit_that_is_not_on_main_does_not_reach_test(server):
    server.git(server.origin, "checkout", "-q", "-b", "idea")
    new = server.commit("1.1.0")
    server.git(server.origin, "checkout", "-q", "main")
    for commit in (new, "abcdef0"):
        done, calls = server.run(TEST_DEPLOY, commit, DEPLOY_HOST="server")
        assert done.returncode == 1 and "not on main" in done.stderr
        assert server.head(APP + "-test") == server.first and "systemctl" not in calls
    server.git(server.origin, "branch", "release/1.0", new)   # a fix to an older release
    assert server.run(TEST_DEPLOY, new, DEPLOY_HOST="server")[0].returncode == 0 and server.head(APP + "-test") == new


def test_a_failed_health_check_fails_the_deploy(server):
    done, _ = server.run(TEST_DEPLOY, server.commit("1.1.0"), DEPLOY_HOST="server", HEALTH_EXIT="1")
    assert done.returncode == 1


def test_status_changes_nothing(server):
    server.commit("1.1.0")
    done, calls = server.run(TEST_DEPLOY, "--status", DEPLOY_HOST="server")
    assert done.returncode == 0 and server.head(APP + "-test") == server.first
    assert [line for line in calls.splitlines() if not line.startswith("ssh")] == [f"systemctl --user is-active {APP}-test.service"]


@pytest.mark.parametrize("args", [(), ("abc123",), ("a" * 41,), ("ABC1234",), ("main",), ("abcdef0; id",), ("abcdef0\n",),
                                  ("abcdef0", "extra"), ("--status", "extra")])
def test_a_wrong_call_never_reaches_the_server(server, args):
    done, calls = server.run(TEST_DEPLOY, *args, DEPLOY_HOST="server")
    assert done.returncode == 2 and calls == ""


@pytest.mark.parametrize("host", ["-oProxyCommand=id", "you@-x", "server id", "server;id", "a@b@c", "server\nid"])
def test_a_host_that_is_not_a_plain_name_is_refused(server, host):
    done, calls = server.run(TEST_DEPLOY, "--status", DEPLOY_HOST=host)
    assert done.returncode == 2 and calls == ""


# ---- deploy/promote.sh ----

def on_test(server, version="1.1.0"):
    new = server.commit(version)
    assert server.run(TEST_DEPLOY, new, DEPLOY_HOST="server")[0].returncode == 0
    return new


def test_promote_brings_the_approved_commit_to_prod(server):
    new = on_test(server)
    server.approve(new)
    done, calls = server.run(DEPLOY / "promote.sh", new)
    assert done.returncode == 0, done.stderr
    assert server.head(APP) == new and server.first in done.stdout
    assert server.git(server.home / APP, "tag", "--points-at", new) == f"prod-{new[:12]}"
    assert f"systemctl --user restart {APP}.service" in calls and f"{APP}.env.tpl" in calls and "health.py __APP_PORT__ 1.1.0" in calls


@pytest.mark.parametrize("line", [None, "approved {short}", "not approved {full}", "approved {full} later", "approved {other}"])
def test_promote_refuses_without_the_exact_approval(server, line):
    new = on_test(server)
    if line:
        (server.home / ".local/share" / APP / "approvals.log").write_text(line.format(short=new[:12], full=new, other=server.first) + "\n")
    done, calls = server.run(DEPLOY / "promote.sh", new)
    assert done.returncode == 1 and "no approval" in done.stderr
    assert server.head(APP) == server.first and calls == ""


def test_promote_refuses_a_commit_that_is_not_on_test(server):
    on_test(server)
    server.approve(server.first)
    done, calls = server.run(DEPLOY / "promote.sh", server.first)
    assert done.returncode == 1 and "not the one on test" in done.stderr and calls == ""


@pytest.mark.parametrize("name", [APP, APP + "-test"])
def test_promote_refuses_changes_made_on_the_server(server, name):
    new = on_test(server)
    server.approve(new)
    (server.home / name / "requirements.txt").write_text("changed by hand\n")
    done, calls = server.run(DEPLOY / "promote.sh", new)
    assert done.returncode == 1 and "not committed" in done.stderr and calls == ""


def test_a_promote_that_fails_the_health_check_sets_no_tag_and_names_the_way_back(server):
    new = on_test(server)
    server.approve(new)
    done, calls = server.run(DEPLOY / "promote.sh", new, HEALTH_EXIT="1")
    assert done.returncode != 0 and server.first in done.stderr and "runbook" in done.stderr and "enable" not in calls
    assert server.git(server.home / APP, "tag") == ""
    done, _ = server.run(DEPLOY / "promote.sh", new)   # the second try still knows the commit from before the first
    assert done.returncode == 0 and f"The commit before: {server.first}" in done.stdout
    newer = on_test(server, "1.2.0")
    server.approve(newer)
    assert f"The commit before: {new}" in server.run(DEPLOY / "promote.sh", newer)[0].stdout


# ---- deploy/dump_db.py and deploy/refresh-test-data.sh ----

def database(path, *rows):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS item (name TEXT)")
        db.executemany("INSERT INTO item VALUES (?)", [(r,) for r in rows])
        db.commit()


def names(path):
    with closing(sqlite3.connect(path)) as db:
        return [n for (n,) in db.execute("SELECT name FROM item")]


def dump(*args):
    return subprocess.run([sys.executable, str(DEPLOY / "dump_db.py"), *map(str, args)], capture_output=True, text=True)


def test_the_copy_has_what_an_open_database_has_not_written_back_yet(tmp_path):
    database(tmp_path / "live.db", "one")
    with closing(sqlite3.connect(tmp_path / "live.db")) as db:
        db.execute("INSERT INTO item VALUES ('two')")
        db.commit()
        done = dump(tmp_path / "live.db", tmp_path / "out/copy.db")
    assert done.returncode == 0, done.stderr
    assert "item: 2 rows" in done.stdout and names(tmp_path / "out/copy.db") == ["one", "two"]
    assert (tmp_path / "out/copy.db").stat().st_mode & 0o077 == 0


def test_a_missing_or_broken_database_fails_and_keeps_the_last_copy(tmp_path):
    (tmp_path / "copy.db").write_text("the last good one")
    (tmp_path / "broken.db").write_text("not a database, but long enough to look like a file with something in it" * 20)
    for source in ("missing.db", "broken.db"):
        assert dump(tmp_path / source, tmp_path / "copy.db").returncode == 1
        assert (tmp_path / "copy.db").read_text() == "the last good one"
    assert not (tmp_path / "missing.db").exists() and not (tmp_path / "copy.db.new").exists()


def test_the_database_is_never_its_own_copy(tmp_path):
    database(tmp_path / "live.db", "one")
    assert dump(tmp_path / "live.db", tmp_path / "live.db").returncode == 1
    assert names(tmp_path / "live.db") == ["one"]


def test_a_database_in_use_is_never_replaced_by_a_copy(tmp_path):
    database(tmp_path / "live.db", "one")
    database(tmp_path / "backup.db", "old")
    with closing(sqlite3.connect(tmp_path / "live.db")) as db:
        db.execute("INSERT INTO item VALUES ('two')")
        db.commit()
        assert dump(tmp_path / "backup.db", tmp_path / "live.db").returncode == 1
    assert names(tmp_path / "live.db") == ["one", "two"]


def test_refresh_gives_test_prods_data(server):
    data = server.home / ".local/share"
    database(data / APP / f"{APP}.db", "real")
    database(data / f"{APP}-test" / f"{APP}.db", "old")
    script(server.home / f"{APP}-test/deploy/dump_db.py", (DEPLOY / "dump_db.py").read_text())
    done, calls = server.run(DEPLOY / "refresh-test-data.sh")
    assert done.returncode == 0, done.stderr
    assert names(data / f"{APP}-test" / f"{APP}.db") == ["real"] == names(data / APP / f"{APP}.db")
    assert calls.splitlines() == [f"systemctl --user stop {APP}-test.service", f"systemctl --user start {APP}-test.service"]


def test_a_failed_copy_leaves_test_running_with_its_data(server):
    data = server.home / ".local/share"
    database(data / f"{APP}-test" / f"{APP}.db", "old")
    script(server.home / f"{APP}-test/deploy/dump_db.py", (DEPLOY / "dump_db.py").read_text())
    done, calls = server.run(DEPLOY / "refresh-test-data.sh")
    assert done.returncode != 0 and calls == "" and names(data / f"{APP}-test" / f"{APP}.db") == ["old"]


# ---- deploy/with_secrets.py ----

def with_secrets(tmp_path, text, **env):
    (tmp_path / "app.env.tpl").write_text(text)
    show = "import json, os; print(json.dumps(dict(os.environ)))"
    done = subprocess.run([sys.executable, str(DEPLOY / "with_secrets.py"), str(tmp_path / "app.env.tpl"), "--", sys.executable, "-c", show],
                          env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), **env}, capture_output=True, text=True)
    return done, json.loads(done.stdout) if done.returncode == 0 else {}


def test_each_kind_of_secret_and_the_home_folder(tmp_path):
    (tmp_path / "key").write_text("from-file\n")
    (tmp_path / "key").chmod(0o600)
    done, env = with_secrets(tmp_path, "# note\n\nSECRETS_COMMAND=printf %s-managed {ref}\nA=secret:file:~/key\nB=secret:env:OUTER\n"
                                       "C=secret:app/token; id\nD=~/data/app.db\nE=plain=value\n", OUTER="from-env")
    assert done.returncode == 0, done.stderr
    assert [env[k] for k in "ABCDE"] == ["from-file", "from-env", "app/token; id-managed", f"{tmp_path}/data/app.db", "plain=value"]
    assert "SECRETS_COMMAND" not in env


@pytest.mark.parametrize("text", ["A=secret:file:~/missing\n", "A=secret:file:~/open\n", "A=secret:env:NOT_SET\n", "A=secret:x\n",
                                  "SECRETS_COMMAND=false {ref}\nA=secret:x\n", "SECRETS_COMMAND=no-such-program {ref}\nA=secret:x\n",
                                  "no value\n", "A=1\nA=2\n"])
def test_the_app_does_not_start_without_its_secrets(tmp_path, text):
    (tmp_path / "open").write_text("hunter2")
    (tmp_path / "open").chmod(0o644)
    done, _ = with_secrets(tmp_path, text)
    assert done.returncode == 2 and done.stderr.startswith("with_secrets: ") and "hunter2" not in done.stderr


@pytest.mark.parametrize("name", [APP, APP + "-test"])
def test_the_settings_in_the_repo_hold_no_secret(name):
    lines = [line for line in (DEPLOY / f"{name}.env.tpl").read_text().splitlines() if line and not line.startswith("#")]
    tokens = [line for line in lines if line.startswith("APP_TOKEN_")]
    assert any(line.startswith("APP_TOKEN_HEALTH=") for line in tokens)
    assert all(re.fullmatch(rf"APP_TOKEN_\w+=secret:file:~/\.config/{re.escape(name)}/[\w-]+", line) for line in tokens)
    assert f"APP_DB=~/.local/share/{name}/{APP}.db" in lines


# ---- deploy/health.py ----

@pytest.fixture
def answer():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            ok = self.path == "/health" and self.headers["Authorization"] == "Bearer right"
            self.send_response(200 if ok else 401)
            self.end_headers()
            self.wfile.write(b'{"status": "ok", "version": "1.1.0"}' if ok else b"{}")

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_port
    httpd.shutdown()
    httpd.server_close()


@pytest.mark.parametrize("token, version, code", [("right", "1.1.0", 0), ("right", "1.0.0", 1), ("wrong", "1.1.0", 1), ("", "1.1.0", 2)])
def test_health_wants_the_right_version(answer, token, version, code):
    done = subprocess.run([sys.executable, str(DEPLOY / "health.py"), str(answer), version], capture_output=True, text=True,
                          env={**os.environ, "APP_TOKEN_HEALTH": token, "HEALTH_WAIT": "0.1"})
    assert done.returncode == code, done.stderr
