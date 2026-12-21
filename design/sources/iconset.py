"""The icon set (design step 7, BRAND.md § 8): 12 line icons on a 24 px grid.

Stroke 2 px, square caps, mitred joins, no fill, colour from the text (currentColor), so an icon takes the ink of what it
sits on in both themes. Six name the zones of the loop, six name what the wiki holds. Used beside a word, never alone.

python3 iconset.py <out> <design-dir>
  <out> = <design>/icons: writes <name>.svg for each icon and the preview frames icons-<theme>[-1280].html;
  else a flat scratch build: I-<theme>-<w>.html with tokens/ and fonts/ copied beside them.
"""
import html, pathlib, shutil, sys

e = html.escape

# name: (what it names, SVG body on a 24 x 24 grid)
ICONS = {
    "discover":  ("Zone 1, Discover: look for who it is for", '<circle cx="10" cy="10" r="6"/><path d="M14.5 14.5 20 20"/>'),
    "define":    ("Zone 2, Define: the issue", '<path d="M5 3h14v18H5z"/><path d="M9 8h6M9 12h6M9 16h3"/>'),
    "decide":    ("Zone 3, Decide: your yes", '<path d="M3 3h18v18H3z"/><path d="m7.5 12 3 3 6-6.5"/>'),
    "plan":      ("Zone 4, Plan and slice: slices of one issue", '<path d="M3 4h18v4H3zM3 10h12v4H3zM3 16h7v4H3z"/>'),
    "build":     ("Zone 5, Build and land: code", '<path d="M8 6 3 12l5 6M16 6l5 6-5 6M13.5 4l-3 16"/>'),
    "ship":      ("Zone 6, Ship and learn: out to production", '<path d="M4 13v7h16v-7M12 3v12M7 8l5-5 5 5"/>'),
    "idea":      ("Ideas", '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z"/>'),
    "role":      ("Roles", '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2"/>'),
    "handoff":   ("Handoffs", '<path d="M16 3l4 4-4 4M4 7h16M8 13l-4 4 4 4M20 17H4"/>'),
    "decision":  ("Decision logs", '<path d="m3 6 2 2 3-3M11 6.5h10M3 13l2 2 3-3M11 13.5h10M11 20h10"/>'),
    "knowledge": ("Knowledge", '<path d="M3 4h6a3 3 0 0 1 3 3v14a3 3 0 0 0-3-3H3zM21 4h-6a3 3 0 0 0-3 3v14a3 3 0 0 1 3-3h6z"/>'),
    "rules":     ("Rules", '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>'),
}
ZONE_ICONS = ["discover", "define", "decide", "plan", "build", "ship"]
HOLD_ICONS = {"Ideas": "idea", "Roles": "role", "Handoffs": "handoff", "Decision logs": "decision", "Knowledge": "knowledge", "Rules": "rules"}

ATTRS = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square" stroke-linejoin="miter"'


def svg_file(name):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" {ATTRS}>{ICONS[name][1]}</svg>\n'


def icon(name, size=24):
    """Inline icon beside a word: decorative, so hidden from screen readers; the word carries the meaning."""
    return (f'<svg class="qc-ico" viewBox="0 0 24 24" width="{size}" height="{size}" {ATTRS} aria-hidden="true" focusable="false">'
            f'{ICONS[name][1]}</svg>')


CSS = """
/* CO17 icon: 24 px line icon beside a word, ink from the text */
.qc-ico{display:inline-block;flex:none;vertical-align:middle}
"""

SHEET_CSS = """
body{margin:0;background:var(--tw-bg);color:var(--tw-text);font-family:var(--tw-font)}
.pv{padding:24px;max-width:1180px}
.pv h1{font:700 32px/40px var(--tw-font-alt);margin:0 0 6px}.pv p{margin:0 0 20px;color:var(--tw-text-muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));border-top:var(--qc-stroke) solid var(--tw-divider-strong);border-left:var(--qc-stroke) solid var(--tw-divider-strong)}
.cell{border-right:var(--qc-stroke) solid var(--tw-divider-strong);border-bottom:var(--qc-stroke) solid var(--tw-divider-strong);padding:16px;background:var(--tw-surface)}
.cell .sizes{display:flex;align-items:flex-end;gap:18px;margin-bottom:12px}
.cell b{display:block;font:600 15px var(--tw-font);font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.cell span{font-size:14px;color:var(--tw-text-muted)}
.use{margin-top:24px;display:flex;gap:24px;flex-wrap:wrap}
.use div{display:flex;align-items:center;gap:10px;font-weight:600}
"""


def sheet():
    cells = "".join(
        f'<div class="cell"><div class="sizes">{icon(n, 48)}{icon(n, 24)}{icon(n, 16)}</div><b>{e(n)}</b><span>{e(d)}</span></div>'
        for n, (d, _) in ICONS.items())
    use = "".join(f'<div>{icon(n)}{e(w)}</div>' for n, w in
                  [("discover", "Discover"), ("decide", "Decide"), ("role", "Roles"), ("handoff", "Handoffs")])
    return (f'<div class="pv"><h1>Icons</h1><p>{len(ICONS)} line icons, 24 px grid, 2 px stroke, square caps. Shown at 48, 24 and 16 px. '
            'Always beside a word.</p>' f'<div class="grid">{cells}</div><div class="use">{use}</div></div>')


def doc(theme, W, H, pre):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<meta name="frame-size" content="{W} {H}"><title>q-circle icons</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<style>{CSS}{SHEET_CSS}</style></head><body>{sheet()}</body></html>')


WIDTHS = {"390": (390, 844), "1280": (1280, 900)}


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "icons").resolve():
        for n in ICONS:
            (out / f"{n}.svg").write_text(svg_file(n))
        for theme in ("light", "dark"):
            for w, (W, H) in WIDTHS.items():
                (out / (f"icons-{theme}.html" if w == "390" else f"icons-{theme}-{w}.html")).write_text(doc(theme, W, H, "../"))
        return
    for sub in ("tokens", "fonts"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    for theme in ("light", "dark"):
        for w, (W, H) in WIDTHS.items():
            (out / f"I-{theme}-{w}.html").write_text(doc(theme, W, H, ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
