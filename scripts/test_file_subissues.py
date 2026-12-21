"""Tests for file-subissues.py: the slicing comment is read, a dry run writes nothing, a stopped run goes on."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("fs", Path(__file__).with_name("file-subissues.py"))
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)

COMMENT = """## Slicing

**Slices:**
1. **Read the file.** Parse it.
   Done when the test passes.
2. **Show the list.** One screen.

**Agent-buildable:** yes
"""


class GitHub:
    """Stands in for gh and gh-bot.py: numbers issues from 101 and can fail on the n-th created issue."""

    def __init__(self, fail_at=None, linked=()):
        self.created, self.links, self.fail_at, self.linked = [], [], fail_at, set(linked)

    def run(self, cmd, **kw):
        ok = lambda out="": type("P", (), dict(returncode=0, stdout=out, stderr=""))()
        bad = lambda err: type("P", (), dict(returncode=1, stdout="", stderr=err))()
        if cmd[0] == "gh" and "--paginate" in cmd:
            return ok("".join(f"{i}\n" for path, i in self.linked if cmd[3].endswith(path)))
        if cmd[0] == "gh":
            return ok(json.dumps({"id": 9000 + int(cmd[2].rsplit("/", 1)[1])}))
        args = cmd[cmd.index("--") + 1:]
        if args[:2] == ["issue", "create"]:
            if self.fail_at == len(self.created) + 1:
                return bad("HTTP 502")
            self.created.append((args[args.index("-t") + 1], Path(args[args.index("-F") + 1]).read_text()))
            return ok(f"https://github.com/o/r/issues/{100 + len(self.created)}\n")
        self.links.append((args[3], args[5]))
        return ok()


def go(monkeypatch, tmp_path, gh, *extra):
    (tmp_path / "n.md").write_text(COMMENT)
    monkeypatch.setattr(fs.subprocess, "run", gh.run)
    monkeypatch.setattr(sys, "argv", ["file-subissues.py", "--repo", "o/r", "--milestone", "M", "--parent",
                                      f"11={tmp_path / 'n.md'}", "--out", str(tmp_path / "nums.json"), *extra])
    fs.main()


def test_slices_are_read_with_title_and_body():
    assert fs.parse_slices(COMMENT, "11") == [(1, "Read the file", "**Read the file.** Parse it.\n   Done when the test passes."),
                                              (2, "Show the list", "**Show the list.** One screen.")]


def test_a_comment_without_slices_stops():
    with pytest.raises(SystemExit, match="no .*Slices"):
        fs.parse_slices("nothing here", "11")


def test_a_dry_run_writes_nothing(monkeypatch, tmp_path, capsys):
    gh = GitHub()
    go(monkeypatch, tmp_path, gh, "--blocks", "11.2:11.1", "--dry-run")
    out = capsys.readouterr().out
    assert "would file: #11 slice 1: Read the file" in out and "11.2 blocked by 11.1" in out
    assert gh.created == [] and not (tmp_path / "nums.json").exists()


def test_issues_are_filed_linked_and_blocked(monkeypatch, tmp_path):
    gh = GitHub()
    go(monkeypatch, tmp_path, gh, "--blocks", "11.2:11.1")
    assert [t for t, _ in gh.created] == ["#11 slice 1: Read the file", "#11 slice 2: Show the list"]
    assert "Slice 1 of #11" in gh.created[0][1] and "Done when the test passes." in gh.created[0][1]
    assert gh.links == [("repos/o/r/issues/11/sub_issues", "sub_issue_id=9101"),
                        ("repos/o/r/issues/11/sub_issues", "sub_issue_id=9102"),
                        ("repos/o/r/issues/102/dependencies/blocked_by", "issue_id=9101")]
    assert json.loads((tmp_path / "nums.json").read_text()) == {"11.1": 101, "11.2": 102}


def test_a_stopped_run_goes_on_without_filing_twice(monkeypatch, tmp_path):
    with pytest.raises(SystemExit):
        go(monkeypatch, tmp_path, GitHub(fail_at=2))
    assert json.loads((tmp_path / "nums.json").read_text()) == {"11.1": 101}
    again = GitHub()
    go(monkeypatch, tmp_path, again)
    assert [t for t, _ in again.created] == ["#11 slice 2: Show the list"]


def test_links_that_exist_are_not_posted_again(monkeypatch, tmp_path):
    gh = GitHub(linked={("issues/11/sub_issues", 9101), ("issues/102/dependencies/blocked_by", 9101)})
    go(monkeypatch, tmp_path, gh, "--blocks", "11.2:11.1")
    assert gh.links == [("repos/o/r/issues/11/sub_issues", "sub_issue_id=9102")]


def test_blocks_must_name_a_slice_of_this_run(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="both sides"):
        go(monkeypatch, tmp_path, GitHub(), "--blocks", "11.3:11.1")
