"""opencode-review.py: the change is attached to the prompt, so the reviewer can read it without a shell."""
import importlib.util
import subprocess
from pathlib import Path

spec = importlib.util.spec_from_file_location("opencode_review", Path(__file__).resolve().parent / "opencode-review.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args], check=True, capture_output=True)


def make_repo(tmp_path):
    git(tmp_path, "init", "-q")
    for text, message in (("one\n", "first"), ("two\n", "second")):
        (tmp_path / "a.txt").write_text(text)
        git(tmp_path, "add", "a.txt")
        git(tmp_path, "commit", "-q", "-m", message)
    return tmp_path


def test_change_patch_for_commit_range_and_staged(tmp_path):
    repo = make_repo(tmp_path)
    assert b"+two" in mod.change_patch(repo, "HEAD")
    assert b"+two" in mod.change_patch(repo, "HEAD~1..HEAD")
    (repo / "a.txt").write_text("three\n")
    git(repo, "add", "a.txt")
    assert b"+three" in mod.change_patch(repo, "staged")


def test_change_patch_is_none_when_there_is_nothing_to_attach(tmp_path):
    repo = make_repo(tmp_path)
    assert mod.change_patch(repo, "staged") is None
    assert mod.change_patch(repo, "no-such-rev") is None
    assert mod.change_patch(repo, "a.txt") is None   # a path is not a revision


def test_change_was_read_needs_git_or_the_token():
    assert mod.change_was_read(1, "", "report")
    assert mod.change_was_read(0, "patch-abc", "findings\npatch-abc")
    assert not mod.change_was_read(0, "patch-abc", "I could not read the change.")
    assert not mod.change_was_read(0, "", "report")


RULES = '''permissions:
  - action: shell
    resource: "*"
    effect: deny
  - action: shell
    resource: "git log *"
    effect: allow
'''
GUARD = '''  - action: shell
    resource: "*$*"
    effect: deny
  - action: shell
    resource: "*`*"
    effect: deny
'''


def test_a_keyed_run_needs_the_dollar_rule_after_every_allow_and_no_project_config(tmp_path):
    (tmp_path / "r").mkdir()
    repo = make_repo(tmp_path / "r")
    profile = tmp_path / "reviewer.md"
    assert "cannot read" in mod.unsafe_for_a_key(repo, profile)
    profile.write_text(RULES)
    assert "lacks the shell rule" in mod.unsafe_for_a_key(repo, profile)
    profile.write_text(RULES.replace("permissions:\n", "permissions:\n" + GUARD))   # before an allow: a later allow wins
    assert "lacks the shell rule" in mod.unsafe_for_a_key(repo, profile)
    profile.write_text(RULES + GUARD)
    assert mod.unsafe_for_a_key(repo, profile) is None
    (repo / "opencode.jsonc").write_text("{}")
    assert "opencode.jsonc" in mod.unsafe_for_a_key(repo, profile)


def run_keyed(tmp_path, monkeypatch, capsys, printed):
    """main() on a staged change with a fake opencode that writes `printed` in a text event; returns (code, out dir, output)."""
    import json
    repo = tmp_path / "r"
    repo.mkdir()
    make_repo(repo)
    (repo / "a.txt").write_text("three\n")
    git(repo, "add", "a.txt")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake = bindir / "opencode"
    fake.write_text("#!/usr/bin/env python3\nimport json, os, sys\n"
                    "open(os.path.join(os.path.dirname(sys.argv[0]), 'argv.log'), 'w').write(chr(10).join(sys.argv))\n"
                    "token = open([a for a in sys.argv if a.endswith('.patch')][0]).readline().split()[1]\n"
                    f"text = {printed!r}.replace('KEY', os.environ['OPENROUTER_API_KEY']) + ' ' + token\n"
                    "print(json.dumps({'type': 'text', 'part': {'text': text}}))\n")
    fake.chmod(0o755)
    profile = tmp_path / "reviewer.md"
    profile.write_text(RULES + GUARD)
    monkeypatch.setenv("PATH", f"{bindir}:{__import__('os').environ['PATH']}")
    monkeypatch.setenv("OPENCODE_REVIEWER_PROFILE", str(profile))
    monkeypatch.setattr(mod.MC, "key_env", lambda chain, model, **k: {"OPENROUTER_API_KEY": "fake-fake-fake-fake-fake"})
    out = tmp_path / "out"
    monkeypatch.setattr("sys.argv", ["opencode-review.py", str(repo), "staged", "--model", "openrouter/a/b", "--out", str(out)])
    code = mod.main()
    cap = capsys.readouterr()
    return code, out, cap.out + cap.err


def test_a_keyed_run_gets_the_key_and_reports(tmp_path, monkeypatch, capsys):
    code, out, _ = run_keyed(tmp_path, monkeypatch, capsys, "no findings")
    assert code == 0 and len([p for p in out.glob("*.md")]) == 1
    # without --title, OpenCode asks a second model (another provider) to name the session
    assert "--title\nopencode review\n" in (tmp_path / "bin" / "argv.log").read_text()


def test_a_printed_key_is_kept_out_of_every_file_and_fails_the_review(tmp_path, monkeypatch, capsys):
    code, out, said = run_keyed(tmp_path, monkeypatch, capsys, "the key is KEY")
    assert code == 1 and "Rotate it" in said and "fake-fake" not in said
    files = [p for p in out.rglob("*") if p.is_file()]
    assert files and not any("fake-fake" in p.read_text(errors="replace") for p in files)
    assert not [p for p in out.glob("*.md")]


def test_the_shipped_reviewer_profile_is_safe_for_a_key(tmp_path):
    repo = make_repo(tmp_path)
    assert mod.unsafe_for_a_key(repo, Path(mod.__file__).with_name("opencode-reviewer.md.example")) is None


def test_a_range_is_read_from_where_the_two_parted():
    assert mod.as_range("main..topic") == "main...topic"
    assert mod.as_range("main...topic") == "main...topic"


def test_secret_files_are_held_back_and_source_files_are_not():
    import review_common as rc
    for name in ("config/client_secret.json", "gcp-service-account.json", "AuthKey.p8", "infra/prod.tfstate", "secrets/db.txt", "my-credentials.yml", "terraform.tfstate.backup", "config/prod.env", "prod.env.local", "app.env.development", "kubeconfig",
                 "deploy/prod-kubeconfig.yaml", "kubeconfig-prod.yaml", "kubeconfig.prod", "kubeconfig.yaml.orig", ".kube/config", "secrets/deploy.sh", "secrets/README.md", "secret-scan-report.json"):
        assert rc.SECRETISH.search(name), name
    for name in ("src/secret_store.py", "docs/secrets-handling.md", "design/tokens/tokens.css", "web/password-field.js", "src/secrets/vault.py", "src/kubeconfig.ts", "infra/kubeconfig.tf", "KubeConfig.java", ".github/workflows/secret-scan.yml"):
        assert not rc.SECRETISH.search(name), name


def test_links_are_not_sent(tmp_path):
    import os
    import subprocess
    import review_common as rc
    def g(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q")
    (tmp_path / "a.txt").write_text("one\n")
    os.symlink("/etc/hosts", tmp_path / "link.txt")
    g("add", "a.txt", "link.txt")
    staged = rc.pick_files(tmp_path, "staged")
    g("commit", "-qm", "x")
    for picked in (staged, rc.pick_files(tmp_path, "HEAD")):
        assert "a.txt" in str(picked) and "link.txt" not in str(picked)
    for target in ("staged", "HEAD"):   # the whole tree, as with --full
        dest = tmp_path / f"copy-{target}"
        dest.mkdir()
        ok, why = rc.export_tree(tmp_path, target, dest)
        assert ok, why
        assert (dest / "a.txt").exists() and not os.path.lexists(dest / "link.txt")


def test_change_patch_keeps_three_context_lines_when_the_repo_sets_one(tmp_path):
    repo = tmp_path / "r"; repo.mkdir()
    g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                                   "-c", "core.hooksPath=/dev/null", *a], cwd=repo, check=True, capture_output=True)
    g("init", "-q"); (repo / "f").write_text("".join(f"{i}\n" for i in range(1, 21))); g("add", "f"); g("commit", "-qm", "a")
    (repo / "f").write_text("".join(("X" if i == 10 else str(i)) + "\n" for i in range(1, 21))); g("add", "f"); g("commit", "-qm", "b")
    g("config", "diff.context", "1")
    out = mod.change_patch(repo, "HEAD").decode()
    assert sum(1 for l in out.splitlines() if l[:1] == " " and l[1:].isdigit()) == 6   # the message lines are indented too


def test_the_prompt_carries_the_test_question(tmp_path, monkeypatch, capsys):
    code, out, _ = run_keyed(tmp_path, monkeypatch, capsys, "no findings")
    assert code == 0
    assert mod.RC.TEST_QUESTION in (tmp_path / "bin" / "argv.log").read_text()


def test_the_fallback_prompt_carries_the_test_question(tmp_path, monkeypatch, capsys):
    import json
    import os
    repo = tmp_path / "r"
    repo.mkdir()
    make_repo(repo)
    (repo / "a.txt").write_text("three\n")
    git(repo, "add", "a.txt")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake = bindir / "opencode"
    tool = {"type": "tool_use", "part": {"tool": "shell", "state": {"status": "completed", "input": {"command": "git diff --staged"}}}}
    fake.write_text("#!/usr/bin/env python3\nimport json, os, sys\n"
                    "open(os.path.join(os.path.dirname(sys.argv[0]), 'argv.log'), 'w').write(chr(10).join(sys.argv))\n"
                    f"print(json.dumps({tool!r}))\n"
                    "print(json.dumps({'type': 'text', 'part': {'text': 'no findings'}}))\n")
    fake.chmod(0o755)
    profile = tmp_path / "reviewer.md"
    profile.write_text(RULES + GUARD)
    monkeypatch.setenv("PATH", f"{bindir}:{os.environ['PATH']}")
    monkeypatch.setenv("OPENCODE_REVIEWER_PROFILE", str(profile))
    monkeypatch.setattr(mod.MC, "key_env", lambda chain, model, **k: {})
    monkeypatch.setattr(mod, "ATTACH_MAX", 0)   # no patch is attached: the shell fallback prompt runs
    out = tmp_path / "out"
    monkeypatch.setattr("sys.argv", ["opencode-review.py", str(repo), "staged", "--model", "openrouter/a/b", "--out", str(out)])
    code = mod.main()
    capsys.readouterr()
    assert code == 0
    assert mod.RC.TEST_QUESTION.rstrip() in (tmp_path / "bin" / "argv.log").read_text()
