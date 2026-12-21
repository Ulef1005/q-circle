"""The loop, visualised (website phase 4): one example issue walks every station as the reader scrolls.

python3 walk.py <out> <design-dir>
  <out> = <design>/screens: writes 11-loop-walk/<theme>.html and <theme>-1280.html plus walk.css, and the site's
  live page site/loop.html; else a flat scratch build: S-walk-<theme>-<w>.html (still frames, Slicing current),
  live-walk-<theme>-<w>.htm and the design files beside them.
Stations, zones and roles come from stations.json; site_copy() turns "the maintainer" into "you".
"""
import json, pathlib, re, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as HOME  # noqa: E402
import ships as K  # noqa: E402
import diagrams as D  # noqa: E402

e = S.e
ISSUE = (42, "Mark a book as done, with a note")
ROLE_NAME = {"you": "You"}


PERSON = r"the maintainer(?! part)"   # "the maintainer part" is a section of an issue


def site_copy(t, who="you"):
    """Station text as the site prints it: the maintainer is "you" (the agent guide passes who="the user")."""
    t = t.replace("The maintainer", "the maintainer")
    if who == "you":
        for a, b in (("the maintainer approves scope and Decisions and decides", "you approve scope and Decisions and decide"), ("the maintainer approves", "you approve"), ("the maintainer decides", "you decide"), ("to them", "to you"), ("their words", "your words"),
                     ("order they set", "order you set"), ("assignee: maintainer", "assignee: you"), ("the maintainer's", "your")):
            t = t.replace(a, b)
        t = re.sub(PERSON, "you", t)
        return re.sub(r"(^|[.!?:]\s+)(you|your)\b", lambda m: m.group(1) + m.group(2).capitalize(), t)
    t = t.replace("records their words", f"records {who}'s words").replace("order they set", f"order {who} set").replace("to them", f"to {who}")
    t = t.replace("assignee: maintainer", f"assignee: {who}")
    t = re.sub(PERSON, who, t)
    return re.sub(r"(^|[.!?:]\s+)" + re.escape(who), lambda m: m.group(1) + who[0].upper() + who[1:], t)


def swatch(k):
    return f'<span class="qc-role"><i style="background:var(--qc-role-{S.ROLE_TOKEN[k]})"></i>{e(ROLE_NAME.get(k, S.RK[k][0]))}</span>'


def stag(s):
    return S.tag("New", "new") if s["s"] == "new" else S.tag("In use")


def zone_list(cur):
    out = []
    for zi, (zn, zs) in enumerate(S.ZONES):
        rows = "".join(
            f'<a class="qc-row" href="#s{i + 1}" data-i="{i}"{" aria-current=true" if i == cur else ""}><span class="n">{i + 1:02d}</span>'
            f'<span class="t">{e(site_copy(s["t"]))}</span><span></span></a>'
            for i, s in enumerate(S.ST) if s["z"] == zi)
        out.append(f'<section><div class="qc-zone">{zi + 1}. {e(zn)}<span>{e(site_copy(zs))}</span></div>{rows}</section>')
    return "".join(out)


# stations where the issue waits for you (the reader, the human in the loop): named, not derived from the role order (station 7 lists the app session first)
WAITS = {"Candidate for the maintainer", "The maintainer decides", "Design frames", "Promote to prod"}
if not WAITS <= {x["t"] for x in S.ST}:
    raise SystemExit("a waiting station was renamed in stations.json")


def waits(s):
    """The issue waits for you at the candidate, the decision and the promote stations."""
    return s["t"] in WAITS


def bar(cur):
    cells = []
    for i, s in enumerate(S.ST):
        cls = "done" if i < cur else ("wait" if waits(s) else "now") if i == cur else ""
        gap = " z" if i and s["z"] != S.ST[i - 1]["z"] else ""
        cells.append(f'<a class="c {cls}{gap}" href="#s{i + 1}" aria-label="Station {i + 1}: {e(site_copy(s["t"]))}" title="{i + 1:02d} {e(site_copy(s["t"]))}"></a>')
    return "".join(cells)


def card(cur):
    s = S.ST[cur]
    zone = S.ZONES[s["z"]][0]
    st = S.tag("Waiting for you", "you") if waits(s) else S.tag("At work: " + ROLE_NAME.get(s["r"][0], S.RK[s["r"][0]][0]))
    sets = "".join(S.tag(site_copy(x)) for x in s["l"]) or '<span class="muted">no label</span>'
    return (f'<div class="w-card" id="card"><div class="w-h"><b>#{ISSUE[0]}</b><span class="w-t">{e(ISSUE[1])}</span><span id="c-st">{st}</span></div>'
            f'<nav class="w-bar" id="c-bar" aria-label="Jump to a station">{bar(cur)}</nav>'
            f'<div class="w-f"><span id="c-at">Station {cur + 1} of {len(S.ST)} · {e(zone)}</span><span class="w-set">Sets: <span id="c-set">{sets}</span></span></div></div>')


FAILS = {"Pull request and gate": ("red-check", "Red check"), "Deploy to test": ("deploy", "Failed test deploy"),
         "Promote to prod": ("rollback", "Bad release on prod")}  # stations whose step can fail -> their row in Basics § When it breaks


_unknown = set(FAILS) - {s["t"] for s in S.ST}
if _unknown:
    raise SystemExit(f"loop page: FAILS names stations that do not exist: {sorted(_unknown)}")


def if_fails(s):
    if s["t"] not in FAILS:
        return ""
    k, n = FAILS[s["t"]]
    return f'<dt>If it fails</dt><dd><a class="qc-link" href="#b-{k}">When it breaks: {e(n)}</a></dd>'


LINKED = [("cold-read", ("cold read", "cold-read")), ("worktree", ("worktree",)), ("headless", ("headless",)), ("slice", ("slices",))]


def words(html_text, seen):
    """Link the first use on the page of each word Basics defines; frames link to #w-<slug>, the site to basics.html#w-<slug>."""
    for k, forms in LINKED:
        if k in seen:
            continue
        for f in forms:
            j = html_text.find(f)
            if j >= 0:
                html_text = html_text[:j] + f'<a class="qc-link" href="#w-{k}">{f}</a>' + html_text[j + len(f):]
                seen.add(k)
                break
    return html_text


def step(i, cur, seen):
    s = S.ST[i]
    labels = "".join(S.tag(site_copy(x)) for x in s["l"]) or '<span class="muted">none</span>'
    return (f'<article class="w-step{" on" if i == cur else ""}" id="s{i + 1}" data-i="{i}">'
            f'<div class="kick">Station {i + 1} of {len(S.ST)} · {e(S.ZONES[s["z"]][0])}</div><h2>{e(site_copy(s["t"]))}</h2>'
            f'<div class="meta">{stag(s)}<span class="muted">{e(site_copy(s["w"]))}</span></div><p class="d">{words(e(site_copy(s["d"])), seen)}</p>'
            f'<dl class="qc-dl"><dt>Who acts</dt><dd>{"".join(swatch(k) for k in s["r"])}</dd><dt>Labels</dt><dd>{labels}</dd>'
            f'<dt>Started by</dt><dd>{e(site_copy(s["sb"]))}</dd><dt>Done when</dt><dd>{e(site_copy(s["dw"]))}</dd>{K.uses_row(s["t"])}{more_row(s["t"])}{if_fails(s)}</dl>{next_btn(i)}</article>')


MORE = {"Competitive research": ("research", "Research and personas"), "Personas with use cases": ("research", "Research and personas"),
        "Milestone definition": ("research", "Research and personas"), "Design frames": ("design", "How design works")}
if set(MORE) - {s["t"] for s in S.ST}:
    raise SystemExit(f"walk: MORE names unknown stations: {sorted(set(MORE) - {s['t'] for s in S.ST})}")


def more_row(title):
    """A link to the page that explains a station in depth; frames link to #p-<page>, the site to <page>.html."""
    if title not in MORE:
        return ""
    p, n = MORE[title]
    return f'<dt>More</dt><dd><a class="qc-link" href="#p-{p}">{e(n)}</a></dd>'


def next_btn(i):
    """Next station, as a button under each station; at a zone's last station it names the next zone too."""
    if i + 1 >= len(S.ST):
        return ""
    n = S.ST[i + 1]
    zone = f"Next zone: {S.ZONES[n['z']][0]} · " if n["z"] != S.ST[i]["z"] else "Next: "
    return f'<a class="qc-btn w-next" href="#s{i + 2}">{e(zone + site_copy(n["t"]))} \u2193</a>'


CSS = """
/* the loop, visualised: map beside the walk */
.w-wrap{display:grid;grid-template-columns:var(--qc-split) 1fr}
.w-map{position:sticky;top:0;align-self:start;max-height:100vh;overflow:auto;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.w-map section .qc-row:first-of-type{border-top:0}
.w-main{min-width:0}
.w-intro{padding:28px 24px 8px}
.w-intro h1{font-size:var(--tw-fs-display);line-height:var(--tw-lh-display);margin-bottom:12px}
.w-intro p{font-size:18px;line-height:27px;max-width:62ch}
/* CO15 issue card: the example issue, its place in the loop, the labels the station sets */
.w-card{position:sticky;top:0;z-index:2;margin:16px 24px 8px;border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface);padding:12px 14px;display:flex;flex-direction:column;gap:10px}
.w-h{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.w-h b{font:700 15px var(--tw-font-alt);color:var(--tw-text-muted)}
.w-t{font-weight:600;font-size:17px;flex:1;min-width:0}
.w-bar{display:flex;gap:3px;height:28px}
.w-bar .c{flex:1;background:var(--tw-bg);border:var(--qc-rule) solid var(--tw-divider-strong)}
.w-bar .c:hover{outline:var(--qc-rule) solid var(--tw-accent);outline-offset:1px}
.w-bar .c.z{margin-left:7px}
.w-bar .c.done{background:var(--tw-success)}
.w-bar .c.now{background:var(--tw-accent)}
.w-bar .c.wait{background:var(--qc-role-you)}
.w-f{display:flex;justify-content:space-between;gap:8px 16px;flex-wrap:wrap;font-size:14px;color:var(--tw-text-2)}
.w-set,#c-set{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
/* the steps */
.w-step{scroll-margin-top:190px;margin:0 24px;padding:28px 0 28px 20px;border-left:var(--qc-stroke) solid var(--tw-divider);min-height:52vh}
.w-step.on{border-left-color:var(--tw-accent)}
.w-step h2{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1);margin:4px 0 8px}
.w-step .meta{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.w-step .d{max-width:62ch;margin:0 0 16px}
.w-step:last-child{min-height:70vh}
.w-next{margin-top:18px}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
@media (max-width:600px){
 .w-wrap{grid-template-columns:1fr}
 .w-map{display:none}
 .w-intro{padding:20px 16px 4px}.w-intro h1{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1)}
 .w-card{margin:12px 16px 4px}
 .w-bar{gap:2px;height:28px}.w-bar .c.z{margin-left:5px}
 .w-step{margin:0 16px;padding:24px 0 24px 14px}
}
"""

JS = """
(()=>{
if(document.documentElement.dataset.still==='1')return;
const D=%(data)s, steps=[...document.querySelectorAll('.w-step')], rows=[...document.querySelectorAll('.w-map .qc-row')];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tag=(t,c)=>'<span class="qc-tag '+(c||'')+'">'+esc(t)+'</span>';
let cur=-1;
function set(i){if(i===cur)return;cur=i;const s=D.S[i];
 steps.forEach((el,k)=>el.classList.toggle('on',k===i));
 document.querySelectorAll('.dg-col').forEach(c=>c.classList.toggle('on',+c.dataset.col===i));
 rows.forEach((el,k)=>{if(k===i){el.setAttribute('aria-current','true');el.scrollIntoView({block:'nearest'})}else el.removeAttribute('aria-current')});
 document.querySelectorAll('#c-bar .c').forEach((c,k)=>{c.classList.remove('done','now','wait');if(k<i)c.classList.add('done');else if(k===i)c.classList.add(s.u?'wait':'now')});
 document.getElementById('c-st').innerHTML=s.u?tag('Waiting for you','you'):tag('At work: '+s.a);
 document.getElementById('c-at').textContent='Station '+(i+1)+' of '+D.S.length+' · '+s.z;
 document.getElementById('c-set').innerHTML=s.l.length?s.l.map(x=>tag(x)).join(''):'<span class="muted">no label</span>';}
/* the active step is the last one whose top has passed a line near the top of the view (below its scroll margin), so it is the one you read */
function pick(els,map){let i=0;const m=parseFloat(getComputedStyle(els[0]).scrollMarginTop)||0, line=Math.max(innerHeight*.33,m+32);
 els.forEach((el,k)=>{if(el.getBoundingClientRect().top<=line)i=k;});
 if(innerHeight+scrollY>=document.documentElement.scrollHeight-2)i=els.length-1;
 set(map?map(i):i);}
let tick=0;const watch=(els,map)=>{const go=()=>{tick=0;pick(els,map);};addEventListener('scroll',()=>{if(!tick)tick=requestAnimationFrame(go);},{passive:true});addEventListener('resize',go);go();};
watch(steps);
document.querySelectorAll('.w-next').forEach(a=>a.addEventListener('click',()=>set(+a.getAttribute('href').slice(2)-1)));
})();
"""


def page(cur):
    seen = set()
    intro = ('<div class="w-intro"><div class="kick">The loop</div><h1>Follow one issue</h1>'
             f'<p>Issue #{ISSUE[0]} goes from an idea to a verified change in production. Scroll, and it passes all {len(S.ST)} stations: '
             'who acts at each one, and which labels it leaves behind. <b>New</b> marks a station added in the latest revision of the loop; '
             '<b>In use</b> one that has run for longer.</p>' + D.swimlane() + '</div>')
    steps = "".join(step(i, cur, seen) for i in range(len(S.ST)))
    if seen != {k for k, _ in LINKED}:
        raise SystemExit(f"loop page: words never linked: {sorted({k for k, _ in LINKED} - seen)}")
    return (HOME.site_top("loop") + f'<div class="w-wrap"><nav class="w-map" aria-label="Stations">{zone_list(cur)}</nav>'
            f'<main class="w-main">{intro}{card(cur)}' + steps + "</main></div>")


def data():
    return {"S": [{"z": S.ZONES[s["z"]][0], "u": waits(s), "a": ROLE_NAME.get(s["r"][0], S.RK[s["r"][0]][0]),
                   "l": [site_copy(x) for x in s["l"]]} for s in S.ST]}


def doc(theme, W, H, pre, still):
    still_attr = ' data-still="1"' if still else ''  # no backslash in the f-string: runs on Python 3.8+
    cur = S.slicing() if still else 0
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"{still_attr}><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H}"><title>The loop · q-circle</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/walk.css"></head><body>{page(cur)}'
            f'<script>{JS % {"data": json.dumps(data())}}</script></body></html>')


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "walk.css").write_text(CSS)
        (out / "11-loop-walk").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, H) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "11-loop-walk" / fn).write_text(doc(theme, W, H, "../../", True))
        h = HOME.swap(doc("light", 1280, 900, "../design/", False), '<a class="qc-tab" href="#" aria-current=page>The loop</a>', '<a class="qc-tab" href="loop.html" aria-current=page>The loop</a>')
        h = HOME.swap(h, '<a class="qc-tab" href="#">Basics</a>', '<a class="qc-tab" href="basics.html">Basics</a>')
        h = HOME.swap(h, '<a class="qc-tab" href="#">Get started</a>', '<a class="qc-tab" href="start.html">Get started</a>')
        h = h.replace('href="#w-', 'href="basics.html#w-').replace('href="#b-', 'href="basics.html#b-').replace('href="#k-', 'href="ships.html#k-').replace('href="#p-research"', 'href="research.html"').replace('href="#p-design"', 'href="design.html"')
        (design.resolve().parent / "site" / "loop.html").write_text(HOME.menu_link(h))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "walk.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, H) in S.WIDTHS.items():
            (out / f"S-walk-{theme}-{w}.html").write_text(doc(theme, W, H, "", True))
            (out / f"live-walk-{theme}-{w}.htm").write_text(doc(theme, W, H, "", False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
