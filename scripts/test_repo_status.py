"""Tests for repo-status.py's gate-trailer check: a commit that changes a gate file needs
`Gate-Approved:`, counted from the commit that put the GATE TABLE into scripts/check.sh. Throwaway repos only."""
import os
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("repo_status", HERE / "repo-status.py")
RS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RS)


def g(repo, *a, author="t"):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))}   # they beat -c
    subprocess.run(["git", "-c", "user.email=t@t", "-c", f"user.name={author}", *a], cwd=repo, check=True,
                   capture_output=True, text=True, env=env)


def commit(repo, path, text, msg, author="t"):
    f = repo / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    g(repo, "add", path)
    g(repo, "commit", "-q", "-m", msg, "--", path, author=author)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    g(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, "scripts/check.sh", "#!/bin/bash\necho old gate\n", "old gate, before the table")
    return tmp_path


def gates(repo):
    return [f for f in RS.gate_trailer_findings(str(repo), "main") if f["item"] == "gate"]


def extra_gates(repo, extra):
    return RS.gate_trailer_findings(str(repo), "main", extra=extra)


def test_only_the_very_first_commit_of_a_repo_needs_no_trailer(tmp_path):
    g(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, "scripts/check.sh", "# GATE TABLE: x\n", "made from the template")
    assert gates(tmp_path) == []
    bad = commit(tmp_path, "scripts/check.sh", "# GATE TABLE: y\n", "change the gate, no yes")
    assert [(f["level"], f["detail"][:9]) for f in gates(tmp_path)] == [("block", bad[:9])]


def test_a_table_added_later_still_needs_the_trailer(repo):
    bad = commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", "add the table, no yes")
    assert [f["detail"][:9] for f in gates(repo)] == [bad[:9]]


def test_the_oldest_commit_of_a_shallow_clone_is_not_the_first_commit(repo, tmp_path_factory):
    bad = commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", "add the table, no yes")
    clone = tmp_path_factory.mktemp("shallow") / "c"
    g(repo, "clone", "-q", "--depth", "1", f"file://{repo}", str(clone))
    assert [f["detail"][:9] for f in gates(clone)] == [bad[:9]]


def test_a_second_root_does_not_count_as_the_first_commit(tmp_path):
    g(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, "scripts/check.sh", "# GATE TABLE: x\n", "made from the template")
    g(tmp_path, "checkout", "-q", "--orphan", "other")
    bad = commit(tmp_path, "scripts/check.sh", "# GATE TABLE: weaker\n", "another start")
    g(tmp_path, "merge", "-q", "--allow-unrelated-histories", "-s", "ours", "-m", "join", "main")
    g(tmp_path, "checkout", "-q", "-B", "main")
    assert [f["detail"][:9] for f in gates(tmp_path)] == [bad[:9]]


def test_a_replace_ref_does_not_make_a_first_commit(repo):
    bad = commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", "add the table, no yes")
    g(repo, "replace", "--graft", bad)
    assert [f["detail"][:9] for f in gates(repo)] == [bad[:9]]


def test_a_first_commit_in_another_encoding_is_read(tmp_path):
    g(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/check.sh").write_text("# GATE TABLE: x\n")
    (tmp_path / "msg").write_bytes("für alle".encode("latin-1"))
    g(tmp_path, "add", "scripts/check.sh")
    g(tmp_path, "-c", "i18n.commitEncoding=ISO-8859-1", "commit", "-q", "-F", "msg")
    assert gates(tmp_path) == []


def test_a_listed_further_file_needs_the_trailer_and_an_unlisted_one_does_not(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    bad = commit(repo, ".githooks/pre-commit", "exit 0\n", "weaken the hook, no yes")
    commit(repo, "docs/x.md", "x\n", "docs only")
    assert extra_gates(repo, []) == []
    found = extra_gates(repo, [".githooks/pre-commit"])
    assert [(f["level"], f["detail"][:9]) for f in found] == [("block", bad[:9])]
    commit(repo, "docs/y.md", "y\n", f'ok\n\nGate-Approved: 2030-01-02 "yes" ({bad[:9]})')
    assert extra_gates(repo, [".githooks/pre-commit"]) == []


def test_moving_a_listed_file_away_needs_the_trailer_and_is_reported(repo):
    commit(repo, "scripts/hook.py", "x = 1\n" * 20, "before the table")
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    g(repo, "mv", "scripts/hook.py", "scripts/moved.py")
    g(repo, "commit", "-q", "-m", "move the hook script")
    found = extra_gates(repo, ["scripts/hook.py"])
    assert sorted(f["level"] for f in found) == ["block", "warn"]


@pytest.mark.parametrize("bad", ["scripts/x.py", [""], [1], ["./a"], [".githooks/"], ["a//b"], ["../a"], ["/a"],
                                 [":(glob)*"], [" a"], ["a\x00b"]])
def test_gate_files_of_the_wrong_shape_block(repo, bad):
    assert [f["level"] for f in extra_gates(repo, bad)] == ["block"]


def test_a_listed_path_is_taken_literally(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    commit(repo, "docs/a.md", "a\n", "docs")
    assert [f["level"] for f in extra_gates(repo, ["docs/*"])] == ["warn"]


def test_a_directory_is_reported_and_a_non_ascii_file_is_found(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    commit(repo, "scripts/pr\u00fcfen.sh", "x\n", 'hook\n\nGate-Approved: 2030-01-02 "yes"')
    assert extra_gates(repo, ["scripts/pr\u00fcfen.sh"]) == []
    assert [f["level"] for f in extra_gates(repo, ["scripts"])] == ["warn"]


def test_a_symlink_or_a_peeling_suffix_is_reported(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    commit(repo, "scripts/hook.py", "x\n", 'hook\n\nGate-Approved: 2030-01-02 "yes"')
    (repo / "scripts/link.py").symlink_to("hook.py")
    g(repo, "add", "scripts/link.py")
    g(repo, "commit", "-q", "-m", 'link\n\nGate-Approved: 2030-01-02 "yes"')
    for listed in ("scripts/link.py", "scripts/hook.py^{blob}"):
        assert [f["level"] for f in extra_gates(repo, [listed])] == ["warn"]


def test_a_git_error_in_the_file_lookup_blocks(repo, monkeypatch):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    real = RS.R.git

    def broken(*a, **kw):
        if "ls-tree" in a:
            return subprocess.CompletedProcess(a, 128, b"", b"fatal: broken object")
        return real(*a, **kw)
    monkeypatch.setattr(RS.R, "git", broken)
    found = extra_gates(repo, ["scripts/hook.py"])
    assert [f["level"] for f in found] == ["block"] and "cannot check" in found[0]["detail"]


def test_gate_files_without_a_table_are_reported(repo):
    found = extra_gates(repo, [".githooks/pre-commit"])
    assert [f["level"] for f in found] == ["warn"] and "no GATE TABLE" in found[0]["detail"]


def test_a_repo_without_the_table_is_not_checked(repo):
    commit(repo, "scripts/check.sh", "#!/bin/bash\necho changed, no table\n", "no trailer, but no table either")
    assert gates(repo) == []


def test_the_table_commit_and_later_gate_commits_need_the_trailer(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "Approve all"')
    assert gates(repo) == []
    bad = commit(repo, "scripts/check.sh", "# GATE TABLE: x\n# one more check\n", "add a check, no yes")
    found = gates(repo)
    assert len(found) == 1 and found[0]["level"] == "block" and bad[:9] in found[0]["detail"]


def test_the_table_commit_itself_is_counted(repo):
    c = commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", "table without a yes")
    assert [f["detail"][:9] for f in gates(repo)] == [c[:9]]


def test_a_follow_up_commit_naming_the_sha_clears_it(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    bad = commit(repo, "scripts/check.sh", "# GATE TABLE: x\n# more\n", "no yes")
    assert gates(repo)
    commit(repo, "notes.txt", "n\n", f'record the yes\n\nGate-Approved: 2030-01-02 "ok" ({bad[:9]})')
    assert gates(repo) == []


def test_workflow_file_counts_and_other_files_do_not(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    commit(repo, "README.md", "r\n", "docs only, no trailer needed")
    assert gates(repo) == []
    wf = commit(repo, ".github/workflows/check.yml", "on: push\n", "ci change, no yes")
    assert [f["detail"][:9] for f in gates(repo)] == [wf[:9]]


def test_dependabot_pin_bumps_are_exempt(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    commit(repo, ".github/workflows/check.yml", "uses: a@v2\n", "Bump a from 1 to 2", author="dependabot[bot]")
    assert gates(repo) == []
    bad = commit(repo, "scripts/check.sh", "# GATE TABLE: weaker\n", "Bump the gate", author="dependabot[bot]")
    assert [f["detail"][:9] for f in gates(repo)] == [bad[:9]]


def merge(repo, branch, msg):
    g(repo, "merge", "-q", "--no-ff", "-m", msg, branch)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()


def test_a_branch_forked_before_the_table_is_checked_as_its_merge(repo):
    g(repo, "branch", "feat")
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    g(repo, "checkout", "-q", "feat")
    commit(repo, ".github/workflows/check.yml", "on: push\n", "ci change on an old branch, no yes")
    g(repo, "checkout", "-q", "main")
    m = merge(repo, "feat", "merge feat")
    assert [f["detail"][:9] for f in gates(repo)] == [m[:9]]


def test_a_trailer_on_the_merge_commit_clears_it(repo):
    g(repo, "branch", "feat")
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    g(repo, "checkout", "-q", "feat")
    commit(repo, ".github/workflows/check.yml", "on: push\n", "ci change on an old branch")
    g(repo, "checkout", "-q", "main")
    merge(repo, "feat", 'merge feat\n\nGate-Approved: 2030-01-02 "ok"')
    assert gates(repo) == []


def test_commits_on_the_branch_before_the_table_landed_by_merge_are_not_counted(repo):
    g(repo, "checkout", "-q", "-b", "gates")
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    g(repo, "checkout", "-q", "main")
    commit(repo, ".github/workflows/check.yml", "on: push\n", "ci change before the table, no trailer needed")
    merge(repo, "gates", 'land the table\n\nGate-Approved: 2030-01-01 "yes"')
    assert gates(repo) == []


def test_a_gate_edit_inside_a_merge_is_counted(repo):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    g(repo, "checkout", "-q", "-b", "feat")
    commit(repo, "notes.txt", "n\n", "unrelated")
    g(repo, "checkout", "-q", "main")
    g(repo, "merge", "-q", "--no-ff", "--no-commit", "feat")
    (repo / "scripts" / "check.sh").write_text("# GATE TABLE: x\n# a check dropped in the merge\n")
    g(repo, "add", "scripts/check.sh")
    g(repo, "commit", "-q", "-m", "merge feat, quietly changing the gate")
    assert len(gates(repo)) == 1


def test_after_a_fetch_the_pushed_branch_is_checked(repo, tmp_path_factory):
    commit(repo, "scripts/check.sh", "# GATE TABLE: x\n", 'table\n\nGate-Approved: 2030-01-01 "yes"')
    origin = tmp_path_factory.mktemp("origin")
    g(origin, "clone", "-q", "--bare", str(repo), str(origin / "o.git"))
    g(repo, "remote", "add", "origin", str(origin / "o.git"))
    other = tmp_path_factory.mktemp("other")
    g(other, "clone", "-q", str(origin / "o.git"), str(other / "w"))
    pushed = commit(other / "w", "scripts/check.sh", "# GATE TABLE: x\n# pushed elsewhere\n", "no yes")
    g(other / "w", "push", "-q", "origin", "main")
    g(repo, "fetch", "-q", "origin")
    assert RS.gate_trailer_findings(str(repo), "main") == []           # the local branch has not moved
    found = RS.gate_trailer_findings(str(repo), "main", upstream=True)
    assert [f["detail"][:9] for f in found] == [pushed[:9]]


# --- the registry group --------------------------------------------------------------------------------------------
def test_group_github_public_needs_private_names_and_gitleaks(repo):
    r = {"name": "demo", "path": str(repo), "integration": "main", "group": "github-public"}
    found = RS.group_findings(r)
    assert len(found) == 2 and all(f["level"] == "warn" for f in found)
    commit(repo, "scripts/check.sh", "step private-names python3 scripts/check_private_names.py\n", "names")
    commit(repo, ".github/workflows/check.yml", "uses: gitleaks/gitleaks-action@abc  # v3\n", "scan")
    assert RS.group_findings(r) == []


def test_group_other_values(repo):
    base = {"name": "demo", "path": str(repo), "integration": "main"}
    assert RS.group_findings(base) == []
    assert RS.group_findings({**base, "group": "github-private"}) == []
    bad = RS.group_findings({**base, "group": "github"})
    assert len(bad) == 1 and "unknown group" in bad[0]["detail"]



def test_group_check_ignores_commented_out_checks(repo):
    r = {"name": "demo", "path": str(repo), "integration": "main", "group": "github-public"}
    commit(repo, "scripts/check.sh", "# step private-names python3 scripts/check_private_names.py\n", "commented")
    commit(repo, ".github/workflows/check.yml", "      # - uses: gitleaks/gitleaks-action@abc\n", "commented")
    assert len(RS.group_findings(r)) == 2
    assert "cannot read" in RS.group_findings({**r, "integration": "no-such-branch"})[0]["detail"]


def test_group_check_knows_this_repos_own_gate(repo):
    r = {"name": "demo", "path": str(repo), "integration": "main", "group": "github-public"}
    here = Path(__file__).resolve().parent
    commit(repo, "scripts/check.sh", (here / "check.sh").read_text(), "gate")
    assert not any("private" in f["detail"] for f in RS.group_findings(r))


def test_the_scripts_own_folders_are_not_strays(tmp_path, monkeypatch):
    for name in ("_worktrees", "_reviews", "_state", "forgotten"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(RS.R, "WORKSPACE", tmp_path)
    monkeypatch.setattr(RS.R, "TASK_ROOT", tmp_path / "_worktrees")
    monkeypatch.setattr(RS.R.loopconfig, "REVIEWS", tmp_path / "_reviews")
    monkeypatch.setattr(RS.R.loopconfig, "STATE", tmp_path / "_state")
    assert [f["detail"].split()[0] for f in RS.check_unregistered({}, [])] == ["forgotten"]
