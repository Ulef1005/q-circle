"""Design directions, round 1 (design builder step 3): three directions x three screens x two widths, light only.

python3 directions.py <out-dir>   writes <out-dir>/<DIR>-<screen>-<width>.html and fonts/, prints the contrast table.
Content comes from stations.json (taken from the App Idea Lifecycle page); no third-party images.
"""
import html, json, pathlib, shutil, sys

HERE = pathlib.Path(__file__).parent
DATA = json.loads((HERE / "stations.json").read_text())
S, Z, R = DATA["S"], DATA["Z"], DATA["R"]
FONTS = pathlib.Path(__file__).resolve().parent.parent / "fonts"
FONT_FILES = ["radio-canada-big-latin-wght-normal.woff2", "radio-canada-latin-wght-normal.woff2"]
WIDTHS = {"390": (390, 844), "1280": (1280, 900)}

T = {  # tokens, light: each named for its job
    "paper": "#F4EFE4", "surface": "#FFFFFF", "ink": "#111111", "ink-2": "#2B2B2B", "muted": "#57534C",
    "hair": "#CFC8B8", "field": "#2B3FB5", "field-ink": "#FFFFFF",
    "gap": "#F5C518", "new": "#6CC9DD", "you": "#EE6FDA", "on-accent": "#111111",
}
ROLE_COL = {"you": "#EE6FDA", "product": "#6CC9DD", "marketing": "#C9B6F0", "architect": "#A8D08D",
            "app": "#FFFFFF", "auto": "#D9D4C7", "wa": "#F5C518"}
STATUS = {"ok": ("In use", "surface"), "new": ("New 05.12.", "new"), "gap": ("Gap", "gap")}


def lum(hexc):
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = [("ink", "paper"), ("muted", "paper"), ("ink", "surface"), ("muted", "surface"), ("field-ink", "field"),
         ("on-accent", "gap"), ("on-accent", "new"), ("on-accent", "you"), ("field", "paper")]

e = html.escape
BASE_CSS = """
@font-face{font-family:'Radio Canada Big';src:url(fonts/radio-canada-big-latin-wght-normal.woff2) format('woff2');font-weight:400 700}
@font-face{font-family:'Radio Canada';src:url(fonts/radio-canada-latin-wght-normal.woff2) format('woff2');font-weight:300 700}
:root{%s;--fd:'Radio Canada Big',system-ui,sans-serif;--fb:'Radio Canada',system-ui,sans-serif}
*{box-sizing:border-box;margin:0;padding:0}
*,*::before,*::after{animation:none!important;transition:none!important}
body{background:var(--paper);color:var(--ink);font:400 16px/1.5 var(--fb)}
h1,h2,h3,.wm{font-family:var(--fd)}
a{color:inherit}
.tag{display:inline-flex;align-items:center;gap:6px;font:600 13px/1 var(--fb);padding:5px 8px;border:2px solid var(--ink);background:var(--surface);color:var(--on-accent)}
.tag.new{background:var(--new)}.tag.gap{background:var(--gap)}.tag.you{background:var(--you)}
.sw{display:inline-block;width:12px;height:12px;border:2px solid var(--ink)}
.role{display:inline-flex;align-items:center;gap:6px;font:500 14px/1.2 var(--fb);color:var(--ink-2)}
.muted{color:var(--muted)}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 16px;border:2px solid var(--ink);background:var(--surface);font:600 15px var(--fb);color:var(--ink);text-decoration:none}
.btn.primary{background:var(--field);color:var(--field-ink);border-color:var(--field)}
""" % ";".join(f"--{k}:{v}" for k, v in T.items())


def role_tag(k):
    return f'<span class="role"><span class="sw" style="background:{ROLE_COL[k]}"></span>{e(R[k][0])}</span>'


def status_tag(s):
    name, cls = STATUS[s]
    return f'<span class="tag {cls if cls != "surface" else ""}">{e(name)}</span>'


def counts():
    return {k: sum(1 for x in S if x["s"] == k) for k in STATUS}


SLICING = next(i for i, x in enumerate(S) if x["t"] == "Slicing")
GAPS_OPEN = [x for x in S if x.get("gap")]
CLOSED = ["Who builds agent-buildable issues", "ready retired: sliced means build it", "Did it do its job? Checked at the gate",
          "Prod recorded on each issue", "Personas with role names"]


def nav(active):
    items = [("loop", "The loop"), ("gaps", "Gaps"), ("roles", "Roles"), ("start", "Get started")]
    return "".join(f'<a class="nv{" on" if k == active else ""}" href="#">{e(t)}</a>' for k, t in items)


def figures():
    c = counts()
    return (f'<div class="fig"><b>{len(S)}</b><span>stations</span></div>'
            f'<div class="fig"><b>{c["new"]}</b><span>new 05.12.</span></div>'
            f'<div class="fig gapfig"><b>{len(GAPS_OPEN)}</b><span>open gap</span></div>')


def station_detail(i, h="h2"):
    x = S[i]
    labels = "".join(f'<code>{e(l)}</code>' for l in x["l"]) or '<span class="muted">none</span>'
    return (f'<div class="kick">Station {i + 1} of {len(S)} · {e(Z[x["z"]][0])}</div>'
            f'<{h} class="sttl">{e(x["t"])}</{h}>'
            f'<div class="srow">{status_tag(x["s"])}<span class="muted">{e(x["w"])}</span></div>'
            f'<p class="sdesc">{e(x["d"])}</p>'
            f'<dl class="sdl"><dt>Who acts</dt><dd>{"".join(role_tag(r) for r in x["r"])}</dd>'
            f'<dt>Labels</dt><dd class="lbl">{labels}</dd>'
            f'<dt>Rule</dt><dd><code>{e(x["src"])}</code></dd></dl>')


def gaps_body():
    out = '<p class="lead">One gap is open. Five were closed on 05.12.</p><h2 class="sec">Open</h2>'
    for x in GAPS_OPEN:
        out += (f'<article class="gapc"><div class="gh"><span class="tag gap">Gap</span><h3>{e(x["t"])}</h3></div>'
                f'<p>{e(x["gap"])}</p><a class="btn" href="#">Open station</a></article>')
    out += '<h2 class="sec">Closed 05.12.</h2><ol class="closed">'
    out += "".join(f'<li><span class="tag">Closed</span>{e(c)}</li>' for c in CLOSED) + "</ol>"
    return out


# ---------- Direction A: Slab list (Raster structure, thick strokes) ----------
A_CSS = """
.top{display:grid;grid-template-columns:38% 1fr;border-bottom:3px solid var(--ink)}
.top .wm{padding:14px 16px;font-weight:700;font-size:20px;border-right:3px solid var(--ink);background:var(--surface)}
.top nav{display:flex;align-items:stretch;overflow:hidden}
.nv{display:flex;align-items:center;padding:0 14px;min-height:52px;text-decoration:none;font-weight:600;font-size:15px;border-right:2px solid var(--ink)}
.nv.on{background:var(--field);color:var(--field-ink)}
.hero{display:grid;grid-template-columns:38% 1fr;border-bottom:3px solid var(--ink)}
.hero h1{padding:28px 16px;font-size:44px;line-height:1.05;font-weight:700;border-right:3px solid var(--ink)}
.figs{display:grid;grid-template-columns:repeat(3,1fr)}
.fig{padding:20px 16px;border-right:2px solid var(--ink)}.fig:last-child{border-right:0}
.fig b{display:block;font:700 48px/1 var(--fd)}.fig span{font-size:14px;color:var(--muted)}
.gapfig{background:var(--gap)}.gapfig span{color:var(--on-accent)}
.wrap{display:grid;grid-template-columns:38% 1fr}
.zone{border-bottom:3px solid var(--ink)}
.zh{display:flex;justify-content:space-between;align-items:baseline;padding:10px 16px;background:var(--ink);color:var(--paper);font:700 15px var(--fd)}
.zh span{font:400 13px var(--fb);color:#D9D4C7}
.st{display:grid;grid-template-columns:36px 1fr auto;gap:10px;align-items:center;padding:12px 16px;border-top:2px solid var(--ink);min-height:56px}
.st:first-of-type{border-top:0}
.st .n{font:700 15px var(--fd)}.st .t{font-weight:600}
.st.sel{background:var(--field);color:var(--field-ink)}.st.sel .tag{border-color:var(--field-ink)}
.side{border-left:3px solid var(--ink);padding:24px}
.kick{font-size:13px;font-weight:600;color:var(--muted);margin-bottom:6px}
.sttl{font-size:34px;line-height:1.1;margin-bottom:12px}
.srow{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:16px}
.sdesc{max-width:62ch;margin-bottom:18px}
.sdl{display:grid;grid-template-columns:110px 1fr;border-top:2px solid var(--ink)}
.sdl dt,.sdl dd{padding:10px 0;border-bottom:2px solid var(--ink)}.sdl dt{font-weight:600}
.sdl dd{display:flex;gap:12px;flex-wrap:wrap}
code{font:500 13px ui-monospace,monospace;background:var(--surface);border:2px solid var(--ink);padding:2px 6px}
.page{padding:24px 16px;max-width:880px}
.lead{font-size:20px;margin-bottom:20px}.sec{font-size:22px;margin:24px 0 10px}
.gapc{border:3px solid var(--ink);background:var(--surface);padding:16px;margin-bottom:12px}
.gh{display:flex;gap:10px;align-items:center;margin-bottom:8px}.gh h3{font-size:20px}
.gapc p{margin-bottom:12px}
.closed{list-style:none;border-top:2px solid var(--ink)}
.closed li{display:flex;gap:12px;align-items:center;padding:12px 0;border-bottom:2px solid var(--ink)}
@media (max-width:600px){
 .top{grid-template-columns:1fr}.top .wm{border-right:0;border-bottom:3px solid var(--ink)}
 .top nav{overflow-x:auto}.nv{white-space:nowrap}
 .hero,.wrap{grid-template-columns:1fr}.hero h1{border-right:0;border-bottom:3px solid var(--ink);font-size:36px}
 .fig b{font-size:36px}.side{border-left:0;padding:20px 16px}.sttl{font-size:28px}
 .sdl{grid-template-columns:1fr}.sdl dt{border-bottom:0;padding-bottom:0}
}
"""


def a_line_list(sel=None):
    out = ""
    for zi, (zn, zs) in enumerate(Z):
        out += f'<section class="zone"><div class="zh">{zi + 1}. {e(zn)}<span>{e(zs)}</span></div>'
        for i, x in enumerate(S):
            if x["z"] != zi:
                continue
            out += (f'<div class="st{" sel" if i == sel else ""}"><span class="n">{i + 1:02d}</span>'
                    f'<span class="t">{e(x["t"])}</span><span>{status_tag(x["s"])}{" " + status_tag("gap") if x.get("gap") else ""}</span></div>')
        out += "</section>"
    return out


def A(screen, w):
    top = f'<header class="top"><div class="wm">q-circle</div><nav>{nav("gaps" if screen == "gaps" else "loop")}</nav></header>'
    if screen == "line":
        body = (f'<section class="hero"><h1>From idea to shipped issue</h1><div class="figs">{figures()}</div></section>'
                f'<div class="wrap"><div>{a_line_list(SLICING if w == "1280" else None)}</div>'
                + (f'<aside class="side">{station_detail(SLICING)}</aside>' if w == "1280" else "") + "</div>")
    elif screen == "station":
        body = (f'<div class="wrap"><div>{a_line_list(SLICING)}</div><aside class="side">{station_detail(SLICING, "h1")}</aside></div>'
                if w == "1280" else f'<div class="side">{station_detail(SLICING, "h1")}</div>')
    else:
        body = f'<div class="page"><h1 class="sttl">Gaps</h1>{gaps_body()}</div>'
    return top + body, A_CSS


# ---------- Direction B: Board (zones as columns of block cards) ----------
B_CSS = """
.top{display:flex;justify-content:space-between;align-items:center;padding:12px 20px;border-bottom:3px solid var(--ink);background:var(--surface)}
.wm{font-weight:700;font-size:22px;padding:6px 10px;border:3px solid var(--ink);background:var(--paper)}
.top nav{display:flex;gap:8px}
.nv{display:inline-flex;align-items:center;min-height:44px;padding:0 12px;border:2px solid var(--ink);text-decoration:none;font-weight:600;font-size:14px;background:var(--surface)}
.nv.on{background:var(--field);color:var(--field-ink);border-color:var(--field)}
.hero{padding:28px 20px 20px;display:flex;gap:24px;align-items:end;justify-content:space-between;flex-wrap:wrap}
.hero h1{font-size:52px;line-height:1;max-width:12ch}
.figs{display:flex;gap:10px}
.fig{border:3px solid var(--ink);background:var(--surface);padding:10px 14px;min-width:96px}
.fig b{display:block;font:700 34px/1 var(--fd)}.fig span{font-size:13px}
.gapfig{background:var(--gap)}
.board{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;padding:0 20px 24px}
.col{display:flex;flex-direction:column;gap:10px}
.colh{border:3px solid var(--ink);background:var(--ink);color:var(--paper);padding:10px}
.colh b{display:block;font:700 16px var(--fd)}.colh span{font-size:13px;color:#D9D4C7}
.card{border:3px solid var(--ink);background:var(--surface);padding:10px;min-height:44px;display:flex;flex-direction:column;gap:8px}
.card .t{font-weight:600;font-size:15px;line-height:1.25}
.card .n{font:700 13px var(--fd);color:var(--muted)}
.card.new{background:var(--new)}.card.gap{background:var(--gap)}.card.new .n,.card.gap .n{color:var(--on-accent)}
.card.sel{outline:4px solid var(--field);outline-offset:2px}
.card .tag{align-self:flex-start}
.panel{margin:0 20px 24px;border:3px solid var(--ink);background:var(--surface);padding:24px;display:grid;grid-template-columns:1fr 1fr;gap:24px}
.kick{font-size:13px;font-weight:600;color:var(--muted);margin-bottom:6px}
.sttl{font-size:36px;line-height:1.1;margin-bottom:12px}
.srow{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:16px}
.sdesc{margin-bottom:16px}
.sdl dt{font-weight:700;font-size:13px;margin-top:12px}.sdl dd{display:flex;gap:10px;flex-wrap:wrap;margin-top:6px}
code{font:500 13px ui-monospace,monospace;background:var(--paper);border:2px solid var(--ink);padding:2px 6px}
.page{padding:24px 20px;max-width:960px}
.lead{font-size:20px;margin-bottom:16px}.sec{font-size:22px;margin:24px 0 10px}
.gapc{border:3px solid var(--ink);background:var(--gap);padding:16px;margin-bottom:12px}
.gh{display:flex;gap:10px;align-items:center;margin-bottom:8px}.gh h3{font-size:20px}.gapc p{margin-bottom:12px}
.closed{list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.closed li{border:3px solid var(--ink);background:var(--surface);padding:12px;display:flex;flex-direction:column;gap:8px;font-weight:600}
.closed .tag{align-self:flex-start}
@media (max-width:600px){
 .top{flex-direction:column;align-items:stretch;gap:10px;padding:12px 16px}.top nav{overflow-x:auto}.nv{white-space:nowrap}
 .hero{padding:20px 16px}.hero h1{font-size:40px}
 .board{grid-template-columns:1fr;padding:0 16px 20px}.col{display:grid;grid-template-columns:1fr 1fr;gap:8px}.colh{grid-column:1/-1}
 .panel{grid-template-columns:1fr;margin:0 16px 20px;padding:16px}.sttl{font-size:30px}.page{padding:20px 16px}
}
"""


def b_board(sel=None):
    out = '<div class="board">'
    for zi, (zn, zs) in enumerate(Z):
        out += f'<div class="col"><div class="colh"><b>{zi + 1}. {e(zn)}</b><span>{e(zs)}</span></div>'
        for i, x in enumerate(S):
            if x["z"] == zi:
                out += (f'<div class="card {x["s"]}{" sel" if i == sel else ""}"><span class="n">{i + 1:02d}</span>'
                        f'<span class="t">{e(x["t"])}</span>{status_tag("gap") if x.get("gap") else ""}</div>')
        out += "</div>"
    return out + "</div>"


def B(screen, w):
    top = f'<header class="top"><div class="wm">q-circle</div><nav>{nav("gaps" if screen == "gaps" else "loop")}</nav></header>'
    if screen == "line":
        body = f'<section class="hero"><h1>From idea to shipped issue</h1><div class="figs">{figures()}</div></section>{b_board()}'
    elif screen == "station":
        d = station_detail(SLICING, "h1")
        cut = d.index('<dl')
        body = (f'<div class="panel"><div>{d[:cut]}</div><div>{d[cut:]}</div></div>'
                + (b_board(SLICING) if w == "1280" else ""))
    else:
        body = f'<div class="page"><h1 class="sttl">Gaps</h1>{gaps_body()}</div>'
    return top + body, B_CSS


# ---------- Direction C: Track (the loop as a numbered stepper) ----------
C_CSS = """
.top{display:flex;align-items:center;gap:20px;padding:0 20px;border-bottom:3px solid var(--ink);min-height:60px}
.wm{font-weight:700;font-size:22px}
.wm i{font-style:normal;display:inline-block;width:14px;height:14px;background:var(--field);margin-right:8px;vertical-align:1px}
.top nav{display:flex;margin-left:auto}
.nv{display:flex;align-items:center;min-height:60px;padding:0 14px;text-decoration:none;font-weight:600;font-size:15px;border-bottom:5px solid transparent}
.nv.on{border-bottom-color:var(--field)}
.hero{padding:32px 20px 8px}
.hero h1{font-size:56px;line-height:1;margin-bottom:16px}
.figs{display:flex;gap:28px;border-top:3px solid var(--ink);padding-top:12px}
.fig b{font:700 30px/1 var(--fd);margin-right:6px}.fig span{font-size:14px;color:var(--muted)}
.gapfig b{background:var(--gap);padding:0 6px;border:2px solid var(--ink)}
.track{padding:20px}
.zrow{display:grid;grid-template-columns:200px 1fr;border-top:3px solid var(--ink);padding:16px 0}
.zl b{display:block;font:700 18px var(--fd)}.zl span{font-size:13px;color:var(--muted)}
.stops{display:flex;flex-wrap:wrap;align-items:flex-start;position:relative}
.stop{display:flex;flex-direction:column;align-items:flex-start;gap:8px;width:150px;position:relative;padding-right:16px}
.stop::before{content:"";position:absolute;top:22px;left:44px;right:0;height:4px;background:var(--ink)}
.stop:last-child::before{display:none}
.sq{width:44px;height:44px;border:3px solid var(--ink);background:var(--surface);display:grid;place-items:center;font:700 16px var(--fd);position:relative;z-index:1}
.stop.new .sq{background:var(--new)}.stop.gap .sq{background:var(--gap)}
.stop.sel .sq{background:var(--field);color:var(--field-ink);border-color:var(--field)}
.stop .t{font-weight:600;font-size:14px;line-height:1.25}
.legend{display:flex;gap:10px;flex-wrap:wrap;padding:0 20px}
.card{margin:8px 20px 24px;border:3px solid var(--ink);background:var(--surface);padding:24px}
.kick{font-size:13px;font-weight:600;color:var(--muted);margin-bottom:6px}
.sttl{font-size:36px;line-height:1.1;margin-bottom:12px}
.srow{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:16px}
.sdesc{max-width:66ch;margin-bottom:16px}
.sdl{display:grid;grid-template-columns:120px 1fr;gap:10px 16px}.sdl dt{font-weight:700}.sdl dd{display:flex;gap:10px;flex-wrap:wrap}
code{font:500 13px ui-monospace,monospace;background:var(--paper);border:2px solid var(--ink);padding:2px 6px}
.page{padding:24px 20px;max-width:900px}
.lead{font-size:20px;margin-bottom:16px}.sec{font-size:22px;margin:24px 0 10px}
.gapc{border-left:10px solid var(--gap);border-top:3px solid var(--ink);border-right:3px solid var(--ink);border-bottom:3px solid var(--ink);background:var(--surface);padding:16px;margin-bottom:12px}
.gh{display:flex;gap:10px;align-items:center;margin-bottom:8px}.gh h3{font-size:20px}.gapc p{margin-bottom:12px}
.closed{list-style:none;counter-reset:c}
.closed li{display:flex;gap:12px;align-items:center;padding:12px 0;border-bottom:2px solid var(--hair)}
.sstep{padding:16px 20px;display:flex;gap:10px;align-items:center;border-bottom:3px solid var(--ink)}
@media (max-width:600px){
 .top{padding:0 16px;flex-wrap:wrap}.top nav{margin-left:0;width:100%;overflow-x:auto;border-top:2px solid var(--ink)}.nv{min-height:48px;white-space:nowrap}
 .hero{padding:24px 16px 4px}.hero h1{font-size:40px}.figs{gap:16px}
 .track{padding:12px 16px}.zrow{grid-template-columns:1fr;gap:12px}
 .stops{flex-direction:column}.stop{flex-direction:row;align-items:center;width:100%;padding:0 0 12px}
 .stop::before{top:44px;left:20px;width:4px;height:12px;right:auto}
 .card{margin:8px 16px 20px;padding:16px}.sttl{font-size:30px}.sdl{grid-template-columns:1fr}.page{padding:20px 16px}
}
"""


def c_track(sel=None):
    out = '<div class="track">'
    for zi, (zn, zs) in enumerate(Z):
        out += f'<div class="zrow"><div class="zl"><b>{zi + 1}. {e(zn)}</b><span>{e(zs)}</span></div><div class="stops">'
        for i, x in enumerate(S):
            if x["z"] == zi:
                out += (f'<div class="stop {x["s"]}{" sel" if i == sel else ""}"><span class="sq">{i + 1}</span>'
                        f'<span class="t">{e(x["t"])}</span>{status_tag("gap") if x.get("gap") else ""}</div>')
        out += "</div></div>"
    return out + "</div>"


def C(screen, w):
    top = f'<header class="top"><div class="wm"><i></i>q-circle</div><nav>{nav("gaps" if screen == "gaps" else "loop")}</nav></header>'
    legend = f'<div class="legend">{status_tag("ok")}{status_tag("new")}{status_tag("gap")}</div>'
    if screen == "line":
        body = f'<section class="hero"><h1>From idea to shipped issue</h1><div class="figs">{figures()}</div></section>{legend}{c_track()}'
    elif screen == "station":
        prev, nxt = S[SLICING - 1]["t"], S[SLICING + 1]["t"]
        stepper = (f'<div class="sstep"><a class="btn" href="#">← {e(prev)}</a>'
                   f'<a class="btn primary" href="#">{e(nxt)} →</a></div>')
        body = (stepper + f'<div class="card">{station_detail(SLICING, "h1")}</div>'
                + (c_track(SLICING) if w == "1280" else ""))
    else:
        body = f'<div class="page"><h1 class="sttl">Gaps</h1>{gaps_body()}</div>'
    return top + body, C_CSS


DIRS = {"A": A, "B": B, "C": C}
SCREENS = ["line", "station", "gaps"]


def page(fn, screen, w):
    body, css = fn(screen, w)
    W, H = WIDTHS[w]
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<meta name="frame-size" content="{W} {H}"><title>q-circle</title><style>{BASE_CSS}{css}</style></head>'
            f'<body>{body}</body></html>')


def main(out):
    out = pathlib.Path(out)
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for f in FONT_FILES:
        shutil.copy(FONTS / f, out / "fonts" / f)
    for d, fn in DIRS.items():
        for sc in SCREENS:
            for w in WIDTHS:
                (out / f"{d}-{sc}-{w}.html").write_text(page(fn, sc, w))
    for a, b in PAIRS:
        print(f"{a:10} on {b:8} {contrast(T[a], T[b]):5.2f}")


if __name__ == "__main__":
    main(sys.argv[1])
