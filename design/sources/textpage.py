"""Shared builder for the site's text pages (Research and personas, How design works): a hero, then sections.

A page module gives NAME (site file stem), TAB (the top-bar tab to mark current, optional), FRAME (frame folder, e.g. 18-research), TITLE, CSS, page() and LINKS
(frame href '#…' text -> site href); main() writes the frames, the page's CSS and site/<NAME>.html like labels.py does.
"""
import pathlib, shutil

import screens as S
import home as HOME

e = S.e

BASE_CSS = """
/* text pages: numbered steps as CO09 rows, a step's output under it */
.p-steps{counter-reset:p;margin:8px 0 14px}
.p-step{display:grid;grid-template-columns:44px 1fr;gap:4px 12px;padding:14px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.p-step:first-child{border-top:var(--qc-stroke) solid var(--tw-divider-strong)}
.p-step .n{font:700 20px/26px var(--tw-font-alt);color:var(--tw-text-muted)}
.p-step h3{font-size:18px;line-height:24px;margin:0 0 4px}
.p-step p{margin:0 0 6px;font-size:15px;line-height:22px}
.p-step .out{font-size:14px;line-height:20px;color:var(--tw-text-muted)}
.p-step .out b{color:var(--tw-text)}
.p-step .you{display:inline-block;margin-top:4px}
.p-list{margin:6px 0 14px;padding-left:20px;font-size:15px;line-height:22px}
.p-list li{margin:4px 0}
/* text pages: a flow of bordered boxes, a term list (CO09), a command block (CO16) */
.p-flow{list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:var(--qc-rule);margin:8px 0 18px;padding:0;
 border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-bg)}
.p-flow.n6{grid-template-columns:repeat(3,1fr)}
.p-flow li{background:var(--tw-surface);box-shadow:0 0 0 var(--qc-rule) var(--tw-divider-strong);padding:12px 14px}
.p-flow li.you{background:color-mix(in srgb,var(--qc-role-you) 28%,var(--tw-surface))}
.p-flow small{display:block;font:700 13px/18px var(--tw-font-alt);color:var(--tw-text-2)}
.p-flow b{display:block;font:700 17px/22px var(--tw-font-alt);margin:2px 0 4px}
.p-flow p{font-size:15px;line-height:21px;margin:0}
.p-dl.qc-dl{grid-template-columns:170px 1fr;margin:8px 0 14px}
.p-dl dd{display:block;font-size:16px;line-height:24px}
.h-body>p.p-text{font-size:16px;line-height:24px;max-width:66ch;margin:10px 0 14px}
.p-code{border:var(--qc-rule) solid var(--tw-divider-strong);background:#111111;color:#F4EFE4;padding:12px 16px;margin:8px 0 14px;
 font:500 15px/24px ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
.p-code i{font-style:normal;opacity:.72}
@media (max-width:600px){
 .p-step{grid-template-columns:32px 1fr}.p-flow,.p-flow.n6{grid-template-columns:1fr}
 .p-dl.qc-dl{grid-template-columns:1fr}.p-dl dt{border-bottom:0;padding-bottom:0}.p-code{font-size:14px;line-height:22px}
}
"""


def steps(rows):
    """rows: (title, what happens, output, your part or '') -> numbered steps."""
    out = []
    for i, (t, d, o, you) in enumerate(rows, 1):
        y = f'<div class="you">{S.tag("Your yes", "you")} <span>{e(you)}</span></div>' if you else ""
        out.append(f'<div class="p-step"><span class="n">{i:02d}</span><div><h3>{e(t)}</h3><p>{e(d)}</p>'
                   f'<div class="out"><b>Result:</b> {e(o)}</div>{y}</div></div>')
    return '<div class="p-steps">' + "".join(out) + "</div>"


def bullets(items):
    return '<ul class="p-list">' + "".join(f"<li>{e(x)}</li>" for x in items) + "</ul>"


def text(t):
    return f'<p class="p-text">{e(t)}</p>'


def rows(items):
    """CO09: (term, text) rows."""
    return '<dl class="qc-dl p-dl">' + "".join(f"<dt>{e(a)}</dt><dd>{e(b)}</dd>" for a, b in items) + "</dl>"


def flow(items):
    """Boxes in order: (who, what, text, is it your part)."""
    return f'<ol class="p-flow n{len(items)}">' + "".join(
        f'<li{" class=you" if you else ""}><small>{i}. {e(who)}</small><b>{e(what)}</b><p>{e(t)}</p></li>'
        for i, (who, what, t, you) in enumerate(items, 1)) + "</ol>"


def code(*lines):
    """CO16: lines that start with '# ' are comments."""
    return '<div class="p-code">' + "\n".join(f"<i>{e(x)}</i>" if x.startswith("# ") else e(x) for x in lines) + "</div>"


def links(*items, primary=False):
    """Buttons: (text, target). A target is a site page (basics.html) or a file of the repo (repo:scripts/x.py)."""
    def href(t):
        return t if t.startswith("repo:") else "site:" + t
    return '<div class="h-start">' + "".join(
        f'<a class="qc-btn{" primary" if primary and i == 0 else ""}" href="{href(t)}">{e(n)}</a>' for i, (n, t) in enumerate(items)) + "</div>"


def section(head, body, anchor=""):
    a = f' id="{anchor}"' if anchor else ""
    return f'<section class="h-sec"{a}><h2>{e(head)}</h2><div class="h-body">{body}</div></section>'


def hero(title, lead, back=("The loop", "#")):
    """The page's hero; back = (text, frame href) for the link back to its parent page."""
    return (f'<section class="h-hero"><div class="h-say"><h1>{e(title)}</h1></div><div class="h-pitch"><p class="lead">{e(lead)}</p>'
            f'<p style="font-size:16px;line-height:24px"><a class="qc-link" href="{back[1]}">← {e(back[0])}</a></p></div></section>')


def doc(m, theme, W, H_, pre):
    return HOME.page_links(HOME.repo_links(f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H_}"><title>q-circle: {e(m.TITLE.lower())}</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"><link rel="stylesheet" href="{pre}screens/{m.NAME}.css"></head>'
            f'<body>{HOME.site_top(getattr(m, "TAB", None))}{m.page()}</body></html>', pre), pre)


def site_links(m, h):
    for a, b in m.LINKS:
        h = HOME.swap(h, a, b)
    if hasattr(m, "site_fix"):
        h = m.site_fix(h)
    return HOME.menu_link(h)


def main(m, out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    css = BASE_CSS + m.CSS
    if out.resolve() == (design / "screens").resolve():
        (out / f"{m.NAME}.css").write_text(css)
        (out / m.FRAME).mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / m.FRAME / fn).write_text(doc(m, theme, W, Hh, "../../"))
        (design.resolve().parent / "site" / f"{m.NAME}.html").write_text(site_links(m, doc(m, "light", 1280, 900, "../design/")))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(HOME.CSS)
    (out / "screens" / f"{m.NAME}.css").write_text(css)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-{m.NAME}page-{theme}-{w}.html").write_text(doc(m, theme, W, Hh, ""))
