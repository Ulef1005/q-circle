#!/usr/bin/env python3
"""Tests for deck-pdf.py: python3 scripts/test_deck_pdf.py

A stub chrome records the page it was given and writes a fake PDF, so no browser runs."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("deck-pdf.py")
STUB = """#!/bin/sh
for a in "$@"; do
  case "$a" in
    --print-to-pdf=*) out="${a#--print-to-pdf=}" ;;
    file://*) page="${a#file://}" ;;
  esac
done
cp "$page" "$STUB_SEEN"
[ -n "$STUB_FAIL" ] && { echo boom >&2; exit 3; }
printf '%%PDF-fake' > "$out"
"""


class DeckPdf(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        slides = self.tmp / "deck/project/slides"
        slides.mkdir(parents=True)
        (self.tmp / "deck/project/deck.json").write_text(json.dumps({
            "order": ["b", "a"], "faces": {"x": {"href": "https://fonts.example/f.css"}, "y": {}}}))
        (slides / "a.html").write_text('<section>A<img src="/_blob/abc123"></section>')
        (slides / "b.html").write_text('<section>B<aside> </aside><ASIDE class="notes"><p></p></Aside ></section>')
        (self.tmp / "img").mkdir()
        (self.tmp / "img/logo.png").write_bytes(b"png")
        self.assets = self.tmp / "assets.json"
        self.assets.write_text(json.dumps({"/_blob/abc123": "img/logo.png"}))
        self.chrome = self.tmp / "chrome"
        self.chrome.write_text(STUB)
        self.chrome.chmod(self.chrome.stat().st_mode | stat.S_IEXEC)
        self.seen = self.tmp / "seen.html"
        self.out = self.tmp / "out/deck.pdf"
        self.out.parent.mkdir()

    def run_it(self, *extra, fail=False):
        env = dict(os.environ, STUB_SEEN=str(self.seen))
        if fail:
            env["STUB_FAIL"] = "1"
        return subprocess.run([sys.executable, str(SCRIPT), str(self.tmp / "deck"), str(self.out),
                               "--chrome", str(self.chrome), *extra], capture_output=True, text=True, env=env)

    def test_renders_in_order_without_notes_and_with_assets(self):
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 0, r.stderr)
        page = self.seen.read_text()
        self.assertLess(page.index("B"), page.index("A<img"))
        self.assertNotIn("aside", page.lower())
        self.assertIn((self.tmp / "img/logo.png").resolve().as_uri(), page)
        self.assertIn('href="https://fonts.example/f.css"', page)
        self.assertEqual(self.out.read_bytes(), b"%PDF-fake")

    def set_shared(self, shared):
        d = self.tmp / "deck/project/deck.json"
        deck = json.loads(d.read_text())
        deck["format"] = {"shared": shared}
        d.write_text(json.dumps(deck))

    def test_shared_stylesheets_are_inlined_after_the_page_style(self):
        (self.tmp / "deck/project/deck.css").write_text(".cream { background: url(/_blob/abc123) }")
        self.set_shared(["project/deck.css"])
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 0, r.stderr)
        page = self.seen.read_text()
        self.assertIn(".cream { background: url(" + (self.tmp / "img/logo.png").resolve().as_uri() + ")", page)
        self.assertLess(page.index("@page"), page.index(".cream"))
        self.assertLess(page.index(".cream"), page.index("</head>"))

    def test_shared_stylesheet_errors_are_input_errors(self):
        for shared, msg in ((["../outside.css"], "outside the deck root"), (["project/none.css"], "cannot read shared"),
                            ("project/deck.css", "must be a list")):
            with self.subTest(shared=shared):
                self.set_shared(shared)
                r = self.run_it("--assets", str(self.assets))
                self.assertEqual(r.returncode, 2)
                self.assertIn(msg, r.stderr)
                self.assertFalse(self.out.exists())

    def test_speaker_notes_are_an_error_and_render_nothing(self):
        (self.tmp / "deck/project/slides/a.html").write_text('<section>A<aside class="notes"><p>said, not shown</p></aside></section>')
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 2)
        self.assertIn("speaker notes on slides", r.stderr)
        self.assertIn(": a", r.stderr)
        self.assertFalse(self.seen.exists())

    def test_image_only_notes_are_an_error(self):
        (self.tmp / "deck/project/slides/a.html").write_text('<section>A<aside><img src="/_blob/abc123"></aside></section>')
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 2)
        self.assertIn("speaker notes on slides: a", r.stderr.replace(" (put their content on the slide)", ""))

    def test_leaves_no_html_beside_the_pdf(self):
        self.run_it("--assets", str(self.assets))
        self.assertEqual([p.name for p in self.out.parent.iterdir()], ["deck.pdf"])

    def test_unmapped_asset_is_an_error_and_renders_nothing(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 2)
        self.assertIn("/_blob/abc123", r.stderr)
        self.assertFalse(self.seen.exists())

    def test_missing_asset_file_is_an_error(self):
        self.assets.write_text(json.dumps({"/_blob/abc123": "img/nope.png"}))
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr)

    def test_chrome_failure_exits_1_and_drops_a_stale_pdf(self):
        self.out.write_bytes(b"old")
        r = self.run_it("--assets", str(self.assets), fail=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("boom", r.stderr)
        self.assertFalse(self.out.exists())

    def test_bad_deck_shapes_are_input_errors(self):
        deck = self.tmp / "deck/project/deck.json"
        for bad in ({"order": None}, {"order": ["a"], "faces": []}, {"faces": {}}):
            deck.write_text(json.dumps(bad))
            r = self.run_it("--assets", str(self.assets))
            self.assertEqual(r.returncode, 2, (bad, r.stderr))
            self.assertNotIn("Traceback", r.stderr)

    def test_null_asset_value_is_an_input_error(self):
        self.assets.write_text(json.dumps({"/_blob/abc123": None}))
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_non_executable_chrome_exits_1_without_traceback(self):
        self.chrome.chmod(0o644)
        r = self.run_it("--assets", str(self.assets))
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_missing_chrome_is_reported(self):
        r = self.run_it("--assets", str(self.assets), "--chrome", str(self.tmp / "none"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("Chrome not found", r.stderr)


if __name__ == "__main__":
    unittest.main()
