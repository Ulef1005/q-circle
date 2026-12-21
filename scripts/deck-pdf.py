#!/usr/bin/env python3
"""Render a slide deck kept as files to a PDF, one 1920x1080 page per slide, with headless Chrome.

usage: deck-pdf.py <deck root> <out.pdf> [--assets MAP.json] [--chrome PATH]

The deck root holds project/deck.json (its "order", "faces" and "format.shared": stylesheets such
as project/deck.css, inlined after the page style in order) and project/slides/<id>.html. A slide with
speaker notes (a non-empty <aside>) is an error: everything goes on the slide itself, since a PDF has no notes;
an empty <aside> is dropped. Uploaded assets are referenced as /_blob/<id>; --assets names a JSON file mapping each
/_blob/<id> to a local file (relative to the map file), and a /_blob/ reference left unmapped is an error, so a
PDF never ships with broken images. Chrome: --chrome, else $DECK_PDF_CHROME, else the macOS default path.
Exit 0 written, 1 render failed, 2 bad input."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BLOB = re.compile(r"/_blob/[0-9a-f]+")
NOTES = re.compile(r"<aside\b[^>]*>(.*?)</aside\s*>", re.S | re.I)
MEDIA = re.compile(r"<(img|svg|picture|video|canvas|iframe|object|embed)\b", re.I)  # notes without text
STYLE = """@page { size: 1920px 1080px; margin: 0 }
html, body { margin: 0; padding: 0 }
* { box-sizing: border-box; margin: 0 }
section { width: 1920px; height: 1080px; position: relative; overflow: hidden; break-after: page }
table { border-collapse: collapse; width: 100% }
th, td { padding: 0.35em 0.6em; border-bottom: 1px solid #E7E2D7; text-align: left; vertical-align: top }
th { font-weight: 600 }
ul { padding-left: 1.2em }"""


class Fail(Exception):
    pass


def load_assets(path):
    if path is None:
        return {}
    try:
        raw = json.loads(path.read_text())
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        raise Fail(f"cannot read assets map {path}: {e}")
    if not isinstance(raw, dict) or not all(isinstance(v, str) for v in raw.values()):
        raise Fail(f"assets map {path} must be a JSON object of /_blob/<id> -> file")
    assets = {}
    for blob, file in raw.items():
        local = (path.parent / file).resolve()
        if not local.is_file():
            raise Fail(f"asset for {blob} not found: {local}")
        assets[blob] = local
    return assets


def build_html(root, assets):
    try:
        deck = json.loads((root / "project/deck.json").read_text())
        order = deck["order"]
        faces = deck.get("faces", {})
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as e:
        raise Fail(f"cannot read {root / 'project/deck.json'}: {e}")
    if not isinstance(order, list) or not all(isinstance(s, str) for s in order) or not isinstance(faces, dict):
        raise Fail("deck.json needs \"order\" as a list of slide ids and \"faces\" as an object")
    hrefs = sorted({f["href"] for f in faces.values() if isinstance(f, dict) and "href" in f})
    parts, missing, noted = [], set(), []
    swap = lambda m: assets[m.group()].as_uri() if m.group() in assets else missing.add(m.group()) or m.group()
    fmt = deck.get("format") or {}
    shared = fmt.get("shared", []) if isinstance(fmt, dict) else None
    if not isinstance(shared, list) or not all(isinstance(f, str) for f in shared):
        raise Fail("deck.json \"format.shared\" must be a list of file paths")
    css = []
    base = root.resolve()
    for name in shared:  # stylesheets every slide uses, e.g. project/deck.css
        path = (base / name).resolve()
        if not path.is_relative_to(base):
            raise Fail(f"shared file outside the deck root: {name}")
        try:
            css.append(BLOB.sub(swap, path.read_text()))
        except (OSError, UnicodeError) as e:
            raise Fail(f"cannot read shared file {name}: {e}")
    for sid in order:
        if not re.fullmatch(r"[\w-][\w.-]*", sid):
            raise Fail(f"not a slide id: {sid}")
        try:
            s = (root / f"project/slides/{sid}.html").read_text()
        except (OSError, UnicodeError) as e:
            raise Fail(f"cannot read slide {sid}: {e}")
        if any(re.sub(r"<[^>]*>", "", n).strip() or MEDIA.search(n) for n in NOTES.findall(s)):
            noted.append(sid)
        s = NOTES.sub("", s)
        s = BLOB.sub(swap, s)
        parts.append(s)
    if noted:
        raise Fail("speaker notes on slides (put their content on the slide): " + ", ".join(noted))
    if missing:
        raise Fail("unmapped assets (add them to --assets): " + ", ".join(sorted(missing)))
    links = "".join(f'<link rel="stylesheet" href="{h}">' for h in hrefs)
    return (f'<!doctype html><html><head><meta charset="utf-8"><base href="{root.resolve().as_uri()}/">'
            f"{links}<style>{STYLE}</style>{''.join(f'<style>{c}</style>' for c in css)}"
            f"</head><body>{''.join(parts)}</body></html>")


def render(html, out, chrome):
    out.unlink(missing_ok=True)  # so a stale PDF never passes for this run's output
    with tempfile.TemporaryDirectory(prefix="deck-pdf-") as tmp:
        page = Path(tmp) / "deck.html"
        page.write_text(html)
        r = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            "--allow-file-access-from-files", "--virtual-time-budget=8000",
                            f"--print-to-pdf={out}", page.as_uri()], capture_output=True, text=True)
    if r.returncode != 0 or not out.is_file():
        raise RuntimeError(f"chrome exit {r.returncode}: {r.stderr.strip()[-500:]}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("root", type=Path, help="deck root holding project/deck.json and project/slides/")
    p.add_argument("out", type=Path, help="PDF to write")
    p.add_argument("--assets", type=Path, help="JSON map of /_blob/<id> -> local file")
    p.add_argument("--chrome", default=os.environ.get("DECK_PDF_CHROME", DEFAULT_CHROME))
    a = p.parse_args(argv)
    out = a.out.resolve()
    try:
        html = build_html(a.root, load_assets(a.assets))
    except Fail as e:
        print(f"deck-pdf: {e}", file=sys.stderr)
        return 2
    if not Path(a.chrome).is_file():
        print(f"deck-pdf: Chrome not found at {a.chrome} (use --chrome or DECK_PDF_CHROME)", file=sys.stderr)
        return 2
    try:
        render(html, out, a.chrome)
    except (RuntimeError, OSError) as e:
        print(f"deck-pdf: {e}", file=sys.stderr)
        return 1
    print(out, out.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
