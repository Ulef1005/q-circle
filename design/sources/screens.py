"""Step 6 screens, rounds 1 and 2.

python3 screens.py <out> <design-dir>
  writes <out>/S-<screen>-<theme>-<width>.html on the token files and components.css (copied from design/).
  Round 1: labels, skill (issue-slicer), role-advisor and role-session (product, the CO12 segment in each state).
  Round 2: role-wiki-agent (no segment), loop (station list), station (one station), gaps, site-map (menu open at 390);
  CO13 menu button on every screen. Stations, zones and roles are read from stations.json; every figure is computed.
"""
import html, json, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from icons import svg  # noqa: E402

e = html.escape
WIDTHS = {"390": (390, 844), "1280": (1280, 900)}
DATA = json.loads((pathlib.Path(__file__).parent / "stations.json").read_text())
ST, ZONES, RK = DATA["S"], DATA["Z"], DATA["R"]
ROLE_TOKEN = {"you": "you", "product": "product", "marketing": "marketing", "architect": "architect", "wa": "wiki-agent", "auto": "auto", "app": "auto", "design": "design"}
NUMWORD = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
CLOSED = ["Who builds agent-buildable issues", "ready retired: sliced means build it", "Did it do its job? Checked at the gate", "Prod recorded on each issue", "Personas with role names", "An idea becomes an issue as soon as it is saved"]
TABS = [("loop", "The loop"), ("labels", "Labels"), ("skills", "Skills"), ("roles", "Roles"), ("gaps", "Gaps"), ("start", "Get started")]

CSS = """
/* CO12 segmented control: one of few views, bordered = clickable, selected = field */
.qc-seg{display:inline-flex;border:var(--qc-rule) solid var(--tw-divider-strong)}
.qc-seg a{display:flex;align-items:center;min-height:var(--tw-hit);padding:0 14px;font:600 15px var(--tw-font);text-decoration:none;border-right:var(--qc-rule) solid var(--tw-divider-strong)}
.qc-seg a:last-child{border-right:0}.qc-seg a:hover{background:var(--tw-surface)}
.qc-seg a[aria-current]{background:var(--tw-accent);color:var(--tw-on-accent)}
/* screen layout */
.wrap{display:grid;grid-template-columns:var(--qc-split) 1fr;min-height:calc(100vh - var(--tw-topbar-h))}
.side{border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.side .qc-row:first-of-type{border-top:0}
.main{padding:24px 28px;max-width:860px}
.kick{font:600 13px var(--tw-font);color:var(--tw-text-muted);margin-bottom:6px}
.main h1{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1);margin-bottom:10px}
.lead{font-size:18px;line-height:27px;margin-bottom:18px;max-width:62ch}
.main h2{font-size:20px;margin:26px 0 8px}
.meta{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:16px}
.back{display:none}
code{font:500 13px ui-monospace,monospace;background:var(--tw-surface-2);padding:2px 6px}
ol.steps{list-style:none;border-top:var(--qc-rule) solid var(--tw-divider-strong);counter-reset:s}
ol.steps li{display:grid;grid-template-columns:36px 1fr;gap:10px;padding:10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong);counter-increment:s}
ol.steps li::before{content:counter(s,decimal-leading-zero);font:700 15px var(--tw-font-alt)}
.io{display:grid;grid-template-columns:1fr 1fr;border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface)}
.io>div{padding:14px 16px}.io>div:first-child{border-right:var(--qc-rule) solid var(--tw-divider-strong)}
.io h3{font-size:16px;margin-bottom:6px}.io ul{padding-left:18px}
.lgrp{margin-top:14px;border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface);margin-bottom:14px}
.lgrp h3{padding:10px 16px;background:var(--qc-zone-bg);color:var(--qc-zone-fg);font-size:15px;display:flex;justify-content:space-between}
.lgrp h3 span{font:400 13px var(--tw-font);color:var(--qc-zone-muted)}
.lrow{display:grid;grid-template-columns:200px 1fr;gap:12px;padding:10px 16px;border-top:var(--qc-rule) solid var(--tw-divider-strong);align-items:start}
.lrow:first-of-type{border-top:0}
.flow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0 14px}.flow b{font:700 16px var(--tw-font-alt)}
.note{border-left:6px solid var(--tw-warning);background:var(--tw-surface);padding:10px 14px;margin:12px 0}
/* CO13 menu button: at every width; on desktop at the right end of the top bar, after the tabs */
.qc-top{grid-template-columns:var(--qc-split) 1fr auto}
.qc-menu{display:inline-flex;align-self:center;align-items:center;justify-content:center;min-height:var(--tw-hit);min-width:var(--tw-hit);padding:0 14px;margin:0 12px;font:600 15px var(--tw-font);text-decoration:none;color:inherit;border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-bg)}
.qc-menu:hover{background:var(--tw-surface)}
/* loop and station */
.hero{display:grid;grid-template-columns:var(--qc-split) 1fr;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.hero h1{font-size:var(--tw-fs-display);line-height:var(--tw-lh-display);padding:28px 16px;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.hero .qc-figs{border:0}
.lw{display:grid;grid-template-columns:var(--qc-split) 1fr}
.lw .det{border-left:var(--qc-stroke) solid var(--tw-divider-strong);margin-left:calc(-1 * var(--qc-stroke));padding:24px}
.qc-zone+.qc-row{border-top:0}
.tg{display:flex;gap:6px}
.det .meta{margin-bottom:14px}.det p.d{max-width:62ch;margin:0 0 18px}.det h1,.det h2{margin-bottom:10px}
.det h1{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1)}.det h2{font-size:var(--tw-fs-h2);line-height:var(--tw-lh-h2);margin-top:0}
.nav{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}
/* gaps */
.main .qc-card{margin-bottom:12px}
ul.done{list-style:none;border-top:var(--qc-rule) solid var(--tw-divider-strong)}
ul.done li{display:flex;gap:12px;align-items:center;padding:12px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.qc-foot{display:flex;gap:8px 24px;flex-wrap:wrap;padding:20px 16px;font-size:16px;line-height:24px;border-top:var(--qc-stroke) solid var(--tw-divider-strong)}
/* site map */
.sm{border:var(--qc-stroke) solid var(--tw-divider-strong);border-top:0;margin-bottom:16px}
.sm .qc-row:first-child{border-top:0}
.sm div.qc-row::after{content:none}
.sm div.qc-row{grid-template-columns:36px 1fr auto}
@media (max-width:600px){
 .wrap{grid-template-columns:1fr}.side{display:none}.main{padding:16px}
 .back{display:inline-flex;margin-bottom:12px}
 .io{grid-template-columns:1fr}.io>div:first-child{border-right:0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .lrow{grid-template-columns:1fr;gap:4px}.qc-seg{display:flex}.qc-seg a{flex:1;justify-content:center}
 .qc-top{display:flex;align-items:center}.qc-nav{display:none}.qc-wm{border:0;flex:1}
 .qc-menu{display:inline-flex;align-items:center;justify-content:center;min-height:var(--tw-hit);min-width:var(--tw-hit);padding:0 14px;margin:0 12px 0 0;font:600 15px var(--tw-font);text-decoration:none;border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-bg)}
 .qc-menu:hover{background:var(--tw-surface)}
 .hero{grid-template-columns:1fr}.hero h1{border-right:0;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
 .lw{grid-template-columns:1fr}.lw .det{border-left:0;margin-left:0;padding:16px}
}
"""


def top(on, menu_open=False):
    logo = svg(None, "var(--qc-logo-ring)", size=36).replace("#C2541B", "var(--qc-logo-leg)")
    tabs = "".join(f'<a class="qc-tab" href="#"{" aria-current=page" if k == on else ""}>{e(n)}</a>' for k, n in TABS)
    return (f'<header class="qc-top"><div class="qc-wm">{logo}q-circle</div><nav class="qc-nav">{tabs}</nav>'
            f'<a class="qc-menu" href="#" aria-expanded="{"true" if menu_open else "false"}">{"Close" if menu_open else "Menu"}</a></header>')


def tag(t, cls=""):
    return f'<span class="qc-tag {cls}">{e(t)}</span>'


def side(items, cur):
    return '<aside class="side">' + "".join(
        f'<a class="qc-row" href="#"{" aria-current=true" if n == cur else ""}><span class="n">{i:02d}</span><span class="t">{e(n)}</span>{tag(s)}</a>'
        for i, (n, s) in enumerate(items, 1)) + "</aside>"


def labels():
    def grp(name, note, rows):
        r = "".join(f'<div class="lrow"><div class="meta" style="margin:0">{"".join(tag(x) for x in ls)}</div><div>{m}</div></div>' for ls, m in rows)
        return f'<section class="lgrp"><h3>{e(name)}<span>{e(note)}</span></h3>{r}</section>'
    flow = "".join(f'{tag(s, c)}{"<b>→</b>" if i < 6 else ""}' for i, (s, c) in enumerate(
        [("needs-triage", ""), ("triaged", ""), ("candidate", "you"), ("approved", ""), ("sliced", "new"), ("in-progress", ""), ("to-verify", "")]))
    body = (
        '<div class="main" style="max-width:980px"><div class="kick">Planning on GitHub · every app repo</div><h1>Labels</h1>'
        '<p class="lead">Every open issue carries one type and exactly one status. Labels are how the roles hand work on: who acts next is read from the status alone.</p>'
        f'<h2>The status path</h2><div class="flow">{flow}</div>'
        '<p class="muted">The maintainer\'s turn is <span class="qc-tag you">candidate</span> and <span class="qc-tag">to-verify</span>: one filter each. <span class="qc-tag new">sliced</span> means build it; bugs skip candidate and approved. <a class="qc-link" href="#">Issue lifecycle</a></p>'
        + grp("Type", "exactly one", [(["bug"], "Something built does not work as its done check says."),
                                      (["enhancement"], "A use case from a milestone."),
                                      (["question", "documentation"], "An outside user's question; docs and design-audit tracking.")])
        + grp("Scoring", "set at definition and slicing", [(["value: high", "value: medium", "value: low"], "Set by product when the milestone is defined, so the maintainer can order milestones."),
                                                          (["effort: S", "effort: M", "effort: L"], "Set by the slicing, never before.")])
        + grp("Build", "optional", [(["agent-buildable"], "Sliced so an autonomous agent can build it: five criteria hold. Comes off when the issue or its slices change."),
                                    (["ui-design"], "New frames must be signed off before building.")])
        + grp("Waiting and scope", "any number", [(["waiting-on-owner"], "Waits on a decision of the maintainer's; assigned to them while it waits."),
                                                  (["on-request", "housekeeping", "outside-request"], "Parked until asked for; repo upkeep; asked for by someone else.")])
        + '<div class="note"><b>Who owns labels:</b> product defines them and their use; sessions set the status as work moves. <a class="qc-link" href="#">app-standard-planning § 6</a></div></div>')
    return top("labels") + body


SKILLS = [("issue-slicer", "New 05.12."), ("app-new", "In use"), ("start-agent", "In use"), ("ask-role", "In use"), ("design-builder", "In use"), ("reviewer-chain", "In use")]


def skill():
    main = (
        '<div class="main"><a class="qc-btn back" href="#">← All skills</a><div class="kick">Skill · Plan and slice</div><h1>issue-slicer</h1>'
        f'<div class="meta">{tag("New 05.12.", "new")}<span class="qc-role"><i style="background:var(--qc-role-architect)"></i>Architect slices</span>'
        '<span class="qc-role"><i style="background:var(--qc-role-product)"></i>Product accepts</span></div>'
        '<p class="lead">Turns an approved use case into slices an agent can build without asking: checked against the code, with a target state and a done check per slice.</p>'
        '<h2>Why we need it</h2><p>An issue that reads well can still be unbuildable: the code has moved, a decision is open, or "done" is not testable. Slicing finds that before a builder starts, not halfway through.</p>'
        '<h2>When it runs</h2><p>When a milestone is being built: its first wave and shared foundations before any code, later waves before they go out. Said as <code>slice issue #N</code>, <code>slice the first wave of milestone X</code>, <code>is #N ready for an agent</code>.</p>'
        '<h2>Input and output</h2><div class="io"><div><h3>Input</h3><ul><li>An <code>approved</code> issue in the milestone being built</li><li>The app repo at a named main commit</li><li>The milestone\'s order and goal</li></ul></div>'
        '<div><h3>Output</h3><ul><li>A slicing comment: target state, slices, done checks</li><li>Status <span class="qc-tag new">sliced</span> and an <code>effort</code> label</li><li><code>agent-buildable</code> when all five criteria hold, or the reason why not</li></ul></div></div>'
        '<h2>How it works</h2><ol class="steps"><li>Scope: one issue, or one wave of a milestone.</li><li>The architect checks the use case against the code and cuts it into slices.</li>'
        '<li>A fresh agent cold-reads the slices: could it build them alone?</li><li>Product accepts, or sends them back.</li><li>Post the comment, set the labels.</li></ol>'
        '<p style="margin-top:14px">Source: <a class="qc-link" href="#">skills/issue-slicer/SKILL.md</a> · rule: <a class="qc-link" href="#">app-standard-planning § 8</a></p></div>')
    return top("skills") + f'<div class="wrap">{side(SKILLS, "issue-slicer")}{main}</div>'


ROLES = [("wiki-agent", "Session"), ("Product", "Both"), ("Architect", "Both"), ("Marketing", "Both"), ("Design", "Both")]


def swatch(k):
    return f'<span class="qc-role"><i style="background:var(--qc-role-{ROLE_TOKEN[k]})"></i>{e(RK[k][0])}</span>'


def role(mode):
    if mode == "wiki-agent":
        sw = lambda t, n: f'<span class="qc-role"><i style="background:var(--qc-role-{t})"></i>{n}</span>'
        main = (
            '<div class="main"><a class="qc-btn back" href="#">← All roles</a><div class="kick">Role · one per house</div><h1>wiki-agent</h1>'
            f'<div class="meta">{sw("wiki-agent", "wiki-agent")}{tag("Guards the shared rules")}</div>'
            '<p class="lead">The standing helper session. It guards the shared rules and the main branch, is the maintainer\'s interface to every project session, and fixes problems that would recur in other projects.</p>'
            '<div class="io"><div><h3>Started by</h3><ul><li>The maintainer, in the rules repo</li><li>Runs for days, until the maintainer closes it</li><li>Any session messages it by name</li></ul></div>'
            '<div><h3>Does</h3><ul><li>Answers hand-offs and fixes the cause within its allow-list</li><li>Relays the maintainer\'s decisions with their words quoted</li><li>Clears every push to the main branch and every restart</li></ul></div></div>'
            '<h2>Use it when</h2><p>A problem in one project would recur in others (a script error, a missing rule, a challenge for a subagent), or a decision needs the maintainer. The project session keeps building.</p>'
            f'<h2>Works with</h2><p>{sw("you", "The maintainer")} decides, asked through the wiki-agent · {sw("product", "Product")} owns milestones · '
            f'{sw("architect", "Architect")} slices · {sw("auto", "Every project session")}.</p>'
            '<p style="margin-top:14px">Role page: <a class="qc-link" href="#">roles/wiki-agent.md</a></p></div>')
        return top("roles") + f'<div class="wrap">{side(ROLES, "wiki-agent")}{main}</div>'
    seg = ('<nav class="qc-seg" aria-label="How the role runs">'
           f'<a href="#"{" aria-current=page" if mode == "advisor" else ""}>Advisor (subagent)</a>'
           f'<a href="#"{" aria-current=page" if mode == "session" else ""}>Own session</a></nav>')
    if mode == "advisor":
        how = ('<p class="lead">One question, one answer. A session asks product through <code>ask-role</code>; a read-only subagent answers from the role\'s pages and records it.</p>'
               '<div class="io"><div><h3>Started by</h3><ul><li>Any session: <code>ask product about X</code></li><li>Model: Sonnet, read-only</li><li>Lives for one question</li></ul></div>'
               '<div><h3>Gives back</h3><ul><li>Product\'s advice, with its reasons</li><li>A line in the decision log: question, advice, the maintainer\'s decision</li><li>Changes nothing on GitHub</li></ul></div></div>'
               '<h2>Use it when</h2><p>Another role needs product\'s view to decide: is this in scope, which milestone, what value. The asking session keeps the work.</p>')
    else:
        how = ('<p class="lead">Product as a running session, <code>&lt;app&gt;-product</code>, in its own terminal. It owns the milestones, the issues and the labels, and changes them itself.</p>'
               '<div class="io"><div><h3>Started by</h3><ul><li>The maintainer, as <code>/start-agent reading-list-product</code></li><li>Reads its variation, decision log and handoff</li><li>Runs until the maintainer closes it</li></ul></div>'
               '<div><h3>Does</h3><ul><li>Defines milestones and their use cases</li><li>Files, scores and moves issues; accepts slices</li><li>Records the maintainer\'s decisions in their words</li></ul></div></div>'
               '<h2>Use it when</h2><p>A milestone is being defined or planned, or many issues move at once. Hand-offs reach it through the wiki-agent.</p>')
    main = (
        '<div class="main"><a class="qc-btn back" href="#">← All roles</a><div class="kick">Role · every app</div><h1>Product</h1>'
        f'<div class="meta"><span class="qc-role"><i style="background:var(--qc-role-product)"></i>Product</span>{tag("Owns milestones, issues, labels")}</div>'
        f'<div style="margin:4px 0 18px">{seg}</div>{how}'
        '<h2>Works with</h2><p><span class="qc-role"><i style="background:var(--qc-role-you)"></i>The maintainer</span> decides milestones and their order · '
        '<span class="qc-role"><i style="background:var(--qc-role-architect)"></i>Architect</span> slices · '
        '<span class="qc-role"><i style="background:var(--qc-role-marketing)"></i>Marketing</span> owns the audience.</p>'
        '<p style="margin-top:14px">Role page: <a class="qc-link" href="#">roles/product.md</a></p></div>')
    return top("roles") + f'<div class="wrap">{side(ROLES, "Product")}{main}</div>'


def stag(s):
    return tag("New 05.12.", "new") if s["s"] == "new" else tag("In use")


def station_list(cur=None):
    out = []
    for zi, (zn, zs) in enumerate(ZONES):
        rows = "".join(
            f'<a class="qc-row" href="#"{" aria-current=true" if i == cur else ""}><span class="n">{i + 1:02d}</span><span class="t">{e(s["t"])}</span>'
            f'<span class="tg">{stag(s)}{tag("Gap", "gap") if "gap" in s else ""}</span></a>'
            for i, s in enumerate(ST) if s["z"] == zi)
        out.append(f'<section><div class="qc-zone">{zi + 1}. {e(zn)}<span>{e(zs)}</span></div>{rows}</section>')
    return "".join(out)


def slicing():
    return next(i for i, s in enumerate(ST) if s["t"] == "Slicing")


def detail(i, h):
    s = ST[i]
    labels = "".join(tag(x) for x in s["l"]) or '<span class="muted">none</span>'
    prev = f'<a class="qc-btn" href="#">← {e(ST[i - 1]["t"])}</a>' if i > 0 else ""
    nxt = f'<a class="qc-btn" href="#">{e(ST[i + 1]["t"])} →</a>' if i < len(ST) - 1 else ""
    return (f'<div class="kick">Station {i + 1} of {len(ST)} · {e(ZONES[s["z"]][0])}</div><{h}>{e(s["t"])}</{h}>'
            f'<div class="meta">{stag(s)}<span class="muted">{e(s["w"])}</span></div><p class="d">{e(s["d"])}</p>'
            f'<dl class="qc-dl"><dt>Who acts</dt><dd>{"".join(swatch(k) for k in s["r"])}</dd><dt>Labels</dt><dd>{labels}</dd>'
            f'<dt>Rule</dt><dd><a class="qc-link" href="#">{e(s["src"])}</a></dd></dl><div class="nav">{prev}{nxt}</div>')


def loop(W):
    wide = W > 600
    cur = slicing() if wide else None
    figs = (f'<div class="qc-figs"><div class="qc-fig"><b>{len(ST)}</b><span>stations</span></div>'
            f'<div class="qc-fig"><b>{sum(s["s"] == "new" for s in ST)}</b><span>new 05.12.</span></div>'
            f'<div class="qc-fig gap"><b>{(ng := sum("gap" in s for s in ST))}</b><span>open gap{"" if ng == 1 else "s"}</span></div></div>')
    det = f'<div class="det">{detail(cur, "h2")}</div>' if wide else ""
    return (top("loop") + f'<div class="hero"><h1>From idea to shipped issue</h1>{figs}</div>'
            f'<div class="lw"><div>{station_list(cur)}</div>{det}</div>')


def station(W):
    if W > 600:
        i = slicing()
        return top("loop") + f'<div class="lw"><div>{station_list(i)}</div><div class="det">{detail(i, "h1")}</div></div>'
    return top("loop") + f'<div class="det" style="padding:16px"><a class="qc-btn back" href="#">← The loop</a>{detail(slicing(), "h1")}</div>'


def gaps():
    n = sum("gap" in s for s in ST)
    word = NUMWORD[n].capitalize() if n < len(NUMWORD) else str(n)
    cards = "".join(
        f'<div class="qc-card"><div class="h">{tag("Gap", "gap")}<h3>{e(s["t"])}</h3></div><p>{e(s["gap"])}</p><a class="qc-btn" href="#">Open station</a></div>'
        for s in ST if "gap" in s)
    cw = NUMWORD[len(CLOSED)].capitalize() if len(CLOSED) < len(NUMWORD) else str(len(CLOSED))
    closed = "".join(f'<li>{tag("Closed", "done")}<span>{e(c)}</span></li>' for c in CLOSED)
    return (top("gaps") + '<div class="main"><div class="kick">The loop · gaps</div><h1>Gaps</h1>'
            f'<p class="lead">{word} {"gap is" if n == 1 else "gaps are"} open. {cw} {"was" if len(CLOSED) == 1 else "were"} closed on 05. and 06.12.</p>'
            f'{"<h2>Open</h2>" if n else ""}{cards}<h2>Closed</h2><ul class="done">{closed}</ul></div>')


SITE_MAP = [("Basics", ["The basics", "A session, start to stop", "Roles"]), ("The loop", ["The loop", "Stations", "How code lands", "Research and personas", "How design works"]), ("Get started", ["Get started", "Agent coach"]),
            ("Story", ["How it came about"]), ("Reference", ["The q-circle standard", "Testing", "Run your app", "What ships", "Labels", "q-circle and superpowers"])]


def site_map(W):
    """Every page of the site in the order of the tabs."""
    def row(i, x):
        name = f"Stations ({len(ST)})" if x == "Stations" else x
        return f'<a class="qc-row" href="#"><span class="n">{i:02d}</span><span class="t">{e(name)}</span><span></span></a>'
    body = "".join(
        f'<section><div class="qc-zone">{e(n)}<span>{len(p)} {"page" if len(p) == 1 else "pages"}</span></div><div class="sm">'
        + "".join(row(i, x) for i, x in enumerate(p, 1)) + "</div></section>" for n, p in SITE_MAP)
    return (top(None, menu_open=W <= 600) + '<div class="main"><div class="kick">q-circle</div><h1>Site map</h1>'
            f'<p class="lead">Every page of the site. Skills, scripts, roles and labels are on What ships; every label is explained on Labels.</p>{body}</div>')


SCREENS = {"labels": labels, "skill": skill, "role-advisor": lambda: role("advisor"), "role-session": lambda: role("session"),
           "role-wiki-agent": lambda: role("wiki-agent"), "loop": loop, "station": station, "gaps": gaps, "site-map": site_map}
WIDTH_AWARE = {"loop", "station", "site-map"}


NUM = {"labels": "01-labels", "skill": "02-skill", "role-advisor": "03-role-advisor", "role-session": "04-role-session",
       "role-wiki-agent": "05-role-wiki-agent", "loop": "06-loop", "station": "07-station", "gaps": "08-gaps", "site-map": "09-site-map"}


def doc(name, theme, W, H, pre, css):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<meta name="frame-size" content="{W} {H}"><title>q-circle · {name}</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{css}"></head><body>{SCREENS[name](W) if name in WIDTH_AWARE else SCREENS[name]()}</body></html>')


def main(out, design):
    """<out> = <design>/screens: the committed layout (NN-<screen>/<theme>.html, <theme>-1280.html); else a flat scratch build."""
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    import diagrams as D  # late: diagrams imports this module
    (out / "screens.css").write_text(CSS + D.CSS)
    if out.resolve() == (design / "screens").resolve():
        for name, folder in NUM.items():
            (out / folder).mkdir(exist_ok=True)
            for theme in ("light", "dark"):
                for w, (W, H) in WIDTHS.items():
                    fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                    (out / folder / fn).write_text(doc(name, theme, W, H, "../../", "../screens.css"))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    for name in SCREENS:
        for theme in ("light", "dark"):
            for w, (W, H) in WIDTHS.items():
                (out / f"S-{name}-{theme}-{w}.html").write_text(doc(name, theme, W, H, "", "screens.css"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
