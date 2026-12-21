"""The approved design is a gate (q-circle standard, Identity and Design).

- design/screens/manifest.json is valid: each screen has its id, folder, sizes, both themes, approval date and build state.
- A screen marked "built": true needs the screenshot check in scripts/check.sh.
- The last test reports how many approved screens the app has built (a fresh app has none: 0 of 0).
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREENS = ROOT / "design" / "screens"
MANIFEST = json.loads((SCREENS / "manifest.json").read_text())
KEYS = {"id", "folder", "screen", "state", "sizes", "themes", "approved", "built"}


def test_the_manifest_is_valid():
    assert set(MANIFEST) == {"app", "review_page", "screens"}
    assert isinstance(MANIFEST["screens"], list)
    ids = [s["id"] for s in MANIFEST["screens"]]
    assert len(ids) == len(set(ids)), "duplicate screen id"
    for screen in MANIFEST["screens"]:
        assert set(screen) == KEYS, screen
        assert re.fullmatch(r"\d\d[a-z]?", screen["id"]), screen["id"]
        assert set(screen["themes"]) == {"light", "dark"} and 390 in screen["sizes"], screen["id"]
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", screen["approved"]), screen["id"]
        assert isinstance(screen["built"], bool), screen["id"]
        assert (SCREENS / screen["folder"]).is_dir(), f"{screen['id']}: folder {screen['folder']} is missing"


def check_runs(check: str) -> bool:
    """True when a line of scripts/check.sh runs the screenshot check (a comment does not count)."""
    return any("app_check.cjs" in line.split("#")[0] for line in check.splitlines())


def test_a_built_screen_is_compared_with_the_app():
    """A screen counts as built only when check.sh compares it with the app (design/sources/app_check.cjs, design-builder skill)."""
    if any(s["built"] for s in MANIFEST["screens"]):
        assert (ROOT / "design/sources/app_check.cjs").is_file()
        assert check_runs((ROOT / "scripts/check.sh").read_text())


def test_a_comment_is_not_a_check():
    assert not check_runs("# node design/sources/app_check.cjs\n")
    assert check_runs("  step screens node design/sources/app_check.cjs http://127.0.0.1:1\n")


def test_report_the_approved_screens_built(capsys):
    total = len(MANIFEST["screens"])
    pending = [s["id"] for s in MANIFEST["screens"] if not s["built"]]
    with capsys.disabled():
        print(f"\ndesign gate: {total - len(pending)} of {total} approved screens built;"
              f" still to match: {', '.join(pending) or 'none'}")
