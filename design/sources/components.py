"""Components preview (design builder step 5), built on the token files only.

python3 components.py <out> <design-dir>
  copies tokens/ and fonts/ from <design-dir> into <out>, writes <out>/components.css and the frames
  C-<theme>-<width>.html (theme light or dark; dark is forced with .tw-dark on <html>).
"""
import html, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from icons import svg  # noqa: E402
import json  # noqa: E402

N_STATIONS = len(json.loads((pathlib.Path(__file__).parent / "stations.json").read_text())["S"])   # counted, never typed

e = html.escape
WIDTHS = {"390": (390, 844), "1280": (1280, 900)}

CSS = """/* q-circle components. Built on tokens.css and q-circle-tokens.css only. */
*{box-sizing:border-box;margin:0;padding:0}
/* motion off in shot mode and for readers who ask for less motion; the live pages animate */
html[data-still] *,html[data-still] *::before,html[data-still] *::after{animation:none!important;transition:none!important}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
body{background:var(--tw-bg);color:var(--tw-text);font:400 var(--tw-fs-body)/var(--tw-lh-body) var(--tw-font)}
h1,h2,h3{font-family:var(--tw-font-alt);font-weight:700}
a{color:inherit}
.muted{color:var(--tw-text-muted)}
/* CO01 top bar */
.qc-top{display:grid;grid-template-columns:var(--qc-split) 1fr;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.qc-wm{display:flex;align-items:center;gap:10px;padding:8px 16px;min-height:var(--tw-topbar-h);font:700 20px var(--tw-font-alt);border-right:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface)}
.qc-wm svg{width:36px;height:36px;flex:none}
.qc-nav{display:flex;align-items:stretch;overflow-x:auto}
/* CO02 tab */
.qc-tab{display:flex;align-items:center;padding:0 14px;min-height:var(--tw-topbar-h);font:600 15px var(--tw-font);text-decoration:none;white-space:nowrap;border-right:var(--qc-rule) solid var(--tw-divider-strong)}
.qc-tab:hover,.qc-tab.is-hover{background:var(--tw-surface)}
.qc-tab[aria-current]{background:var(--tw-accent);color:var(--tw-on-accent)}
/* CO03 button */
.qc-btn{display:inline-flex;align-items:center;justify-content:center;min-height:var(--tw-hit);padding:0 16px;border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-bg);font:600 15px var(--tw-font);color:var(--tw-text);text-decoration:none}
.qc-btn:hover,.qc-btn.is-hover{background:var(--tw-surface)}
.qc-btn.primary{background:var(--tw-accent);border-color:var(--tw-accent);color:var(--tw-on-accent)}
:focus-visible,.is-focus{outline:var(--tw-focus-width) solid var(--tw-focus-color);outline-offset:var(--tw-focus-offset)}
/* CO04 link */
.qc-link{color:var(--tw-accent-text);font-weight:600;text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:3px}
/* CO05 tag */
.qc-tag{display:inline-flex;align-items:center;font:600 var(--tw-fs-small)/1 var(--tw-font);padding:5px 8px;background:var(--tw-surface-2);color:var(--tw-text)}
.qc-tag.new{background:var(--tw-info);color:var(--qc-on-status)}.qc-tag.gap{background:var(--tw-warning);color:var(--qc-on-status)}
.qc-tag.done{background:var(--tw-success);color:var(--qc-on-status)}.qc-tag.you{background:var(--qc-role-you);color:var(--qc-on-status)}
/* CO06 zone bar */
.qc-zone{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:10px 16px;background:var(--qc-zone-bg);color:var(--qc-zone-fg);font:700 15px var(--tw-font-alt)}
.qc-zone span{font:400 13px var(--tw-font);color:var(--qc-zone-muted)}
/* CO07 station row */
.qc-row{display:grid;grid-template-columns:36px 1fr auto 24px;gap:10px;align-items:center;padding:12px 16px;min-height:56px;border-top:var(--qc-rule) solid var(--tw-divider-strong);text-decoration:none}
.qc-row::after{content:"\\2192";font:700 18px var(--tw-font-alt);justify-self:end}
.qc-row .n{font:700 15px var(--tw-font-alt)}.qc-row .t{font-weight:600}
.qc-row:hover,.qc-row.is-hover{background:var(--tw-surface)}
.qc-row:hover .t,.qc-row.is-hover .t{text-decoration:underline;text-decoration-thickness:2px;text-underline-offset:3px}
.qc-row[aria-current]{background:var(--tw-accent);color:var(--tw-on-accent)}
.qc-row.is-focus{outline-offset:-5px}
/* CO08 figure tile */
.qc-figs{display:grid;grid-template-columns:repeat(3,1fr);border:var(--qc-stroke) solid var(--tw-divider-strong)}
.qc-fig{padding:20px 16px;border-right:var(--qc-rule) solid var(--tw-divider-strong)}.qc-fig:last-child{border-right:0}
.qc-fig b{display:block;font:700 48px/1 var(--tw-font-alt)}.qc-fig span{font-size:14px;color:var(--tw-text-muted)}
.qc-fig.gap{background:var(--tw-warning);color:var(--qc-on-status)}.qc-fig.gap span{color:var(--qc-on-status)}
/* CO09 detail list */
.qc-dl{display:grid;grid-template-columns:110px 1fr;border-top:var(--qc-rule) solid var(--tw-divider-strong)}
.qc-dl dt,.qc-dl dd{padding:10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}.qc-dl dt{font-weight:600}
.qc-dl dd{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
/* CO10 gap card */
.qc-card{border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface);padding:16px}
.qc-card .h{display:flex;gap:10px;align-items:center;margin-bottom:8px}.qc-card h3{font-size:20px}.qc-card p{margin-bottom:12px}
/* CO11 role swatch */
.qc-role{display:inline-flex;align-items:center;gap:6px;font:500 14px/1.2 var(--tw-font);color:var(--tw-text-2)}
.qc-role i{display:inline-block;width:12px;height:12px;border:var(--qc-rule) solid var(--tw-divider-strong)}
@media (max-width:600px){
 .qc-top{grid-template-columns:1fr}.qc-wm{border-right:0;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
 .qc-fig b{font-size:36px}.qc-dl{grid-template-columns:1fr}.qc-dl dt{border-bottom:0;padding-bottom:0}
}
/* preview sheet only */
.pv{padding:24px 16px;display:grid;gap:28px}.pv section>h2{font-size:18px;margin-bottom:10px}
.pv .id{font:500 13px var(--tw-font);color:var(--tw-text-muted)}
.states{display:flex;gap:14px;flex-wrap:wrap;align-items:center}
.list{border:var(--qc-stroke) solid var(--tw-divider-strong);max-width:560px}
.list .qc-row:first-of-type{border-top:0}
"""


def sheet(theme):
    logo = svg(None, "var(--qc-logo-ring)", size=36).replace("#C2541B", "var(--qc-logo-leg)")
    nav = ('<nav class="qc-nav"><a class="qc-tab" aria-current="page" href="#">The loop</a><a class="qc-tab is-hover" href="#">Gaps</a>'
           '<a class="qc-tab is-focus" href="#">Roles</a><a class="qc-tab" href="#">Get started</a></nav>')
    rows = ('<a class="qc-row" href="#"><span class="n">04</span><span class="t">Issue filed</span><span class="qc-tag">In use</span></a>'
            '<a class="qc-row is-hover" href="#"><span class="n">05</span><span class="t">Triage (hover)</span><span class="qc-tag">In use</span></a>'
            '<a class="qc-row" aria-current="true" href="#"><span class="n">10</span><span class="t">Slicing (selected)</span><span class="qc-tag new">New 05.12.</span></a>'
            '<a class="qc-row is-focus" href="#"><span class="n">11</span><span class="t">Autonomous build (focus)</span><span class="qc-tag new">New 05.12.</span></a>')
    sec = [
        ("CO01 · Top bar", f'<header class="qc-top" style="border:var(--qc-stroke) solid var(--tw-divider-strong)"><div class="qc-wm">{logo}q-circle</div>{nav}</header>'),
        ("CO02 · Tab", '<p class="muted">Shown in the top bar: active (The loop), hover (Gaps), focus (Roles), default (Get started).</p>'),
        ("CO03 · Button", '<div class="states"><a class="qc-btn" href="#">Default</a><a class="qc-btn is-hover" href="#">Hover</a>'
                          '<a class="qc-btn is-focus" href="#">Focus</a><a class="qc-btn primary" href="#">Primary</a></div>'),
        ("CO04 · Link", '<p>The rule lives in <a class="qc-link" href="#">.claude/skills/issue-slicer/SKILL.md</a>; focus: <a class="qc-link is-focus" href="#">app-standard-planning</a>.</p>'),
        ("CO05 · Tag (descriptive)", '<div class="states"><span class="qc-tag">In use</span><span class="qc-tag new">New 05.12.</span>'
                                     '<span class="qc-tag gap">Gap</span><span class="qc-tag done">Closed</span><span class="qc-tag you">You</span></div>'),
        ("CO06 · Zone bar", '<div class="qc-zone" style="max-width:560px">4. Plan and slice<span>Ready to build</span></div>'),
        ("CO07 · Station row", f'<div class="list">{rows}</div>'),
        ("CO08 · Figure tile", '<div class="qc-figs" style="max-width:640px"><div class="qc-fig"><b>' + str(N_STATIONS) + '</b><span>stations</span></div>'
                               '<div class="qc-fig"><b>10</b><span>new 05.12.</span></div><div class="qc-fig gap"><b>1</b><span>open gap</span></div></div>'),
        ("CO09 · Detail list", '<dl class="qc-dl" style="max-width:640px"><dt>Who acts</dt><dd><span class="qc-role"><i style="background:var(--qc-role-architect)"></i>Architect</span>'
                               '<span class="qc-role"><i style="background:var(--qc-role-product)"></i>Product</span></dd>'
                               '<dt>Labels</dt><dd><span class="qc-tag">sliced (status)</span><span class="qc-tag">effort: S|M|L</span></dd>'
                               '<dt>Rule</dt><dd><a class="qc-link" href="#">.claude/skills/issue-slicer/SKILL.md</a></dd></dl>'),
        ("CO10 · Gap card", '<div class="qc-card" style="max-width:560px"><div class="h"><span class="qc-tag gap">Gap</span><h3>Idea arrives</h3></div>'
                            '<p>Ways in are decided; how an idea page in the wiki becomes an issue or a new app is not decided yet.</p><a class="qc-btn" href="#">Open station</a></div>'),
        ("CO11 · Role swatch", '<div class="states">' + "".join(
            f'<span class="qc-role"><i style="background:var(--qc-role-{k})"></i>{n}</span>' for k, n in
            [("you", "You"), ("product", "Product"), ("marketing", "Marketing"), ("architect", "Architect"), ("design", "Design"), ("wiki-agent", "wiki-agent"), ("auto", "Agent / automation")]) + '</div>'),
    ]
    body = "".join(f'<section><h2>{e(t)}</h2>{b}</section>' for t, b in sec)
    return f'<header class="qc-top"><div class="qc-wm">{logo}q-circle</div>{nav.replace(" is-hover", "").replace(" is-focus", "")}</header><div class="pv">{body}</div>'


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    inside = out.resolve().parent == design.resolve()   # design/components: link the real tokens
    pre = "../" if inside else ""
    if not inside:
        for sub in ("tokens", "fonts"):
            shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "components.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, H) in WIDTHS.items():
            cls = ' class="tw-dark"' if theme == "dark" else ' class="tw-light"'
            (out / f"C-{theme}-{w}.html").write_text(
                f'<!DOCTYPE html><html lang="en"{cls}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                f'<meta name="frame-size" content="{W} {H}"><title>q-circle components</title>'
                f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
                f'<link rel="stylesheet" href="components.css"></head><body>{sheet(theme)}</body></html>')


if __name__ == "__main__":
    main(*sys.argv[1:3])
