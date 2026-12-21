"""Interaction affordance round: direction A with one rule for what is clickable.

python3 interact.py <out>   writes <out>/I-<screen>-<width>.html (proposed) beside A-*.html (current).

Rule shown: a thick border or a blue underline means interactive; descriptive text never has either.
- Buttons and nav: bordered blocks, 44 px.
- Rows that open something: trailing arrow, hover fills white and underlines the title.
- Inline links: field blue, 2 px underline.
- Status tags and labels: solid fill, no border (descriptive).
- Focus: 3 px field outline, offset 2 px.
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import directions as d  # noqa: E402
from logo import L as LOGOS  # noqa: E402

I_CSS = """
.tag{border:0;padding:5px 8px;background:#E2DCCD}
.tag.new{background:var(--new)}.tag.gap{background:var(--gap)}
code{border:0;background:#E2DCCD;padding:3px 6px}
.st{grid-template-columns:36px 1fr auto 24px;cursor:pointer}
.st::after{content:"→";font:700 18px var(--fd);justify-self:end}
.st.hover{background:var(--surface)}.st.hover .t{text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:3px}
.st.sel::after{color:var(--field-ink)}
.lnk{color:var(--field);font-weight:600;text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:3px}
.focus{outline:3px solid var(--field);outline-offset:2px}
.legend{display:flex;gap:14px;flex-wrap:wrap;align-items:center;padding:12px 16px;border-bottom:3px solid var(--ink);font-size:14px}
.legend b{font-weight:700}
.top .wm{display:flex;align-items:center;gap:10px}.top .wm svg{width:36px;height:36px;flex:none}
.sdl dd .lnk{align-self:center}
"""

LEGEND = ('<div class="legend"><b>Clickable:</b><a class="btn" href="#">Button</a>'
          '<a class="lnk" href="#">Link</a><span>Row →</span>'
          '<b>Descriptive:</b><span class="tag new">New 05.12.</span><span class="tag">In use</span></div>')


def I(screen, w):
    body, css = d.A(screen, w)
    # one row in hover state, so the state is visible in the frame
    body = body.replace('<div class="st"><span class="n">04</span>', '<div class="st hover"><span class="n">04</span>', 1)
    # the rule file becomes a link, not a chip
    src = d.S[d.SLICING]["src"]
    body = body.replace(f'<dd><code>{d.e(src)}</code></dd>', f'<dd><a class="lnk" href="#">{d.e(src)}</a></dd>')
    # focus ring shown on the gap card's button
    body = body.replace('<a class="btn" href="#">Open station</a>', '<a class="btn focus" href="#">Open station</a>', 1)
    body = body.replace('<div class="wm">q-circle</div>', f'<div class="wm">{LOGOS["L3"][2]("it", 36)}q-circle</div>', 1)
    body = body.replace("</header>", "</header>" + LEGEND, 1)
    return body, css + I_CSS


def main(out):
    out = pathlib.Path(out)
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for f in d.FONT_FILES:
        shutil.copy(d.FONTS / f, out / "fonts" / f)
    for sc in d.SCREENS:
        for w in d.WIDTHS:
            for name, fn in (("A", d.A), ("I", I)):
                (out / f"{name}-{sc}-{w}.html").write_text(d.page(fn, sc, w))
    print("tag fill on paper", round(d.contrast("#111111", "#E2DCCD"), 2), "| field link on paper", round(d.contrast(d.T["field"], d.T["paper"]), 2))


if __name__ == "__main__":
    main(sys.argv[1])
