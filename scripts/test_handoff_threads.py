"""Tests for handoff.py threads with a fake command runner (pytest; also runnable directly)."""
import importlib.util
import sys
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("ho", Path(__file__).with_name("handoff.py"))
ho = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ho)

DEMO = {"kind": "app", "app": "demo", "github": "your-name/demo"}


def handoff_text(items):
    body = "\n".join(f"{i}. {t}" for i, t in enumerate(items, 1))
    return ("---\ntype: handoff\nsession: demo\n---\n\n## Summary\n\nx\n\n## Open Threads\n\n"
            + body + "\n\n## Next Steps\n\n1. Do #99 later.\n")


def make(items=None, gh=None, shas=None, branches=None, show_rc=0, text=None,
         dir_branches=None, fetch_rc=0, fetch_rcs=None, show=None):
    """gh: {(repo, num): (rc, out)}; shas: {sha: is_ancestor}; branches: {ref: cherry output};
    dir_branches: {str(cwd): {ref: cherry output}} (replaces branches for the dirs named);
    fetch_rc: rc of git fetch; fetch_rcs: {str(cwd): rc} per directory, falling back to fetch_rc;
    show: {path suffix: text} serves different handoff files per path (others: rc 128);
    run.cwds records (args, str(cwd)) for every call."""
    gh, shas, branches = gh or {}, shas or {}, branches or {}
    dir_branches = dir_branches or {}
    fetch_rcs = fetch_rcs or {}
    body = text if text is not None else handoff_text(items or [])
    calls = []
    cwds = []

    def run(args, cwd=None):
        args = [str(a) for a in args]
        calls.append(args)
        cwds.append((args, str(cwd) if cwd is not None else None))
        brs = dir_branches.get(str(cwd), branches) if cwd is not None else branches
        if args[:2] == ["git", "fetch"]:
            return fetch_rcs.get(str(cwd), fetch_rc), ""
        if args[:2] == ["git", "show"] and show is not None:
            for suffix, t in show.items():
                if args[2].endswith(suffix):
                    return 0, t
            return 128, ""
        if args[:2] == ["git", "show"]:
            return (0, body) if show_rc == 0 else (128, "")
        if args[0] == "gh":
            repo = args[args.index("-R") + 1]
            return gh.get((repo, args[3]), (1, ""))
        if args[:3] == ["git", "cat-file", "-e"]:
            return (0, "") if args[3].split("^")[0] in shas else (1, "")
        if args[:2] == ["git", "merge-base"]:
            return (0, "") if shas.get(args[3]) else (1, "")
        if args[:2] == ["git", "rev-parse"]:
            return (0, "x") if args[-1] in brs else (1, "")
        if args[:2] == ["git", "cherry"]:
            return (0, brs[args[3]]) if args[3] in brs else (1, "")
        return 1, ""
    run.cwds = cwds
    return run, calls


def go(name, run, roster, **kw):
    root = Path(tempfile.mkdtemp()).resolve()
    rc, out = ho.threads(name, root=root, run=run, roster=roster, fetch=False)
    assert rc == 0
    return out


def line(out, num):
    return next(l for l in out.splitlines() if l.startswith(f"{num}. "))


def test_bare_ref_uses_default_repo_open():
    run, _ = make(["**Fix it:** #12 still waits."], gh={("your-name/demo", "12"): (0, "OPEN")})
    out = go("demo", run, {"demo": DEMO})
    assert out.splitlines()[0].startswith("threads: wiki/handoffs/demo-handoff.md")
    l = line(out, 1)
    assert " open " in l and "your-name/demo#12 open" in l


def test_merged_pr_and_sha_on_main_resolved():
    run, _ = make(["**Ship:** PR #5 and `abc1234`."], gh={("your-name/demo", "5"): (0, "MERGED")},
                  shas={"abc1234": True})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "resolved" in l and "abc1234 on main" in l


def test_gh_failure_is_unchecked_never_resolved():
    run, _ = make(["**Two:** #1 and #2."], gh={("your-name/demo", "1"): (0, "CLOSED")})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "resolved" not in l and "gh failed" in l


def test_no_refs_colour_and_unbackticked_hex():
    run, calls = make(["**Colour:** use #C2541B and deadbee."])
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "no checkable ref" in l
    assert not any("C2541B" in " ".join(c) for c in calls)
    assert not any(c[0] == "gh" for c in calls)


def test_known_repo_word_chains_numbers():
    run, calls = make(["**Wall:** Reading #509 and #126 still open."],
                      gh={("your-name/reading", "509"): (0, "OPEN"), ("your-name/reading", "126"): (0, "OPEN")})
    roster = {"reading": {"kind": "app", "app": "reading", "github": "your-name/reading"}}
    l = line(go("other-session", run, roster), 1)
    assert "open" in l
    gh_calls = [c for c in calls if c[0] == "gh"]
    assert sorted(c[3] for c in gh_calls) == ["126", "509"]
    assert all(c[c.index("-R") + 1] == "your-name/reading" for c in gh_calls)


def test_no_default_repo_is_unknown():
    run, calls = make(["**Marketing:** Marketing's PR #1604 waits."])
    l = line(go("wiki-agent", run, {}), 1)
    assert "unchecked" in l and "#1604 (no repo)" in l
    assert not any(c[0] == "gh" for c in calls)


def test_role_session_uses_app_repo():
    run, calls = make(["**Role:** #7 waits."], gh={("your-name/demo", "7"): (0, "OPEN")})
    roster = {"demo-design": {"kind": "role", "app": "demo"}, "demo": DEMO}
    go("demo-design", run, roster)
    gh_calls = [c for c in calls if c[0] == "gh"]
    assert gh_calls and all(c[c.index("-R") + 1] == "your-name/demo" for c in gh_calls)


def test_branches_merged_open_and_filenames_ignored():
    run, _ = make(["**A:** branch `session/x`.", "**B:** branch `session/y`.", "**C:** edit `scripts/foo.py`."],
                  branches={"refs/remotes/origin/session/x": "- 111", "refs/remotes/origin/session/y": "+ 222"})
    out = go("demo", run, {"demo": DEMO})
    assert "resolved" in line(out, 1) and "branch session/x merged" in line(out, 1)
    assert " open " in line(out, 2) and "branch session/y unmerged" in line(out, 2)
    assert "unchecked" in line(out, 3) and "no checkable ref" in line(out, 3)


def test_integration_branch_names_are_not_refs():
    base_run, _ = make(["**Keep:** do not touch `main` or `HEAD`."])

    def run(args, cwd=None):
        args = [str(a) for a in args]
        if args[:2] == ["git", "rev-parse"]:
            return 0, "x"
        if args[:2] == ["git", "cherry"]:
            return 0, ""
        return base_run(args, cwd)
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "no checkable ref" in l and "resolved" not in l


def test_no_handoff():
    run, _ = make(show_rc=128)
    root = Path(tempfile.mkdtemp()).resolve()
    rc, out = ho.threads("demo", root=root, run=run, roster={}, fetch=False)
    assert rc == 0 and "no handoff" in out


def test_main_usage_and_title():
    assert ho.main(["threads"]) == 2
    run, _ = make(["**Keys page (owner wiki-agent):** #12 text"], gh={("your-name/demo", "12"): (0, "OPEN")})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "Keys page (owner wiki-agent)" in l
    assert l.startswith("1. open — Keys page (owner wiki-agent): ")


def gh_calls_of(calls):
    return [c for c in calls if c[0] == "gh"]


def test_unknown_word_before_ref_is_no_repo():
    run, calls = make(["**Wiki:** my-notes #34 waits."], gh={("your-name/demo", "34"): (0, "OPEN")})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "#34 (no repo)" in l
    assert not gh_calls_of(calls)


def test_hard_rule_ref_is_no_repo():
    run, calls = make(["**Rule:** Hard Rule #9 applies."], gh={("your-name/demo", "9"): (0, "OPEN")})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "#9 (no repo)" in l
    assert not gh_calls_of(calls)


def test_known_repo_possessive_pr_uses_that_repo():
    run, calls = make(["**Wall:** Reading's PR #5 waits."], gh={("your-name/reading", "5"): (0, "MERGED")})
    roster = {"demo": DEMO, "reading": {"kind": "app", "app": "reading", "github": "your-name/reading"}}
    l = line(go("demo", run, roster), 1)
    assert "resolved" in l
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/reading" and c[3] == "5" for c in g)


def test_unknown_word_possessive_pr_is_no_repo():
    run, calls = make(["**Marketing:** Marketing's PR #1604 waits."], gh={("your-name/demo", "1604"): (0, "OPEN")})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "#1604 (no repo)" in l
    assert not gh_calls_of(calls)


READING = {"kind": "app", "app": "reading", "github": "your-name/reading"}


def test_unknown_word_before_pr_or_issue_keyword_is_no_repo():
    run, calls = make(["**A:** my-notes PR #34 waits.", "**B:** my-notes issue #34 waits."],
                      gh={("your-name/demo", "34"): (0, "OPEN")})
    out = go("demo", run, {"demo": DEMO})
    for n in (1, 2):
        assert "unchecked" in line(out, n) and "#34 (no repo)" in line(out, n)
    assert not gh_calls_of(calls)


def test_keyword_without_word_before_uses_default_repo():
    run, calls = make(["**X:** PR #12 waits."], gh={("your-name/demo", "12"): (0, "OPEN")})
    go("demo", run, {"demo": DEMO})
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/demo" and c[3] == "12" for c in g)


def test_bare_after_punctuation_is_no_repo():
    run, calls = make(["**A:** my-notes: #34 waits.", "**B:** my-notes (#34) waits."],
                      gh={("your-name/demo", "34"): (0, "OPEN")})
    out = go("demo", run, {"demo": DEMO})
    for n in (1, 2):
        assert "unchecked" in line(out, n) and "#34 (no repo)" in line(out, n)
    assert not gh_calls_of(calls)


def test_markup_and_pr_after_unknown_word_is_no_repo():
    run, calls = make(["**my-notes** #34", "_my-notes_ #34", "my-notes, PR #34"],
                      gh={("your-name/demo", "34"): (0, "OPEN")})
    out = go("demo", run, {"demo": DEMO})
    for n in (1, 2, 3):
        assert "unchecked" in line(out, n) and "#34 (no repo)" in line(out, n)
    assert not gh_calls_of(calls)


def test_label_end_then_bare_uses_default_repo():
    run, calls = make(["**Wiki fix:** #34"], gh={("your-name/demo", "34"): (0, "OPEN")})
    go("demo", run, {"demo": DEMO})
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/demo" and c[3] == "34" for c in g)


def test_roster_word_after_colon_uses_that_repo():
    run, calls = make(["reading: #5"], gh={("your-name/reading", "5"): (0, "OPEN")})
    go("demo", run, {"demo": DEMO, "reading": READING})
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/reading" and c[3] == "5" for c in g)


def test_unicode_and_digit_words_are_whole_words():
    run, calls = make(["3d-print #5", "Überblick #5"], gh={("your-name/demo", "5"): (0, "OPEN")})
    out = go("demo", run, {"demo": DEMO})
    for n in (1, 2):
        assert "unchecked" in line(out, n) and "#5 (no repo)" in line(out, n)
    assert not gh_calls_of(calls)


def test_chains_inherit_repo():
    run, calls = make(["**A:** PR #5 and PR #6.", "**B:** #7, #8 or #9.", "**C:** your-name/chores#509, #510."])
    go("demo", run, {"demo": DEMO})
    got = {(c[3], c[c.index("-R") + 1]) for c in gh_calls_of(calls)}
    want = {(n, "your-name/demo") for n in ("5", "6", "7", "8", "9")}
    want |= {(n, "your-name/chores") for n in ("509", "510")}
    assert got == want


def test_hyphenated_label_word_is_no_repo():
    run, calls = make(["**my-notes:** #34 still says 2.5.0"], gh={("your-name/demo", "34"): (0, "CLOSED")})
    out = go("demo", run, {"demo": DEMO})
    assert "unchecked" in line(out, 1) and "#34 (no repo)" in line(out, 1)
    assert not gh_calls_of(calls)


def test_label_with_colon_outside_the_bold_uses_default_repo():
    run, calls = make(["**Keys page**: #12 waits"], gh={("your-name/demo", "12"): (0, "OPEN")})
    go("demo", run, {"demo": DEMO})
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/demo" and c[3] == "12" for c in g)


def test_number_on_a_continuation_line_is_no_repo():
    run, calls = make(["**A:** my-notes\n   #34 still says 2.5.0", "**B:** x\n   * #35"],
                      gh={("your-name/demo", "34"): (0, "CLOSED"), ("your-name/demo", "35"): (0, "CLOSED")})
    out = go("demo", run, {"demo": DEMO})
    for n in (1, 2):
        assert "unchecked" in line(out, n)
    assert not gh_calls_of(calls)


def test_bare_number_at_item_start_uses_default_repo():
    run, calls = make(["#12 waits."], gh={("your-name/demo", "12"): (0, "OPEN")})
    go("demo", run, {"demo": DEMO})
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/demo" and c[3] == "12" for c in g)


def test_chain_does_not_cross_a_blank_line():
    run, calls = make(["**A:** reading #5\n\nand #6"],
                      gh={("your-name/reading", "5"): (0, "OPEN"), ("your-name/reading", "6"): (0, "OPEN")})
    go("demo", run, {"demo": DEMO, "reading": READING})
    assert not any(c[3] == "6" and c[c.index("-R") + 1] == "your-name/reading" for c in gh_calls_of(calls))


def test_threads_end_to_end_bad_bytes():
    raw = handoff_text(["**Bad XX:** #12 waits."]).encode().replace(b"XX", b"\xff\xfe")
    script = (
        "import sys\n"
        "a = sys.argv[1:]\n"
        "w = sys.stdout.buffer.write\n"
        "if a[:2] == ['git', 'show']:\n"
        f"    w({raw!r})\n"
        "elif a[:1] == ['gh']:\n"
        "    w(b'\\xffOPEN')\n"
        "elif a[:2] == ['git', 'fetch']:\n"
        "    pass\n"
        "else:\n"
        "    sys.exit(1)\n")
    root = Path(tempfile.mkdtemp()).resolve()

    def run(args, cwd=None):
        return ho._run([sys.executable, "-c", script] + list(args), cwd)
    rc, out = ho.threads("demo", root=root, run=run, roster={"demo": DEMO}, fetch=True)
    assert rc == 0 and isinstance(out, str)
    assert any(l.startswith("1. ") for l in out.splitlines())


def test_prose_word_before_bare_ref_is_no_repo():
    run, calls = make(["**A:** see #12 now."], gh={("your-name/demo", "12"): (0, "OPEN")})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "#12 (no repo)" in l
    assert not gh_calls_of(calls)


def test_word_hash_number_without_space():
    run, calls = make(["**A:** reading#509 waits.", "**B:** PR#5 waits."],
                      gh={("your-name/reading", "509"): (0, "OPEN"), ("your-name/demo", "5"): (0, "OPEN")})
    out = go("demo", run, {"demo": DEMO, "reading": READING})
    g = gh_calls_of(calls)
    assert g and all(c[c.index("-R") + 1] == "your-name/reading" and c[3] == "509" for c in g)
    assert "unchecked" in line(out, 2)


def test_stray_number_blocks_resolved():
    roster = {"demo": DEMO, "reading": READING}
    item = ["**S:** Reading #509 is open, see x/#34."]
    run, _ = make(item, gh={("your-name/reading", "509"): (0, "CLOSED")})
    l = line(go("demo", run, roster), 1)
    assert "unchecked" in l and "resolved" not in l
    run, _ = make(item, gh={("your-name/reading", "509"): (0, "OPEN")})
    assert " open " in line(go("demo", run, roster), 1)


def test_branch_consolidated_local_empty_remote_merged_is_resolved():
    run, _ = make(["**C:** branch `session/c`."],
                  branches={"refs/heads/session/c": "", "refs/remotes/origin/session/c": "- 1"})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "resolved" in l and "branch session/c merged" in l


def test_branch_fresh_empty_is_unchecked():
    run, _ = make(["**E:** branch `session/e`."], branches={"refs/heads/session/e": ""})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "resolved" not in l


def test_branch_local_merged_remote_unmerged_is_open_and_both_checked():
    run, calls = make(["**B:** branch `session/b`."],
                      branches={"refs/heads/session/b": "- 1", "refs/remotes/origin/session/b": "+ 2"})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert " open " in l and "branch session/b unmerged" in l
    assert ["git", "cherry", "origin/main", "refs/heads/session/b"] in calls
    assert ["git", "cherry", "origin/main", "refs/remotes/origin/session/b"] in calls


def test_own_name_comes_before_an_alias(monkeypatch):
    monkeypatch.setattr(ho, "SESSION_ALIASES", {"demo-old": "demo"})
    text = handoff_text(["**A:** nothing."])
    old, own = "wiki/handoffs/demo-old-handoff.md", "wiki/handoffs/demo-handoff.md"
    run, _ = make(show={own: text, old: text})
    assert own in go("demo", run, {"demo": DEMO}).splitlines()[0]
    run, _ = make(show={old: text})
    assert old in go("demo", run, {"demo": DEMO}).splitlines()[0]


def test_a_broken_roster_is_said(monkeypatch, tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "session-roster.toml").write_text("[[[")
    monkeypatch.setattr(ho, "ROOT", tmp_path)
    run, _ = make(["**A:** #1."])
    rc, out = ho.threads("demo", root=tmp_path, run=run, fetch=False)
    assert rc == 1 and "cannot be read" in out


def test_checkout_fetch_failure_is_warned_once():
    root = Path(tempfile.mkdtemp()).resolve()
    co = Path(tempfile.mkdtemp()).resolve()
    run, _ = make(["**A:** #1."], fetch_rcs={str(root): 0, str(co): 1})
    roster = {"demo": dict(DEMO, checkout=str(co))}
    rc, out = ho.threads("demo", root=root, run=run, roster=roster, fetch=True)
    assert rc == 0
    assert out.splitlines()[1] == "fetch failed: results may be stale"
    assert out.count("fetch failed") == 1
    assert any(a[:2] == ["git", "fetch"] and cwd == str(co) for a, cwd in run.cwds)


def test_branch_zero_ahead_is_unchecked():
    run, _ = make(["**Z:** branch `session/z`."], branches={"refs/heads/session/z": ""})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "resolved" not in l


def test_branch_local_ahead_remote_merged_is_open():
    run, calls = make(["**L:** branch `session/l`."],
                      branches={"refs/heads/session/l": "+ 1", "refs/remotes/origin/session/l": "- 1"})
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert " open " in l and "branch session/l unmerged" in l
    assert ["git", "cherry", "origin/main", "refs/heads/session/l"] in calls


def test_branch_open_in_checkout_dir():
    root = Path(tempfile.mkdtemp()).resolve()
    co = Path(tempfile.mkdtemp()).resolve()
    ref = "refs/remotes/origin/session/m"
    run, _ = make(["**M:** branch `session/m`."], dir_branches={str(root): {ref: "- 1"}, str(co): {ref: "+ 2"}})
    roster = {"demo": dict(DEMO, checkout=str(co))}
    rc, out = ho.threads("demo", root=root, run=run, roster=roster, fetch=False)
    assert rc == 0
    assert " open " in line(out, 1) and "branch session/m unmerged" in line(out, 1)


def test_fetch_failure_is_warned():
    run, _ = make(["**A:** #1."], fetch_rc=1)
    root = Path(tempfile.mkdtemp()).resolve()
    rc, out = ho.threads("demo", root=root, run=run, roster={"demo": DEMO}, fetch=True)
    assert rc == 0
    assert out.splitlines()[1] == "fetch failed: results may be stale"


def test_run_survives_bad_bytes():
    rc, out = ho._run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\xff\\xfeOPEN')"])
    assert rc == 0 and isinstance(out, str)


def test_bad_repo_is_rejected():
    run, calls = make(["**Evil:** -evil/x#3 waits."])
    l = line(go("demo", run, {"demo": DEMO}), 1)
    assert "unchecked" in l and "(bad repo)" in l
    assert not gh_calls_of(calls)
    run, calls = make(["**Evil:** #4 waits."], gh={("-evil/x", "4"): (0, "OPEN")})
    l = line(go("demo", run, {"demo": {"kind": "app", "app": "demo", "github": "-evil/x"}}), 1)
    assert "unchecked" in l
    assert not gh_calls_of(calls)


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
