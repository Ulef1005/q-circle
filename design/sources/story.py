"""How it came about (website phase 6): the problems you run into when you build with AI agents, and the piece each one added.

python3 story.py <out> <design-dir>
  <out> = <design>/screens: writes 14-story/<theme>.html and <theme>-1280.html plus story.css, and the site's live page
  site/story.html; else a flat scratch build: S-story-<theme>-<w>.html (still frames: the finished toolkit) and
  live-story-<theme>-<w>.htm with the design files beside them.
Every step is in the page as text; the toolkit beside it (CO18) only marks what is added as the reader scrolls, so the
page reads the same with reduced motion or without JavaScript. Copy says "you" and names no person, repo or app.
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as H  # noqa: E402

e = S.e

# (problem, what happens, what you add, the piece it adds to your toolkit)
STEPS = [
    ("Chats forget everything",
     "You start like everyone: a chat, a good idea, a good answer. Next morning, a new chat. The agent has never heard of you. "
     "By Friday you have explained your project four times and are starting to sound like a recording.",
     "A wiki the agent keeps itself: plain markdown pages in git. It reads them before it answers and writes down what it learns.",
     "The wiki"),
    ("The agent tidies up. For good",
     "You ask it to merge two pages. It merges them so well that half of one is gone. Nobody asked for that; it just looked cleaner.",
     "One rule above the others: before deleting a file or leaving out content, stop and ask what it holds and where it belongs.",
     "Ask before deleting"),
    ("The wiki grows wild",
     "A few hundred pages later: links that lead nowhere, pages of four thousand words, and three pages that disagree about the same router.",
     "Written rules for every page type, a lint check before every commit, and later a daily lint agent that fixes the clear cases and leaves the rest to you.",
     "Rules and lint"),
    ("Every app is a snowflake",
     "By the third app every repo has its own folders, its own test command and its own idea of done. Each one is lovely. None of them is like the others.",
     "One app standard: a template every app starts from, the same stages, and a gate script that has to pass before anything lands.",
     "The app standard"),
    ("Sessions trip over each other",
     "One session per project sounds tidy, until four of them push to the wiki at once and one rewrites the rule the others just followed.",
     "One guardian session, the wiki-agent. It owns the rules and the main branch, and passes your decisions to the others with your words quoted.",
     "The wiki-agent"),
    ("Clearing is a goodbye",
     "The conversation fills up, you clear it, and the session greets you like a stranger. Everything it knew about the work went with it.",
     "A handoff at every stop: what changed, what is open, the next step. The next start reads it first, with its age and the commits since.",
     "Handoffs"),
    ("Green tests, broken production",
     "Every test passes. The app in production does not start. The tests were right; they just tested something else.",
     "A test instance for every app. A change goes there first, production only with your yes, and the issue closes with proof from production.",
     "Test, then production"),
    ("Two sessions, one checkout",
     "Two sessions edit the same checkout. One leaves a half-written file, and a job that runs at night trips over it.",
     "One git worktree per session, and a clearance from the wiki-agent before every push.",
     "Worktrees"),
    ("Every app looks different",
     "Agents design the way they code: fast, and each in its own style. Your apps start to look like a flea market.",
     "A design standard: tokens, components and a frame for every screen, approved by you in writing before anything is built.",
     "Design approvals"),
    ("The same question, again",
     "“Who is this for?” You answered that. Twice. Last week.",
     "Roles that advise from their own page (product, marketing, design, later an architect) and a decision log per role and project, "
     "so a decided question is looked up, not asked again.",
     "Roles and decision logs"),
    ("The author grades its own homework",
     "The model that wrote the code reviews it and finds it excellent. Unsurprisingly.",
     "A coder chain that drafts and a reviewer chain that reviews, read-only and from another model family than the author, before anything lands.",
     "Model chains"),
    ("Out of quota at 80 percent",
     "Halfway through a big refactor the usage limit hits, and everything stops where it stands.",
     "The chains run in a fixed order and skip a model low on quota, subagents run on cheaper models, and when every step fails the session asks you instead of improvising.",
     "Quota rules"),
    ("Ideas lost, issues nobody can build",
     "Ideas live in old chats. The issues that do get filed say “make it better”, and an agent builds exactly that.",
     "One lifecycle of " + str(len(S.ST)) + " stations: ideas land in the wiki and become issues, issues are sliced against the code with a check for done, and only then does an agent build them.",
     "The lifecycle"),
    ("It works. Only you use it",
     "Everything runs: ideas in, apps out. And it lives in one private wiki where nobody else can use it.",
     "Write it all down so it runs for anyone: the skills, the scripts, the roles and this site.",
     "q-circle"),
]
ICON_PLAY = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" style="margin-right:8px"><path d="M6 4l14 8-14 8z" fill="currentColor"/></svg>'
STILL = len(STEPS) - 1   # the still frame shows the finished toolkit

CSS = """
/* how it came about: the story beside the toolkit it builds (CO18) */
.y-wrap{display:grid;grid-template-columns:var(--qc-split) 1fr}
.y-kit{position:sticky;top:0;align-self:start;max-height:100vh;overflow:auto;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.y-kit .qc-zone span b{font-weight:700}
.y-kit ol{list-style:none}
.y-kit li{display:grid;grid-template-columns:36px 1fr;gap:10px;align-items:center;min-height:44px;padding:8px 16px;border-bottom:var(--qc-rule) solid var(--tw-divider-strong);
 color:var(--tw-text-muted);transition:background-color .35s,color .35s}
.y-kit li b{font:700 15px/1 var(--tw-font-alt)}
.y-kit li span{font-weight:600}
.y-kit li.add{color:var(--tw-text);background:var(--tw-surface)}
.y-kit li.add b{color:var(--tw-text)}
.y-kit li.now{background:var(--tw-accent);color:var(--tw-on-accent)}
.y-kit li.now b{color:var(--tw-on-accent)}
.y-main{min-width:0}
.y-intro{padding:28px 24px 8px}
.y-intro h1{font-size:var(--tw-fs-display);line-height:var(--tw-lh-display);margin-bottom:12px}
.y-intro p{font-size:18px;line-height:27px;max-width:62ch}
.y-vid{margin-top:14px}
.y-bar{display:none}
.y-step{margin:0 24px;padding:28px 0 28px 16px;border-left:var(--qc-stroke) solid var(--tw-divider);min-height:52vh}
.y-step.on{border-left-color:var(--tw-accent)}
.y-step,.y-next{scroll-margin-top:16px}
.y-nb{margin-top:18px}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
.y-step .kick{font-size:14px;color:var(--tw-text-2);margin-bottom:4px}
.y-step h2{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1);margin-bottom:12px}
.y-step p{font-size:18px;line-height:27px;max-width:62ch;margin-bottom:14px}
.y-fix{border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-surface);padding:12px 16px;max-width:62ch}
.y-fix h3{font-size:16px;margin-bottom:4px}
.y-fix p{font-size:17px;line-height:25px;margin:0 0 10px}
.y-kit li.y-open{color:var(--tw-text-2);border:var(--qc-rule) dashed var(--tw-divider-strong);border-left:0;border-right:0}
.y-next{margin:0 24px;padding:28px 0 28px 16px;border-left:var(--qc-stroke) dashed var(--tw-divider-strong)}
.y-next .kick{font-size:14px;color:var(--tw-text-2);margin-bottom:4px}
.y-next h2{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1);margin-bottom:12px}
.y-next p{font-size:18px;line-height:27px;max-width:62ch;margin-bottom:14px}
.y-end{padding:28px 24px 40px;display:flex;gap:10px;flex-wrap:wrap}
@media (prefers-reduced-motion:reduce){.y-kit li{transition:none}}
@media (max-width:600px){
 .y-wrap{grid-template-columns:1fr}
 .y-kit{display:none}
 .y-bar{display:flex;flex-direction:column;gap:8px;position:sticky;top:0;z-index:2;margin:12px 16px 4px;padding:10px 12px;
  border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface)}
 .y-bar .cells{display:flex;gap:3px;height:20px}
 .y-bar .cells i{flex:1;border:var(--qc-rule) solid var(--tw-divider-strong)}
 .y-bar .cells i.add{background:var(--tw-success)}
 .y-bar .cells i.now{background:var(--tw-accent)}
 .y-bar span{font-size:15px;font-weight:600}
 .y-step,.y-next{scroll-margin-top:96px}
 .y-step{margin:0 16px;padding:24px 0 24px 14px;min-height:0}
 .y-next{margin:0 16px;padding:24px 0 24px 14px}
}
"""

JS = """
(()=>{
if(document.documentElement.dataset.still==='1')return;
const steps=[...document.querySelectorAll('.y-step')], kit=[...document.querySelectorAll('.y-kit li:not(.y-open)')], cells=[...document.querySelectorAll('.y-bar .cells i')];
const N=steps.length, label=document.getElementById('y-now'), count=document.getElementById('y-count');
let cur=-1;
function set(i){if(i===cur)return;cur=i;
 steps.forEach((el,k)=>el.classList.toggle('on',k===i));
 [kit,cells].forEach(list=>list.forEach((el,k)=>{el.classList.toggle('add',k<=i);el.classList.toggle('now',k===i)}));
 if(kit[i])kit[i].scrollIntoView({block:'nearest'});
 count.textContent=(i+1)+' of '+N;
 label.textContent=steps[i].dataset.piece;}
/* the active step is the last one whose top has passed a line near the top of the view (below its scroll margin), so it is the one you read */
function pick(els,map){let i=0;const m=parseFloat(getComputedStyle(els[0]).scrollMarginTop)||0, line=Math.max(innerHeight*.33,m+32);
 els.forEach((el,k)=>{if(el.getBoundingClientRect().top<=line)i=k;});
 if(innerHeight+scrollY>=document.documentElement.scrollHeight-2)i=els.length-1;
 set(map?map(i):i);}
let tick=0;const watch=(els,map)=>{const go=()=>{tick=0;pick(els,map);};addEventListener('scroll',()=>{if(!tick)tick=requestAnimationFrame(go);},{passive:true});addEventListener('resize',go);go();};
const nx=document.getElementById('next'), els=nx?[...steps,nx]:steps;
watch(els,i=>Math.min(i,N-1));
})();
"""


def kit(cur):
    rows = "".join(f'<li class="{"add" if i <= cur else ""}{" now" if i == cur else ""}"><b>{i + 1:02d}</b><span>{e(p)}</span></li>'
                   for i, (_, _, _, p) in enumerate(STEPS))
    rows += '<li class="y-open"><b>15</b><span>Your idea</span></li>'
    return (f'<aside class="y-kit" aria-label="Your toolkit"><div class="qc-zone">Your toolkit<span><b id="y-count">{cur + 1} of {len(STEPS)}</b></span></div>'
            f'<ol>{rows}</ol></aside>')


def bar(cur):
    cells = "".join(f'<i class="{"add" if i <= cur else ""}{" now" if i == cur else ""}"></i>' for i in range(len(STEPS)))
    return (f'<div class="y-bar" aria-hidden="true"><div class="cells">{cells}</div>'
            f'<span>Toolkit: <span id="y-now">{e(STEPS[cur][3])}</span></span></div>')


def step(i, cur):
    title, problem, fix, piece = STEPS[i]
    return (f'<article class="y-step{" on" if i == cur else ""}" id="p{i + 1}" data-i="{i}" data-piece="{e(piece)}">'
            f'<div class="kick">Problem {i + 1} of {len(STEPS)}</div><h2>{e(title)}</h2><p>{e(problem)}</p>'
            f'<div class="y-fix"><h3>What you add</h3><p>{e(fix)}</p>{S.tag("Adds: " + piece, "done")}</div>{next_btn(i)}</article>')


def next_btn(i):
    """Next problem, as a button under each problem; the last one leads to problem 15, What's next?"""
    if i + 1 < len(STEPS):
        return f'<a class="qc-btn y-nb" href="#p{i + 2}">Next: problem {i + 2} \u00b7 {e(STEPS[i + 1][0])} \u2193</a>'
    return f'<a class="qc-btn y-nb" href="#next">Next: problem {i + 2} \u00b7 What\u2019s next? \u2193</a>'


def page(cur):
    intro = ('<div class="y-intro"><div class="kick">How it came about</div><h1>Fourteen problems, fourteen fixes</h1>'
             '<p>Get a coffee. Building with AI agents goes well for about a day, then the problems start, always in the same order. '
             'Here they are, each with the piece that fixed it. Scroll, and your toolkit fills up. The last piece is q-circle.</p>'
             f'<p class="y-vid"><a class="qc-btn" href="site:story.mp4">{ICON_PLAY}Watch it: 90 seconds, no sound</a></p></div>')
    nxt = ('<section class="y-next" id="next"><div class="kick">Problem 15</div><h2>What\u2019s next? We have no idea</h2>'
           '<p>Every piece in your toolkit came from a problem nobody saw coming. The next one is already out there, '
           'probably in your first week. Help us find it: share the problem you ran into, or the piece you would add.</p>'
           '<div class="y-fix"><h3>Share an idea</h3><p>Open an issue with the idea template in the q-circle repo. '
           'The good ones become the next piece.</p>'
           f'<div class="h-start"><a class="qc-btn" href="{H.REPO_URL}/issues/new/choose">Share an idea</a></div></div></section>')
    end = '<div class="y-end"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">Get started</a></div>'
    return (H.site_top("story") + f'<div class="y-wrap">{kit(cur)}<main class="y-main">{intro}{bar(cur)}'
            + "".join(step(i, cur) for i in range(len(STEPS))) + nxt + end + "</main></div>")


def doc(theme, W, Hh, pre, still):
    still_attr = ' data-still="1"' if still else ''
    cur = STILL if still else 0
    return H.page_links((f'<!DOCTYPE html><html lang="en" class="tw-{theme}"{still_attr}><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {Hh}"><title>How it came about · q-circle</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/story.css"></head><body>{page(cur)}<script>{JS}</script></body></html>'), pre)


def site_links(h):
    h = H.swap(h, '<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>')
    h = H.swap(h, '<a class="qc-btn" href="#">Get started</a>', '<a class="qc-btn" href="start.html">Get started</a>')
    return H.menu_link(H.site_tabs(h))


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "story.css").write_text(CSS)
        (out / "14-story").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "14-story" / fn).write_text(doc(theme, W, Hh, "../../", True))
        (design.resolve().parent / "site" / "story.html").write_text(site_links(doc("light", 1280, 900, "../design/", False)))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "story.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-story-{theme}-{w}.html").write_text(doc(theme, W, Hh, "", True))
            (out / f"live-story-{theme}-{w}.htm").write_text(doc(theme, W, Hh, "", False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
