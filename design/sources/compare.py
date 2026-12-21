"""Compare page (website): q-circle and superpowers, what each covers and how they fit together.

python3 compare.py <out> <design-dir>
  <out> = <design>/screens: writes 15-compare/<theme>.html and <theme>-1280.html plus compare.css, and site/compare.html;
  else a flat scratch build: S-compare-<theme>-<w>.html with tokens/, fonts/, components/ and screens/ copied beside them.
Uses the homepage's section layout (home.css) and the table of Basics § When it breaks. Facts about superpowers are as read
on its repo (release v7.0.2); the page names the project and links its repo, never a person.
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as HOME  # noqa: E402

e = S.e
REPO = "https://github.com/obra/superpowers"

CSS = """
/* compare: a table (three columns, as Basics § When it breaks); on phones each row stacks with its labels */
.c-tab{width:100%;border-collapse:collapse;margin:8px 0 14px;font-size:15px;line-height:22px}
.c-tab th,.c-tab td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.c-tab thead th{font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.c-tab tbody th{font-weight:600;width:20%}
.c-list{margin:8px 0 14px;padding-left:22px;font-size:16px;line-height:24px}
.c-list li{margin:0 0 6px}
@media (max-width:600px){
 .c-tab thead{display:none}
 .c-tab,.c-tab tbody,.c-tab tr,.c-tab th,.c-tab td,.c-tab tbody th{display:block;width:auto}
 .c-tab tr{padding:10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .c-tab th,.c-tab td,.c-tab tbody th{border:0;padding:2px 0}
 .c-tab td::before{content:attr(data-l);display:block;font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);margin-top:6px}
}
"""

ROWS = [  # (what, superpowers, q-circle)
    ("Scope", "One agent's craft inside a task: think it through, plan, test first, debug, review, check before saying done.",
     "The whole life of an app: from an idea to a verified change in production, in twenty stations."),
    ("Sessions", "One session. Fresh subagents per task: one builds, another reviews its work.",
     "Many named sessions: one per app, one per role, and the wiki-agent that keeps the rules. Each stops with a handoff."),
    ("Planning", "A written plan per task.", "Issues and milestones on GitHub, ordered by you, sliced before anyone builds."),
    ("Review", "A reviewer subagent checks each task and treats the builder's report as unverified.",
     "A review before every land, by a model from another family than the author's; with Claude alone, the session asks you first."),
    ("Your decisions", "Inside the conversation.", "Gates: scope, milestone order, designs and prod wait for your yes, recorded in the wiki."),
    ("Releases", "Not covered.", "Test first, then the same commit to prod on your yes, with a written rollback."),
    ("Skill use", "A start hook makes the agent use a skill whenever one might apply.", "Each session's start prompt names the skills its role uses."),
]

FIT = [
    "q-circle has no skills for the craft inside a task: debugging, test-first, checking before done. That is where superpowers is strong.",
    "superpowers has no planning across sessions, roles, gates or releases. That is what q-circle is for.",
    "Running both in one session is not tested yet. superpowers says your own instructions come first; q-circle's rules are such instructions.",
]


def page():
    hero = ('<section class="h-hero"><div class="h-say"><h1>q-circle and superpowers</h1></div><div class="h-pitch">'
            f'<p class="lead">Two open-source projects for building with Claude Code. <a class="qc-link" href="{REPO}">superpowers</a> '
            'makes one agent better at a task. q-circle runs the work around it: apps, roles, decisions and releases. They fit together.</p></div></section>')
    head = "".join(f"<th>{x}</th>" for x in ("", "superpowers", "q-circle"))
    body = "".join(f'<tr><th scope="row">{e(w)}</th><td data-l="superpowers">{e(a)}</td><td data-l="q-circle">{e(b)}</td></tr>' for w, a, b in ROWS)
    side = ('<section class="h-sec"><h2>Side by side</h2><div class="h-body">'
            '<p>The same questions, answered by each.</p>'
            f'<table class="c-tab"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'
            '<p class="s-note muted" style="font-size:15px;line-height:22px">superpowers as read on its repo at release v7.0.2. Check its repo for what changed since.</p>'
            '</div></section>')
    fit = ('<section class="h-sec"><h2>How they fit</h2><div class="h-body">'
           '<p>A complement, not a choice between the two.</p>'
           '<ul class="c-list">' + "".join(f"<li>{e(x)}</li>" for x in FIT) + '</ul>'
           '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">Get started</a></div>'
           '</div></section>')
    return HOME.site_top(None) + hero + side + fit


def doc(theme, W, H_, pre):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H_}"><title>q-circle: q-circle and superpowers</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"><link rel="stylesheet" href="{pre}screens/compare.css"></head>'
            f'<body>{page()}</body></html>')


def site_links(h):
    h = HOME.swap(h, '<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>')
    h = HOME.swap(h, '<a class="qc-btn" href="#">Get started</a>', '<a class="qc-btn" href="start.html">Get started</a>')
    return HOME.menu_link(h)


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "compare.css").write_text(CSS)
        (out / "15-compare").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "15-compare" / fn).write_text(doc(theme, W, Hh, "../../"))
        (design.resolve().parent / "site" / "compare.html").write_text(site_links(doc("light", 1280, 900, "../design/")))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(HOME.CSS)
    (out / "screens" / "compare.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-compare-{theme}-{w}.html").write_text(doc(theme, W, Hh, ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
