#!/usr/bin/env python3
"""Tests for handoff.py (plain Python; pytest also collects them): python3 scripts/test_handoff.py."""
import datetime
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff  # noqa: E402

TODAY = datetime.date(2023, 11, 12)
KNOWN = {"reading-list", "wiki-agent"}

FM = """---
title: "Reading List — Session Handoff"
type: handoff
created: 2023-11-01
written: "2023-11-12T10:15:34+01:00"
base: a3cc527c
session: reading-list
project: "[reading-list](../projects/reading-list.md)"
app: "[reading-list-app](../apps/reading-list-app.md)"
publish: false
status: reference-only
tags: [handoff]
sources: []
---
"""
BODY = """
# Reading List — Session Handoff

## Summary

Text.

## Read First

- [CLAUDE.md](../../CLAUDE.md) § Start, read in full.
- [reading-list-app](../apps/reading-list-app.md)

## State

- Facts.

## Open Threads

1. One (the owner).

## Next Steps

1. Run it.

## Do Not Touch

- Nothing.
"""


def run_check(fm_text=FM, body=BODY, name="reading-list-handoff.md"):
    fm, b = handoff.parse_fm(fm_text + body)
    return handoff.check(Path("/x/wiki/handoffs") / name, fm, b, KNOWN, TODAY)


def test_valid_handoff_has_no_findings():
    assert run_check() == []


def test_unknown_session_and_bad_name_are_errors():
    assert any(s == "error" and "no known session" in m for s, m in run_check(
        FM.replace("session: reading-list", "session: nobody"), name="nobody-handoff.md"))
    assert run_check(name="Reading_List.md")[0][0] == "error"


def test_frontmatter_rules():
    out = run_check(FM.replace("type: handoff", "type: reference").replace("tags: [handoff]", "tags: [guide]"))
    msgs = " ".join(m for _, m in out)
    assert "`type: handoff`" in msgs and "`handoff`" in msgs
    future = run_check(FM.replace("2023-11-12T10:15:34", "2023-11-13T10:15:34"))
    assert any("in the future" in m for _, m in future)
    early = run_check(FM.replace("created: 2023-11-01", "created: 2023-11-20"))
    assert any("before `created" in m for _, m in early)
    assert any("`written:`" in m for _, m in run_check(FM.replace('"2023-11-12T10:15:34+01:00"', "2023-11-12")))
    assert any("`base:`" in m for _, m in run_check(FM.replace("base: a3cc527c", "base: main")))


def test_body_shape_is_a_warning():
    swapped = BODY.replace("## State", "## TMP").replace("## Open Threads", "## State").replace("## TMP", "## Open Threads")
    out = run_check(body=swapped)
    assert out and all(s == "warning" for s, _ in out)
    no_prompt = run_check(body=BODY.replace("CLAUDE.md", "projects/x.md"))
    assert [s for s, _ in no_prompt] == ["warning"]
    dated = BODY.replace("## State\n", "## State (2023-10-22)\n")
    assert run_check(body=dated) == []
    tail = BODY + "\n## Change History\n\n[History](history/reading-list-handoff-history.md).\n"
    assert run_check(body=tail) == []


def test_tree_checks_every_handoff_in_the_folder():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        new = root / handoff.HANDOFF_DIR
        new.mkdir(parents=True)
        (root / "wiki/projects").mkdir(parents=True)
        (root / "wiki/projects/reading-list.md").write_text("---\ntype: project\n---\n")
        (new / "reading-list-handoff.md").write_text(FM + BODY)
        (new / "stranger-handoff.md").write_text(FM.replace("session: reading-list", "session: stranger") + BODY)
        (new / "bare-handoff.md").write_text("no frontmatter")
        out = handoff.check_tree(root, TODAY)
        sev = sorted((p.name, s) for p, s, _ in out)
        assert sev == [("bare-handoff.md", "error"), ("stranger-handoff.md", "error")]


def test_known_sessions_include_projects_apps_roles_and_standing_sessions(tmp_path):
    (tmp_path / "wiki/projects/completed").mkdir(parents=True)
    (tmp_path / "wiki/apps").mkdir(parents=True)
    (tmp_path / "wiki/projects/solo.md").write_text("---\ntype: project\n---\n")
    (tmp_path / "wiki/projects/completed/old.md").write_text("---\ntype: project\n---\n")
    (tmp_path / "wiki/projects/note.md").write_text("---\ntype: reference\n---\n")
    (tmp_path / "wiki/apps/reading-list-app.md").write_text("---\ntype: app\n---\n")
    names = handoff.known_sessions(tmp_path)
    assert {"solo", "old", "reading-list", "wiki-agent"} <= names and "note" not in names


def test_role_sessions_derive_from_variations(tmp_path):
    r = tmp_path
    (r / "roles/marketing/demo").mkdir(parents=True)
    (r / "roles/marketing/noapp").mkdir(parents=True)
    (r / "wiki/apps").mkdir(parents=True)
    (r / "roles/marketing.md").write_text("---\ntype: reference\n---\n")
    (r / "roles/marketing/demo/marketing-demo.md").write_text("---\ntype: reference\n---\n")
    (r / "roles/marketing/noapp/marketing-noapp.md").write_text("---\ntype: reference\n---\n")
    (r / "roles/marketing/demo/marketing-demo-log.md").write_text("log")
    (r / "wiki/apps/demo-app.md").write_text("---\ntype: app\n---\n")
    roles = handoff.role_sessions(r)
    assert list(roles) == ["demo-marketing"]  # no app page, no session; a document in the app folder is no variation
    assert roles["demo-marketing"][:2] == ("marketing", "demo")
    assert "demo-marketing" in handoff.known_sessions(r)


def test_role_link_satisfies_project_field():
    fm, body = handoff.parse_fm(FM + BODY)
    del fm["project"]
    msgs = [m for _, m in handoff.check(Path("reading-list-handoff.md"), fm, body, KNOWN, TODAY)]
    assert any("`project:`" in m for m in msgs)
    fm["role"] = "[marketing-reading-list](../../roles/marketing/reading-list/marketing-reading-list.md)"
    msgs = [m for _, m in handoff.check(Path("reading-list-handoff.md"), fm, body, KNOWN, TODAY)]
    assert any("`project:`" in m for m in msgs)  # not a role session: `role:` does not stand in
    msgs = [m for _, m in handoff.check(Path("reading-list-handoff.md"), fm, body, KNOWN, TODAY, {"reading-list"})]
    assert not any("`project:`" in m for m in msgs)


def test_set_fields_inserts_after_created_and_replaces():
    text = FM.replace('written: "2023-11-12T10:15:34+01:00"\nbase: a3cc527c\n', "") + BODY
    once = handoff.set_fields(text, {"written": "2023-11-12T11:00:00+01:00", "base": "abc1234"})
    lines = once.split("\n")
    i = lines.index("created: 2023-11-01")
    assert lines[i + 1] == 'written: "2023-11-12T11:00:00+01:00"' and lines[i + 2] == "base: abc1234"
    twice = handoff.set_fields(once, {"written": "2023-11-12T12:00:00+01:00", "base": "def5678"})
    assert twice.count("written:") == 1 and "base: def5678" in twice and BODY.strip() in twice


def test_review_fixes():
    # a stray closer and no frontmatter are handled
    spaced = FM.replace("sources: []\n---\n", "sources: []\n--- \n") + BODY
    assert 'written: "X"' in handoff.set_fields(spaced, {"written": "X"})
    try:
        handoff.set_fields("no fm\n\n---\nhr\n", {"written": "X"})
        raise AssertionError("set_fields wrote into a body")
    except SystemExit:
        pass
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["git", "-C", d, "init", "-q", "-b", "main"], check=True)
        f = Path(d, "wiki/handoffs/x-handoff.md")
        f.parent.mkdir(parents=True)
        f.write_text(FM + BODY)
        try:
            handoff.stamp(f, from_git=True, root=Path(d))
            raise AssertionError("stamp without origin/main did not stop")
        except SystemExit as exc:
            assert "git failed" in str(exc) or "no origin/main commit" in str(exc)


def test_check_file_inside_the_folder_with_a_bad_name_fails():
    with tempfile.TemporaryDirectory() as d:
        bad = Path(d, "notes.md")
        bad.write_text(FM + BODY)
        assert handoff.main(["check", str(bad)]) == 1
    try:
        handoff.stamp("/etc/hosts", root=handoff.ROOT)
        raise AssertionError("stamp outside the repo did not stop")
    except SystemExit as exc:
        assert "outside the repo" in str(exc)


def test_read_reports_age_commits_since_base_and_a_second_handoff():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        g("init", "-q", "-b", "main")
        g("config", "user.email", "t@example.invalid")
        g("config", "user.name", "t")
        app = root / "wiki/apps/reading-list-app.md"
        app.parent.mkdir(parents=True)
        app.write_text("v1")
        (root / "wiki/projects/completed").mkdir(parents=True)
        (root / "wiki/projects/reading-list.md").write_text("p")
        g("add", "-A")
        g("commit", "-q", "-m", "base")
        base = g("rev-parse", "--short", "HEAD")
        app.write_text("v0")
        subprocess.run(["git", "-C", d, "commit", "-q", "-am", "own pre-close work"], check=True,
                       env={**os.environ, "GIT_AUTHOR_DATE": "2023-11-12T09:00:00+01:00"})
        h = root / "wiki/handoffs/reading-list-handoff.md"
        h.parent.mkdir(parents=True)
        h.write_text(FM.replace("base: a3cc527c", f"base: {base}") + BODY)
        g("add", "-A")
        g("commit", "-q", "-m", "handoff only")
        app.write_text("v2")
        g("commit", "-q", "-am", "app page changed")
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        now = datetime.datetime.fromisoformat("2023-11-30T10:15:34+01:00")
        code, text = handoff.read("reading-list", root=root, now=now, fetch=False)
        assert code == 0 and BODY.strip() in text
        assert "age: 18.0 days" in text and "older than 14 days" in text
        assert "1 commit(s) authored after the handoff touched" in text and "app page changed" in text
        assert "handoff only" not in text
        assert "1 more authored before the handoff" in text and "(before) " in text and "own pre-close work" in text
        assert handoff.read("nobody", root=root, fetch=False)[0] == 1
        assert "git fetch failed" not in text
        subprocess.run(["git", "-C", str(root), "remote", "remove", "origin"], capture_output=True)
        subprocess.run(["git", "-C", str(root), "remote", "add", "origin", str(root / "gone")], check=True)
        subprocess.run(["git", "-C", str(root), "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
        assert "WARNING: git fetch failed" in handoff.read("reading-list", root=root, now=now)[1]
        handoff.SESSION_ALIASES["alias-slug"] = "reading-list-slug"
        try:
            (root / "wiki/handoffs/alias-slug-handoff.md").write_text(FM.replace('written: "2023-11-12T10:15:34+01:00"', "written: 2023-11-12T10:15"))
            g("add", "-A")
            g("commit", "-q", "-m", "alias handoff")
            g("update-ref", "refs/remotes/origin/main", "HEAD")
            code2, text2 = handoff.read("reading-list-slug", root=root, now=now, fetch=False, status_only=True)
            assert code2 == 0 and "alias-slug-handoff.md" in text2 and "age: " in text2
        finally:
            del handoff.SESSION_ALIASES["alias-slug"]
        short = handoff.read("reading-list", root=root, now=now, fetch=False, status_only=True)[1]
        assert short.startswith("--- handoff.py read ---") and BODY.strip() not in short


def test_a_utc_stamp_is_valid():
    assert handoff.WRITTEN_RE.match("2023-11-12T10:15:34Z")
    assert not handoff.WRITTEN_RE.match("2023-11-12T10:15:34")


def test_stamp_from_git_uses_the_last_origin_main_commit():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        g("init", "-q", "-b", "main")
        g("config", "user.email", "t@example.invalid")
        g("config", "user.name", "t")
        f = root / "wiki/handoffs/reading-list-handoff.md"
        f.parent.mkdir(parents=True)
        f.write_text(FM.replace('written: "2023-11-12T10:15:34+01:00"\nbase: a3cc527c\n', "") + BODY)
        g("add", "-A")
        g("commit", "-q", "-m", "x")
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        handoff.stamp(f, from_git=True, root=root)
        fm, _ = handoff.parse_fm(f.read_text())
        assert fm["base"] == g("rev-parse", "--short", "HEAD")
        assert handoff.WRITTEN_RE.match(fm["written"])


def main():
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print("FAIL", name, repr(exc))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
