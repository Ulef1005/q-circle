"""The q-circle app token layer: one source for design/tokens/q-circle-tokens.css and .json.

    python3 tokens.py write <design-dir>   write the CSS and JSON layer and print the contrast table
    python3 tokens.py check <design-dir>   exit 1 if the files differ from this source or a text pair fails

The layer loads after the neutral base copy (tokens/tokens.css) and redefines its colour roles light and dark,
the type families and scale, and the focus ring. Brand roles carry the qc- prefix. Standard library only.
"""
import json, pathlib, sys

# Colour roles, light and dark. Each named for its job.
COLOUR = {
    # ground and ink
    "tw-bg":             ("#F4EFE4", "#111111"),   # paper
    "tw-surface":        ("#FFFFFF", "#1C1B19"),
    "tw-surface-2":      ("#E2DCCD", "#2E2C28"),   # tag and chip fill
    "tw-divider":        ("#CFC8B8", "#3A3733"),   # hairline
    "tw-divider-strong": ("#111111", "#F4EFE4"),   # the slab strokes
    "tw-text":           ("#111111", "#F4EFE4"),
    "tw-text-2":         ("#2B2B2B", "#D9D4C7"),
    "tw-text-muted":     ("#57534C", "#A8A296"),
    "tw-text-faint":     ("#57534C", "#A8A296"),
    # field blue: selected, active tab, primary button, links
    "tw-accent":         ("#2B3FB5", "#3346C8"),   # fill
    "tw-accent-soft":    ("#DCE0F5", "#1E2550"),
    "tw-accent-text":    ("#2B3FB5", "#9AA7FF"),   # link text
    "tw-on-accent":      ("#FFFFFF", "#FFFFFF"),
    # status fills, ink text on them in both themes
    "tw-info":           ("#6CC9DD", "#6CC9DD"),   # new
    "tw-info-soft":      ("#DDF2F7", "#173A42"),
    "tw-warning":        ("#F5C518", "#F5C518"),   # gap
    "tw-warning-soft":   ("#FBEFC0", "#3D3410"),
    "tw-success":        ("#A8D08D", "#A8D08D"),   # done, closed
    "tw-success-soft":   ("#E5F1DC", "#253320"),
    "tw-danger":         ("#B3261E", "#FF8A80"),   # errors only
    "tw-danger-soft":    ("#F6DAD7", "#3F1A17"),
    "tw-scrim":          ("rgba(17, 17, 17, 0.40)", "rgba(0, 0, 0, 0.60)"),
    "tw-toast-bg":       ("#111111", "#F4EFE4"),
    "tw-toast-fg":       ("#F4EFE4", "#111111"),
    "tw-focus-color":    ("#2B3FB5", "#9AA7FF"),
    # data
    "tw-viz-ac":         ("#111111", "#F4EFE4"),
    "tw-viz-py":         ("#8C877C", "#8C877C"),
    "tw-viz-n1":         ("#CFC8B8", "#3A3733"),
    "tw-viz-n2":         ("#57534C", "#A8A296"),
    # brand (qc-)
    "qc-on-status":      ("#111111", "#111111"),   # text on new, gap, done, role fills
    "qc-zone-bg":        ("#111111", "#2E2C28"),   # zone bars
    "qc-zone-fg":        ("#F4EFE4", "#F4EFE4"),
    "qc-zone-muted":     ("#D9D4C7", "#C9C3B6"),
    "qc-logo-ring":     ("#111111", "#FFFFFF"),
    "qc-logo-leg":         ("#C2541B", "#C2541B"),
    "qc-role-you":       ("#EE6FDA", "#EE6FDA"),   # your role, the human in the loop
    "qc-role-product":   ("#6CC9DD", "#6CC9DD"),
    "qc-role-marketing": ("#C9B6F0", "#C9B6F0"),
    "qc-role-architect": ("#A8D08D", "#A8D08D"),
    "qc-role-wiki-agent": ("#F5C518", "#F5C518"),
    "qc-role-design":    ("#F4A77A", "#F4A77A"),
    "qc-role-auto":      ("#D9D4C7", "#D9D4C7"),
}

# Non-colour overrides of the base (base value in the comment) and brand structure.
OTHER = {
    "tw-font":       ("'Radio Canada', system-ui, sans-serif", "-apple-system, system-ui, sans-serif"),
    "tw-font-alt":   ("'Radio Canada Big', system-ui, sans-serif", "var(--tw-font)"),
    "tw-fs-display": ("44px", "34px"), "tw-lh-display": ("46px", "40px"),
    "tw-fs-h1":      ("34px", "28px"), "tw-lh-h1":      ("38px", "34px"),
    "tw-fs-body":    ("16px", "17px"), "tw-lh-body":    ("24px", "27px"),
    "tw-fs-small":   ("13px", "14px"), "tw-lh-small":   ("18px", "20px"),
    "tw-focus-width": ("3px", "2px"),
    "tw-topbar-h":   ("52px", "52px"),
    "qc-stroke":     ("3px", None),    # outer slab strokes, zone and page edges
    "qc-rule":       ("2px", None),    # row and table rules, button and tab borders
    "qc-split":      ("38%", None),    # list column at wide sizes
}

# Text pairs that must pass 4.5:1 (or 3:1 for graphics), checked in both themes.
PAIRS = [("tw-text", "tw-bg", 4.5), ("tw-text", "tw-surface", 4.5), ("tw-text-muted", "tw-bg", 4.5),
         ("tw-text-muted", "tw-surface", 4.5), ("tw-text", "tw-surface-2", 4.5), ("tw-accent-text", "tw-bg", 4.5),
         ("tw-accent-text", "tw-surface", 4.5), ("tw-on-accent", "tw-accent", 4.5), ("qc-on-status", "tw-info", 4.5),
         ("qc-on-status", "tw-warning", 4.5), ("qc-on-status", "tw-success", 4.5), ("qc-on-status", "qc-role-you", 4.5),
         ("tw-danger", "tw-bg", 4.5), ("qc-zone-fg", "qc-zone-bg", 4.5), ("qc-zone-muted", "qc-zone-bg", 4.5),
         ("tw-focus-color", "tw-bg", 3.0), ("tw-divider-strong", "tw-bg", 3.0), ("qc-logo-leg", "tw-bg", 3.0),
         ("qc-logo-ring", "tw-bg", 3.0)]


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def table():
    rows = []
    for fg, bg, need in PAIRS:
        for t, i in (("light", 0), ("dark", 1)):
            r = contrast(COLOUR[fg][i], COLOUR[bg][i])
            rows.append((fg, bg, t, round(r, 2), need, r >= need))
    return rows


def block(i):
    lines = [f"  --{k}: {v[i]};" for k, v in COLOUR.items()]
    return "\n".join(lines)


def css():
    other = "\n".join(f"  --{k}: {v};{'  /* base: ' + b + ' */' if b else ''}" for k, (v, b) in OTHER.items())
    font = ("@font-face { font-family: 'Radio Canada Big'; font-style: normal; font-weight: 400 700; font-display: swap;\n"
            "  src: url('../fonts/radio-canada-big-latin-wght-normal.woff2') format('woff2'); }\n"
            "@font-face { font-family: 'Radio Canada'; font-style: normal; font-weight: 300 700; font-display: swap;\n"
            "  src: url('../fonts/radio-canada-latin-wght-normal.woff2') format('woff2'); }\n\n")
    return ("/* q-circle app token layer. Generated by design/sources/tokens.py; never edited by hand.\n"
            "   Loads after tokens.css (the neutral base copy). Light by default; dark by prefers-color-scheme\n"
            "   unless .tw-light is on <html>; .tw-dark and .tw-light force a subtree. */\n\n" + font +
            f":root {{\n{block(0)}\n{other}\n}}\n\n"
            f"@media (prefers-color-scheme: dark) {{\n  :root:not(.tw-light) {{\n{block(1).replace(chr(10), chr(10) + '  ').replace('  --', '    --', 1)}\n  }}\n}}\n\n"
            f".tw-dark {{\n{block(1)}\n}}\n\n.tw-light {{\n{block(0)}\n}}\n")


def jsn():
    return json.dumps({"name": "q-circle", "colour": {k: {"light": v[0], "dark": v[1]} for k, v in COLOUR.items()},
                       "other": {k: v for k, (v, _) in OTHER.items()},
                       "contrast": [{"fg": a, "bg": b, "theme": t, "ratio": r, "min": n} for a, b, t, r, n, _ in table()]},
                      indent=2) + "\n"


def main(mode, design):
    tok = pathlib.Path(design) / "tokens"
    files = {tok / "q-circle-tokens.css": css(), tok / "q-circle-tokens.json": jsn()}
    bad = [r for r in table() if not r[5]]
    if mode == "write":
        tok.mkdir(parents=True, exist_ok=True)
        for p, t in files.items():
            p.write_text(t)
        for fg, bg, t, r, n, ok in table():
            print(f"{'ok  ' if ok else 'FAIL'} {fg} on {bg} ({t}): {r}:1 (min {n})")
    else:
        stale = [p.name for p, t in files.items() if not p.is_file() or p.read_text() != t]
        if stale:
            print("q-circle tokens out of step with design/sources/tokens.py:", ", ".join(stale))
        for fg, bg, t, r, n, _ in bad:
            print(f"contrast FAIL {fg} on {bg} ({t}): {r}:1, needs {n}")
        if stale or bad:
            sys.exit(1)
        print(f"q-circle tokens OK ({len(COLOUR)} colour roles, {len(table())} contrast pairs)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
