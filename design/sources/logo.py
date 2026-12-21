"""The q-circle logo: a pair of compasses drawing a ring. Needle in the centre, pencil leg out through the ring: a Q.

python3 logo.py <out>   writes <out>/mark-<id>.svg, frames <out>/L<n>-<screen>-<width>.html, and prints contrasts.
python3 logo.py files <design>   writes the committed files in <design>/logo/.
glyph() is the one place the shape is drawn; icons.py, screens.py and components.py take it from here.
"""
import math, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import directions as d  # noqa: E402

ORANGE = {"clay": "#C2541B", "bot": "#E2692A"}


def glyph(ring, leg, small=False):
    """The mark's paths in a 96 box. ring: colour of ring, needle leg and hinge; leg: colour of the pencil leg.
    small (for 16-23 px): heavier strokes, no handle, no hinge pin, a blunt pencil leg."""
    hx, hy, cx, cy, tx, ty = 54, 20, 44, 52, 88, 92          # hinge, ring centre (needle point), pencil point
    out = f'<circle cx="{cx}" cy="{cy}" r="33" fill="none" stroke="{ring}" stroke-width="{12 if small else 9}"/>'
    n, tip = (9, 3) if small else (5, 1)
    out += f'<path d="M{hx - n} {hy}L{hx + n - 1} {hy}L{cx + tip} {cy + 4}L{cx - tip} {cy + 4}Z" fill="{ring}"/>'
    if small:
        return (out + f'<path d="M{hx} {hy}L{tx} {ty}" stroke="{leg}" stroke-width="13"/>'
                f'<circle cx="{hx}" cy="{hy}" r="10" fill="{ring}"/>')
    length = math.hypot(tx - hx, ty - hy)
    ux, uy = (tx - hx) / length, (ty - hy) / length
    px, py = -uy * 5, ux * 5                                  # half the leg's width, across it
    bx, by = tx - ux * 11, ty - uy * 11                       # where the point starts
    pts = [(hx + px, hy + py), (hx - px, hy - py), (bx - px, by - py), (tx, ty), (bx + px, by + py)]
    out += '<path d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + f'Z" fill="{leg}"/>'
    return (out + f'<rect x="{hx - 4}" y="2" width="8" height="12" fill="{ring}"/>'
            f'<circle cx="{hx}" cy="{hy}" r="9" fill="{ring}"/><circle cx="{hx}" cy="{hy}" r="3" fill="{leg}"/>')


def chimney(ink, ring, size=None):
    """The second motif: a factory chimney that blows a smoke ring. For the 404 page only, never as the logo."""
    sz = f' width="{size}" height="{size}"' if size else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"{sz} aria-hidden="true">'
            f'<ellipse cx="58" cy="17" rx="22" ry="11" fill="none" stroke="{ring}" stroke-width="7"/>'
            f'<path d="M24 40H42L46 90H20Z" fill="{ink}"/><path d="M20 34H46V42H20Z" fill="{ink}"/>'
            f'<path d="M46 66L62 56V66L78 56V66L92 58V90H46Z" fill="{ink}"/></svg>')


def mark(frame, x, ground=None, uid="m", size=None, small=False):
    """The mark as one SVG. frame: ring colour, x: pencil leg colour, ground: tile colour or None."""
    tile = f'<rect width="96" height="96" fill="{ground}"/>' if ground else ""
    sz = f' width="{size}" height="{size}"' if size else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"{sz} role="img" aria-label="q-circle">'
            f'<title>q-circle</title>{tile}{glyph(frame, x, small)}</svg>')


INK, PAPER, WHITE, FIELD = d.T["ink"], d.T["paper"], "#FFFFFF", d.T["field"]
O = ORANGE["clay"]
L = {
    "L1": ("White on clay", "The white mark on a clay tile.",
           lambda uid, s=None: mark(WHITE, WHITE, O, uid, s), lambda uid, s=None: mark(WHITE, WHITE, O, uid, s)),
    "L2": ("Orange mark", "The same mark drawn in orange on paper, no tile; white on the black zone bars. Lighter in the top bar; the avatar stays the tile.",
           lambda uid, s=None: mark(O, O, None, uid, s), lambda uid, s=None: mark(WHITE, WHITE, None, uid, s)),
    "L3": ("Ink ring, clay pencil leg", "The ring in ink, only the pencil leg in clay: the leg carries the colour, matching the slab list's black strokes.",
           lambda uid, s=None: mark(INK, O, None, uid, s), lambda uid, s=None: mark(WHITE, O, None, uid, s)),
}

CSS = """
.top .wm{display:flex;align-items:center;gap:10px}.top .wm svg{width:36px;height:36px;flex:none}
.sheet{padding:24px 16px}.sheet h2{font-size:20px;margin:20px 0 10px}
.grounds{display:grid;grid-template-columns:repeat(3,1fr);border:3px solid var(--ink)}
.g{padding:20px;display:flex;gap:18px;align-items:center;flex-wrap:wrap;border-right:3px solid var(--ink)}.g:last-child{border-right:0}
.g.ink{background:var(--ink);color:var(--paper)}.g.field{background:var(--field);color:#fff}.g span{font-weight:600;width:100%}
.sizes{display:flex;gap:24px;align-items:end;flex-wrap:wrap}.sizes figure{margin:0;text-align:center;font-size:13px;color:var(--muted)}
@media (max-width:600px){.grounds{grid-template-columns:1fr}.g{border-right:0;border-bottom:3px solid var(--ink)}.g:last-child{border-bottom:0}}
"""


def frame_top(lid, w):
    on_light = L[lid][2]
    body, css = d.A("line", w)
    body = body.replace('<div class="wm">q-circle</div>', f'<div class="wm">{on_light(lid + "t", 36)}q-circle</div>', 1)
    return body, css


def frame_sheet(lid, w):
    _, _, on_light, on_dark = L[lid]
    top = f'<header class="top"><div class="wm">{on_light(lid + "h", 36)}q-circle</div><nav>{d.nav("loop")}</nav></header>'
    sizes = "".join(f'<figure>{on_light(f"{lid}s{s}", s)}<figcaption>{s}</figcaption></figure>' for s in (16, 24, 32, 64, 128))
    grounds = (f'<div class="grounds"><div class="g"><span>Paper</span>{on_light(lid + "p", 64)}</div>'
               f'<div class="g ink"><span>Ink bar</span>{on_dark(lid + "i", 64)}</div>'
               f'<div class="g field"><span>Field blue</span>{on_dark(lid + "b", 64)}</div></div>')
    return (top + f'<div class="sheet"><h2>Sizes</h2><div class="sizes">{sizes}</div><h2>On every ground</h2>{grounds}</div>', "")


def page(body, css, w):
    W, H = d.WIDTHS[w]
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<meta name="frame-size" content="{W} {H}"><title>q-circle</title><style>{d.BASE_CSS}{d.A_CSS}{CSS}{css}</style></head>'
            f'<body>{body}</body></html>')


def main(out):
    out = pathlib.Path(out)
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for f in d.FONT_FILES:
        shutil.copy(d.FONTS / f, out / "fonts" / f)
    for lid in L:
        for w in d.WIDTHS:
            b, c = frame_top(lid, w)
            (out / f"{lid}-line-{w}.html").write_text(page(b, c, w))
            b, c = frame_sheet(lid, w)
            (out / f"{lid}-sheet-{w}.html").write_text(page(b, c, w))
        (out / f"mark-{lid}.svg").write_text(L[lid][2](lid))
    for name, c in ORANGE.items():
        print(f"orange {name} {c}: on paper {d.contrast(c, PAPER):.2f}, white on it {d.contrast(WHITE, c):.2f}, on ink {d.contrast(c, INK):.2f}")


def files(design):
    out = pathlib.Path(design) / "logo"
    for name, ring, small in (("mark-on-light", INK, False), ("mark-on-dark", WHITE, False),
                              ("mark-small", INK, True), ("mark-small-on-dark", WHITE, True)):
        (out / f"{name}.svg").write_text(mark(ring, O, small=small) + "\n")


if __name__ == "__main__":
    files(sys.argv[2]) if sys.argv[1] == "files" else main(sys.argv[1])
