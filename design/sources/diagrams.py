"""Diagrams of the loop (website): inline SVG in q-circle's slab style, each with optional motion.

Imported by home.py (the loop wheel), walk.py (the swimlane), labels.py (the label state machine) and basics.py
(where things live). CSS goes into screens.css (screens.py appends D.CSS when it writes it), so every page has it.
Motion rules, taken as ideas from diagram-design (MIT; not installed): the first frame is complete and static; motion only
adds emphasis (loop: a dot travels the wheel; step: one state lit at a time; reveal: parts appear in reading order);
prefers-reduced-motion and the shot mode (html[data-still]) show the static frame.
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402

e = S.e


def site_title(t):
    """A station title for the site, through walk.site_copy (imported late: walk imports this module)."""
    import walk
    return walk.site_copy(t)


CSS = """
/* diagrams (diagrams.py): slab strokes, paper and ink, role colours only for roles */
.dg{margin:14px 0 18px}
.dg svg{display:block;width:100%;height:auto}
.dg-scroll{overflow-x:auto;max-width:100%}.dg-scroll svg{min-width:640px}
.h-body:has(> .dg-scroll),.w-intro:has(> .dg-scroll){min-width:0}
.dg text{font:600 15px var(--tw-font);fill:var(--tw-text)}
.dg .dg-h{font:700 16px var(--tw-font-alt)}
.dg .dg-s{font:400 13px var(--tw-font);fill:var(--tw-text-muted)}
.dg .dg-box{fill:var(--tw-bg);stroke:var(--tw-divider-strong);stroke-width:3}
.dg .dg-soft{fill:var(--tw-surface);stroke:var(--tw-divider-strong);stroke-width:1.5}
.dg .dg-gate{stroke:var(--qc-role-you);stroke-width:4}
.dg .dg-line{fill:none;stroke:var(--tw-divider-strong);stroke-width:2.5}
.dg .dg-dash{fill:none;stroke:var(--tw-text-muted);stroke-width:2;stroke-dasharray:6 5}
.dg .dg-head{fill:var(--tw-divider-strong)}
.dg .dg-dot{fill:var(--tw-accent)}
.dg .dg-on .dg-box{fill:var(--tw-accent)}.dg .dg-on text{fill:var(--tw-on-accent)}
.dg .dg-cell{stroke:var(--tw-bg);stroke-width:2}
.dg .dg-col{fill:var(--tw-accent-soft);opacity:0}.dg .dg-col.on{opacity:1}
.dg-js .dg-rv{opacity:0;transition:opacity .5s}.dg-js .dg-rv.in{opacity:1}
.dg-cap{font-size:15px;line-height:22px;color:var(--tw-text-2);margin-top:6px}
.dg-live{display:block;min-height:22px;font-weight:700;color:var(--tw-accent-text)}
.dg .dg-pill{font:700 13px var(--tw-font);fill:var(--qc-on-status)}
.dg .dg-z .dg-box,.dg .dg-st .dg-box{transition:fill .3s}
.dg-track svg{max-width:400px}
.dg-states{max-width:460px;margin:16px 0 0}
@media (prefers-reduced-motion:reduce){.dg-js .dg-rv{opacity:1;transition:none}}
"""

# motion guard shared by every diagram script: no motion in shots or for reduced motion
GUARD = "const still=document.documentElement.dataset.still==='1'||matchMedia('(prefers-reduced-motion: reduce)').matches;"


def arrow_marker(mid):
    return (f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path class="dg-head" d="M0,0 L10,5 L0,10 z"/></marker></defs>')


# 1. the loop track (homepage) --------------------------------------------------------------------------------------
GATES = {"Decide": "your yes: scope", "Ship and learn": "your yes: prod"}   # zones that hold one of your yeses


def _wrap(text, n):
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + [cur]


def _zones():
    n = len(S.ZONES)
    count = [sum(1 for s in S.ST if s["z"] == z) for z in range(n)]
    return [(i, name, sub.replace("The maintainer's", "Your"), count[i], GATES.get(name)) for i, (name, sub) in enumerate(S.ZONES)]


def wheel():
    """Six zones as a track, top to bottom (the homepage puts it in the left column of How it works); the zones light in turn,
    holding longer where the loop waits for your yes; a dashed line takes what you learn back to the start."""
    mk = "dg-tr-a"
    Z = _zones()
    # narrow: one row per zone
    rh, rg, bw2 = 72, 18, 300
    tall = []
    for i, name, sub, cnt, gate in Z:
        y = i * (rh + rg)
        tall.append(f'<g class="dg-z" data-z="{i}"><rect class="dg-box{" dg-gate" if gate else ""}" x="0" y="{y}" width="{bw2}" height="{rh}"/>'
                    f'<text class="dg-h" x="14" y="{y + 28}">{i + 1:02d} {e(name)}</text>'
                    f'<text class="dg-s" x="14" y="{y + 52}">{e(sub)} · {cnt} stations</text></g>')
        if i < len(Z) - 1:
            tall.append(f'<path class="dg-line" d="M40,{y + rh + 2} L40,{y + rh + rg - 2}" marker-end="url(#{mk}n)"/>')
        if gate:
            tall.append(f'<rect x="{bw2 - 92}" y="{y + 12}" width="80" height="24" rx="12" style="fill:var(--qc-role-you)"/>'
                        f'<text class="dg-pill" x="{bw2 - 52}" y="{y + 29}" text-anchor="middle">your yes</text>')
    H2 = len(Z) * (rh + rg) - rg
    tall.append(f'<path class="dg-dash" d="M{bw2 + 2},{H2 - rh / 2} L{bw2 + 26},{H2 - rh / 2} L{bw2 + 26},{rh / 2} L{bw2 + 6},{rh / 2}" marker-end="url(#{mk}n)"/>'
                f'<text class="dg-s" transform="translate({bw2 + 44},{H2 / 2}) rotate(90)" text-anchor="middle">what you learn becomes the next idea</text>')
    svg_n = (f'<svg class="dg-narrow" viewBox="-3 -3 {bw2 + 58} {H2 + 8}" role="img" aria-labelledby="dg-tn-t"><title id="dg-tn-t">The loop: six zones, '
             f'top to bottom.</title>{arrow_marker(mk + "n")}{"".join(tall)}</svg>')
    holds = [2600 if g else 1300 for *_, g in Z]
    js = ("(()=>{" + GUARD + "if(still)return;const H=" + json.dumps(holds) + ";let z=0;"
          "const g=[...document.querySelectorAll('.dg-track .dg-z')],now=document.getElementById('dg-now');"
          "const N=" + json.dumps([f"{i + 1:02d} {n}" + (f": waits for {g_.replace('your yes: ', 'your yes on ')}" if g_ else "") for i, n, _, _, g_ in Z]) + ";"
          "function tick(){g.forEach(x=>x.classList.toggle('dg-on',+x.dataset.z===z));if(now)now.textContent='Now: '+N[z];"
          "const t=H[z];z=(z+1)%H.length;setTimeout(tick,t);}tick();})();")
    return (f'<figure class="dg dg-track">{svg_n}'
            '<figcaption class="dg-cap"><span class="dg-live" id="dg-now" aria-live="off"></span><b>Each issue goes through the six zones in order.</b> '
            'Agents do the work in four of them. The loop stops twice for you: once to say what gets built, once to let it reach production.'
            '</figcaption></figure><script>' + js + '</script>')


# 2. the swimlane (loop page) ---------------------------------------------------------------------------------------
LANES = [("you", "You"), ("product", "Product"), ("marketing", "Marketing"), ("architect", "Architect"), ("design", "Design"),
         ("app", "App session"), ("auto", "Agents"), ("wa", "Wiki-agent")]


def swimlane():
    lw, cw, rh, top = 120, 26, 28, 34
    W = lw + cw * len(S.ST) + 4
    H = top + rh * len(LANES) + 4
    cols = "".join(f'<rect class="dg-col" data-col="{i}" x="{lw + cw * i}" y="0" width="{cw}" height="{H}"/>' for i in range(len(S.ST)))
    nums = "".join(f'<text class="dg-s" x="{lw + cw * i + cw / 2:.0f}" y="22" text-anchor="middle">{i + 1}</text>' for i in range(len(S.ST)))
    rows = []
    for j, (k, name) in enumerate(LANES):
        y = top + rh * j
        rows.append(f'<text x="0" y="{y + 19}">{e(name)}</text><line class="dg-dash" x1="{lw}" y1="{y + rh}" x2="{W}" y2="{y + rh}" style="stroke-dasharray:2 4;stroke-width:1"/>')
        for i, s in enumerate(S.ST):
            if k in s["r"]:
                rows.append(f'<rect class="dg-cell" x="{lw + cw * i + 3}" y="{y + 4}" width="{cw - 6}" height="{rh - 8}" '
                            f'style="fill:var(--qc-role-{S.ROLE_TOKEN[k]})"><title>{i + 1:02d} {e(site_title(s["t"]))}: {e(name)}</title></rect>')
    zones, x0 = [], lw
    for z, (name, _) in enumerate(S.ZONES):
        n = sum(1 for s in S.ST if s["z"] == z)
        zones.append(f'<line class="dg-line" x1="{x0}" y1="28" x2="{x0}" y2="{H}" style="stroke-width:1.5"/>')
        x0 += cw * n
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="dg-s-t"><title id="dg-s-t">Who acts at each of the {len(S.ST)} stations: '
           f'one row per role, one column per station.</title>{cols}{nums}{"".join(zones)}{"".join(rows)}</svg>')
    return (f'<figure class="dg dg-swim dg-scroll">{svg}<figcaption class="dg-cap">Who acts where: one row per role, one column per station. '
            'The column of the station you are reading is lit.</figcaption></figure>')


SWIM_JS = "document.querySelectorAll('.dg-col').forEach(c=>c.classList.toggle('on',+c.dataset.col===i));"


# 3. the label state machine (labels page, left column) -------------------------------------------------------------
PATH = ["needs-triage", "triaged", "candidate", "approved", "sliced", "in-progress", "to-verify", "closed"]
SIDE = {"needs-info": 0, "possible-duplicate": 1}   # beside the path, at the row of the status they branch from
YOURS = {"candidate", "to-verify", "possible-duplicate"}   # wait on you (assigned to you)


def states():
    bw, bh, rg, x1, x2 = 176, 40, 32, 44, 272
    pos = {n: (x1, i * (bh + rg)) for i, n in enumerate(PATH)}
    pos.update({n: (x2, r * (bh + rg)) for n, r in SIDE.items()})
    mk = "dg-sm-a"
    cy = lambda n: pos[n][1] + bh / 2
    edges = [f'<path class="dg-line" d="M{x1 + 40},{pos[a][1] + bh + 2} L{x1 + 40},{pos[b][1] - 2}" marker-end="url(#{mk})"/>'
             for a, b in zip(PATH, PATH[1:])]
    edges += [
        f'<path class="dg-line" d="M{x1 + bw + 2},{cy("needs-triage") - 7} L{x2 - 2},{cy("needs-info") - 7}" marker-end="url(#{mk})"/>',
        f'<path class="dg-line" d="M{x2 - 2},{cy("needs-info") + 7} L{x1 + bw + 2},{cy("needs-triage") + 7}" marker-end="url(#{mk})"/>',
        f'<path class="dg-dash" d="M{x1 + bw - 20},{pos["needs-triage"][1] + bh + 2} L{x2 + 20},{pos["possible-duplicate"][1] - 2}" marker-end="url(#{mk})"/>',
        f'<path class="dg-line" d="M{x2 - 2},{cy("possible-duplicate")} L{x1 + bw + 2},{cy("triaged")}" marker-end="url(#{mk})"/>',
    ]
    bx = 16
    edges.append(f'<path class="dg-dash" d="M{x1 - 2},{cy("triaged")} L{bx},{cy("triaged")} L{bx},{cy("sliced")} L{x1 - 4},{cy("sliced")}" marker-end="url(#{mk})"/>'
                 f'<text class="dg-s" transform="translate({bx - 6},{(cy("triaged") + cy("sliced")) / 2}) rotate(-90)" text-anchor="middle">bugs</text>')
    nodes = [f'<g class="dg-st" data-st="{e(n)}"><rect class="dg-box{" dg-gate" if n in YOURS else ""}" x="{x}" y="{y}" width="{bw}" height="{bh}"/>'
             f'<text x="{x + 12}" y="{y + 25}">{e(n)}</text></g>' for n, (x, y) in pos.items()]
    H = len(PATH) * (bh + rg) - rg
    svg = (f'<svg viewBox="-3 -3 {x2 + bw + 8} {H + 8}" role="img" aria-labelledby="dg-sm-t"><title id="dg-sm-t">The status labels top to bottom: '
           'needs-triage, triaged, candidate, approved, sliced, in-progress, to-verify, closed; needs-info and possible-duplicate branch off triage; '
           f'bugs go from triaged straight to sliced.</title>{arrow_marker(mk)}{"".join(edges)}{"".join(nodes)}</svg>')
    js = ("(()=>{" + GUARD + "if(still)return;const P=" + json.dumps(PATH) + ";let k=0;"
          "const g=[...document.querySelectorAll('.dg-st')];"
          "setInterval(()=>{g.forEach(x=>x.classList.toggle('dg-on',x.dataset.st===P[k]));k=(k+1)%P.length;},1400);})();")
    return (f'<figure class="dg dg-states">{svg}<figcaption class="dg-cap">One issue steps down its statuses. '
            'Pink ones wait on you; dashed lines are the exceptions. Bugs go from triaged straight to sliced and close once on test.</figcaption></figure><script>' + js + '</script>')


# 4. where things live (Basics) -------------------------------------------------------------------------------------
def where():
    mk = "dg-wh-a"
    col = lambda x, title, sub: (f'<g class="dg-rv"><rect class="dg-soft" x="{x}" y="0" width="210" height="340"/>'
                                 f'<text class="dg-h" x="{x + 14}" y="28">{e(title)}</text><text class="dg-s" x="{x + 14}" y="48">{e(sub)}</text></g>')
    box = lambda x, y, h, title, lines, gate=False: (
        f'<g class="dg-rv"><rect class="dg-box{" dg-gate" if gate else ""}" x="{x}" y="{y}" width="182" height="{h}"/>'
        f'<text class="dg-h" x="{x + 12}" y="{y + 26}">{e(title)}</text>'
        + "".join(f'<text class="dg-s" x="{x + 12}" y="{y + 48 + 18 * i}">{e(t)}</text>' for i, t in enumerate(lines)) + "</g>")
    arr = lambda d, label, lx, ly: (f'<g class="dg-rv"><path class="dg-line" d="{d}" marker-end="url(#{mk})"/>'
                                    f'<text class="dg-s" x="{lx}" y="{ly}" text-anchor="middle">{e(label)}</text></g>')
    parts = [
        col(0, "Your computer", "Claude Code"), col(255, "GitHub", "private repos"), col(510, "Hosts", "your servers"),
        box(14, 70, 112, "Sessions", ["wiki-agent", "one per app", "role sessions"]),
        box(14, 200, 112, "Worktrees", ["one per task,", "on its own branch"]),
        box(269, 70, 112, "q-circle repo", ["the wiki: ideas, roles,", "handoffs, decisions, rules"]),
        box(269, 200, 112, "App repo", ["code, issues, labels,", "pull requests, the check"]),
        box(524, 70, 100, "Test", ["every change first,", "disposable data"]),
        box(524, 214, 112, "Prod", ["real data, backed up", "only on your yes"], gate=True),
        arr("M196,112 L265,112", "read, write", 230, 104),
        arr("M196,250 L265,250", "pull request", 230, 242),
        arr("M451,250 C484,250 488,130 520,124", "deploy", 470, 178),
        arr("M600,170 L600,210", "promote", 650, 196),
    ]
    svg = (f'<svg viewBox="0 0 720 344" role="img" aria-labelledby="dg-wh-t"><title id="dg-wh-t">Where things live: sessions and worktrees on '
           'your computer; the q-circle repo with the wiki and each app repo on GitHub; test and prod on your hosts.</title>'
           f'{arrow_marker(mk)}{"".join(parts)}</svg>')
    js = ("(()=>{" + GUARD + "const f=document.querySelector('.dg-where');if(still||!f||!('IntersectionObserver' in window))return;f.classList.add('dg-js');"
          "const p=[...f.querySelectorAll('.dg-rv')];new IntersectionObserver((es,o)=>{es.forEach(en=>{if(en.isIntersecting){"
          "p.forEach((x,i)=>setTimeout(()=>x.classList.add('in'),i*180));o.disconnect();}})},{threshold:.3}).observe(f);})();")
    return (f'<figure class="dg dg-where dg-scroll">{svg}<figcaption class="dg-cap">Context lives in the q-circle repo, the work in each app repo. '
            'A change reaches prod only from test, and only on your yes.</figcaption></figure><script>' + js + '</script>')
