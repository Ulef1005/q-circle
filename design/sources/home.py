"""Homepage, round 1 (website phase 3): why q-circle exists, with the parallel build lanes animation.

python3 home.py <out> <design-dir>
  <out> = <design>/screens: writes 10-home/<theme>.html and <theme>-1280.html plus home.css (the committed layout)
  and the site's live homepage, site/index.html;
  else a flat scratch build: S-home-<theme>-<w>.html (still frames for shooting), live-home-<theme>-<w>.htm (.htm so shoot.py skips it)
  (the animation running) and home.css, with tokens/, fonts/, components/ and screens.css copied beside them.
Site copy never names a person: the human in the loop is "you", the reader. Zones and stations come from stations.json.
"""
import json, pathlib, re, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import diagrams as D  # noqa: E402
import iconset as IC  # noqa: E402

e = S.e
ZONES = [(n, sub.replace("The maintainer's yes", "Your yes")) for n, sub in S.ZONES]
SHORT = ["Discover", "Define", "Decide", "Plan", "Build", "Ship"]
WHO = ["Marketing agent", "Product agent", "You", "Architect agent", "Coder & reviewer agent", "App session"]
IDEAS = ["Lend a book to a friend", "Import from a CSV file", "Series in reading order"]   # the inbox at the start
APP = "Reading list"
WORK = ["Researching", "Writing the issue", "Deciding", "Slicing", "Building", "Testing on test"]   # what the worker does
DONE = [["Researched"], ["Issue filed"], ["Approved"], ["Sliced", "Accepted"], ["Review", "Gate", "CI"], ["Tests", "Prod yes"]]   # the checks a zone passes
FAIL = "Test failed"
DECIDE = 2
# (issue number, title, start stage) per lane; the animation advances each lane one stage per tick
LANES = [(46, "Rate a book out of five", 0), (45, "Reading goal for the year", 1), (44, "Export the list", 2),
         (43, "Search by title or author", 3), (42, "Mark a book as done, with a note", 4), (41, "Dark mode", 5)]   # one issue per zone
SHIPPED = 17
if not all(0 <= s <= 5 for _, _, s in LANES):
    raise SystemExit("home: every LANES stage must be a zone, 0 to 5")

CSS = """
/* home: hero */
.h-intro{padding:20px 16px;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-intro p{font-size:20px;line-height:30px;max-width:72ch}
/* home: the agent coach, right under the claim */
.h-coach{display:grid;grid-template-columns:var(--qc-split) 1fr;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong);background:color-mix(in srgb,var(--tw-accent) 14%,var(--tw-surface))}
.h-coach>div{padding:28px 24px;min-width:0}
.h-coach>div:first-child{padding-left:16px;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-coach h2{font-size:32px;line-height:38px;text-wrap:balance}
.h-coach p{font-size:18px;line-height:27px;max-width:62ch}
.h-coach .say{display:block;margin:16px 0;padding:12px 14px;border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-bg);font:15px/23px ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere;user-select:all}
@media (max-width:600px){.h-coach{grid-template-columns:1fr}.h-coach>div{padding:20px 16px}.h-coach>div:first-child{border-right:0;padding-bottom:0}.h-coach h2{font-size:26px;line-height:32px}}
.h-hero{display:grid;grid-template-columns:var(--qc-split) 1fr;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-say{padding:32px 16px;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-say h1{font-size:var(--tw-fs-display);line-height:var(--tw-lh-display);margin-bottom:16px;text-wrap:balance}
.h-pitch{padding:32px 24px;align-self:end}
.h-pitch .lead{font-size:18px;line-height:27px;margin-bottom:22px;max-width:52ch}
.h-say h1{margin-bottom:0}
.h-run{border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-act{display:flex;gap:10px;flex-wrap:wrap}
/* CO14 build board: one column per zone, issue cards move right; the Decide column waits for you */
.lanes{padding:24px;display:flex;flex-direction:column;gap:14px;min-width:0}
.lanes-h{display:flex;flex-direction:column;gap:2px}
.lanes-h h2{font-size:20px}
.lanes-h .muted{font-size:13px}
.board{display:grid;grid-template-columns:minmax(0,.85fr) repeat(6,minmax(0,1fr)) minmax(0,.95fr);gap:8px}
.col{border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-surface);display:flex;flex-direction:column}
.col.edge{background:var(--tw-bg);border-style:dashed}
.ideas{display:flex;flex-direction:column;gap:6px;padding:8px;height:354px;overflow:hidden}
.idea{border:var(--qc-rule) dashed var(--tw-divider-strong);background:var(--tw-surface);padding:5px 7px;font-size:13px;line-height:17px}
.app{margin:8px;border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-bg);padding:10px;display:flex;flex-direction:column;gap:4px}
.app b{font:700 15px var(--tw-font-alt)}
.app .ver{font:700 30px/1.1 var(--tw-font-alt);color:var(--tw-accent-text);display:inline-block}
.app.hit{outline:4px solid var(--tw-success);outline-offset:2px}
.app small{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;height:48px;font-size:12px;line-height:16px;color:var(--tw-text-muted)}
.col.you{background:color-mix(in srgb,var(--qc-role-you) 14%,var(--tw-surface))}
.col-h{min-height:56px;padding:8px 10px;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.col-h b{display:block;font:700 15px/20px var(--tw-font-alt)}
.col-h small{font-size:13px;color:var(--tw-text-muted)}
.col.you .col-h small{color:var(--tw-text);font-weight:700}
.cards{display:flex;flex-direction:column;gap:6px;padding:8px;height:354px}
.card{border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-bg);padding:6px 8px;font-size:14px;line-height:18px;height:166px;display:flex;flex-direction:column;gap:3px;overflow:hidden}
.card b{display:block;font:700 12px var(--tw-font-alt);color:var(--tw-text-muted)}
.card .tt{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:36px}
.card>*{flex:none;min-width:0}
.card .who{display:flex;align-items:flex-start;gap:6px;font-size:12px;line-height:16px;margin-top:auto;height:32px}
.card .who span{min-width:0}.card .who i,.card .who u{display:block;font-style:normal;text-decoration:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.card .who i{font-weight:700}
.card .who em{margin-top:4px}
.card .who em{flex:none;width:8px;height:8px;border-radius:50%;background:var(--tw-accent)}
.card.human .who em,.card.human .bar span{background:var(--qc-role-you)}
.card.working .who em{animation:dot 1s ease-in-out infinite}
@keyframes dot{50%{transform:scale(1.6);opacity:.5}}
.card .bar{height:7px;background:var(--tw-divider);overflow:hidden}
.card .bar span{display:block;height:100%;width:0;background-color:var(--tw-accent);
 background-image:repeating-linear-gradient(-45deg,rgba(255,255,255,.35) 0 6px,transparent 6px 12px);background-size:17px 17px}
.card.working .bar span{animation:stripes .8s linear infinite}
@keyframes stripes{to{background-position:17px 0}}
.card.checked .bar span{background-color:var(--tw-success)}
.card.checked .res.fail~*,.card:has(.res.fail) .bar span{background-color:var(--tw-danger)}
.card .res{font-size:11px;line-height:15px;font-weight:700;height:49px;overflow:hidden;display:flex;flex-wrap:wrap;gap:2px 3px;align-content:flex-start}
.card .res .ok{background:var(--tw-success);color:var(--qc-on-status);padding:0 4px;white-space:nowrap}
.card .res.fail{color:var(--tw-danger)}
.card.moving{outline:3px solid var(--tw-accent);outline-offset:1px;position:relative;z-index:1}
@media (prefers-reduced-motion:reduce){.card.working .who em,.card.working .bar span{animation:none}}
.h-count{display:flex;align-items:baseline;gap:10px;border-top:var(--qc-rule) solid var(--tw-divider-strong);padding-top:12px}
.h-count b{font:700 40px/1 var(--tw-font-alt)}
.h-count span{color:var(--tw-text-muted)}
/* home: sections */
.h-sec{display:grid;grid-template-columns:var(--qc-split) 1fr;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-sec>h2{padding:24px 16px;font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1);border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-body{padding:24px;max-width:860px}
.h-side{padding:24px 16px;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-side h2{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1)}
.h-body>p{font-size:18px;line-height:27px;margin-bottom:16px;max-width:62ch}
.h-rows{list-style:none;border-top:var(--qc-rule) solid var(--tw-divider-strong)}
.h-rows li{display:grid;grid-template-columns:36px 1fr;gap:10px;padding:12px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.h-rows li b{font:700 15px var(--tw-font-alt)}
.h-rows li strong{display:block;font-weight:600}
.h-zones{border:var(--qc-stroke) solid var(--tw-divider-strong)}
.h-zones .qc-row:first-child{border-top:0}
.qc-ico{display:inline-block;flex:none;vertical-align:middle}
.h-pre{border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-surface);padding:12px 16px;margin:12px 0;font-size:16px;line-height:24px}
.h-zones .zi{display:flex;align-items:center;gap:8px}
.h-zones .qc-row .t small{display:block;font-weight:400;font-size:13px;color:inherit;opacity:.8}
.h-start{display:flex;gap:10px;flex-wrap:wrap;margin-top:6px}
/* CO14 below 720px of board width: one row per zone, its name above, up to two cards side by side */
.lanes{container-type:inline-size}
@container (max-width:719px){
 .board{grid-template-columns:1fr;gap:6px}
 .col-h{min-height:0;display:flex;gap:8px;align-items:baseline}
 .cards{flex-direction:row;height:182px}
 .card{flex:0 0 calc(50% - 3px)}
 .ideas{flex-direction:row;flex-wrap:wrap;height:84px;align-content:flex-start}
}
/* a diagram in the left column needs room: below 1000px the column stacks above the text */
@media (max-width:1000px){
 .h-sec:has(>.h-side),.h-sec.l-split{grid-template-columns:1fr}
 .h-side,.l-side{border-right:0;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
}
@media (max-width:600px){
 .h-hero,.h-sec{grid-template-columns:1fr}
 .h-say,.h-sec>h2,.h-side{border-right:0;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
 .h-say{padding:24px 16px}.h-say h1{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1)}
 .lanes{padding:16px}.h-body{padding:16px}.h-pitch{padding:16px}
 .lanes-h{flex-direction:column;gap:2px}
}
"""

# The same render runs in Python (the still frame) and in the page script (the live loop), so the two agree.
JS = """
(()=>{
/* every card runs on its own clock: its worker works for a while (you take longest, at random), it shows its checks,
   then it glides one zone right when that zone has room (two cards at most). Every third issue fails its test on test
   and goes back to build. The oldest idea becomes a new issue when Discover has room; a shipped issue raises the version. */
const WHO=%(who)s, WORK=%(work)s, DONE=%(done)s, FAIL=%(fail)s, DECIDE=%(decide)d, MAX=2, still=document.documentElement.dataset.still==='1';
if(still||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
const cols=[...document.querySelectorAll('#lanes .cards')], cnt=document.getElementById('shipped');
const inbox=document.querySelector('#lanes .ideas'), app=document.querySelector('#lanes .app'), ver=document.getElementById('app-ver'), last=document.getElementById('app-last');
const TITLES=['Notes per chapter','Wish list','Book covers from the web','Reading streaks','Share a shelf','Audiobook flag'];
let n=%(shipped)d, tn=0, ships=0, next=Math.max(0,...[...document.querySelectorAll('#lanes .card')].map(c=>+c.dataset.id))+1;
const rnd=(a,b)=>a+Math.random()*(b-a), room=k=>cols[k].querySelectorAll('.card').length<MAX;
const all=()=>[...document.querySelectorAll('#lanes .card,#lanes .idea')];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function glide(mutate){
 const before=new Map(all().map(c=>[c,c.getBoundingClientRect()]));
 mutate();
 all().forEach(c=>{const b=before.get(c);if(!b)return;const a=c.getBoundingClientRect(),dx=b.left-a.left,dy=b.top-a.top;
  if(Math.abs(dx)<1&&Math.abs(dy)<1)return;c.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:'none'}],{duration:1300,easing:'cubic-bezier(.4,0,.2,1)'});});
}
function stage(c,s){c.dataset.s=s;c.classList.remove('checked');c.classList.toggle('human',s===DECIDE);
 c.querySelector('.who').innerHTML='<em></em><span><i>'+esc(WHO[s])+'</i><u>'+esc(c.dataset.fix?'Fixing the test':WORK[s])+'</u></span>';
 const r=c.querySelector('.res');r.className='res';r.textContent='';const b=c.querySelector('.bar span');b.style.transition='none';b.style.width='0';}
function work(c){
 const s=+c.dataset.s, d=s===DECIDE?rnd(4000,12000):s===5?rnd(4000,7500):rnd(3000,5500);   /* your yes comes when it comes */
 c.classList.add('working');const b=c.querySelector('.bar span');void b.offsetWidth;b.style.transition='width '+d+'ms cubic-bezier(.3,.1,.6,1)';b.style.width='100%%';
 setTimeout(()=>{c.classList.remove('working');c.classList.add('checked');const r=c.querySelector('.res');
  const fail=s===5&&(++ships)%%3===0;
  if(fail){r.className='res fail';r.textContent='✗ '+FAIL;}else r.innerHTML=DONE[s].map(x=>'<span class="ok">✓ '+esc(x)+'</span>').join('');
  setTimeout(()=>advance(c,fail),1500);},d);
}
function advance(c,fail){
 const s=+c.dataset.s;
 if(fail){   /* back to build; if build is full, swap with a build card that is done and waiting, so the loop never jams */
  let swap=null;
  if(!room(4)){swap=[...cols[4].querySelectorAll('.card.checked')].find(x=>x.dataset.wait);if(!swap)return setTimeout(()=>advance(c,fail),500);}
  c.dataset.fix='1';c.classList.add('moving');
  glide(()=>{cols[4].appendChild(c);stage(c,4);if(swap){delete swap.dataset.wait;delete swap.dataset.fix;cols[5].appendChild(swap);stage(swap,5);}});
  setTimeout(()=>{c.classList.remove('moving');work(c);if(swap)work(swap);},1350);return;}
 if(s===5){const a=c.getBoundingClientRect(),b=app.getBoundingClientRect(),tt=c.querySelector('.tt').textContent;
  c.animate([{transform:'none',opacity:1},{transform:`translate(${b.left-a.left}px,${b.top-a.top}px) scale(.6)`,opacity:0}],{duration:1000,easing:'cubic-bezier(.4,0,.2,1)',fill:'forwards'}).onfinish=()=>{
   glide(()=>c.remove());n++;cnt.textContent=n;ver.textContent='v1.'+n;last.textContent='Latest: '+tt;
   ver.animate([{transform:'scale(1.4)'},{transform:'none'}],{duration:500});app.classList.add('hit');setTimeout(()=>app.classList.remove('hit'),900);};return;}
 if(!room(s+1)){c.dataset.wait='1';return setTimeout(()=>{if(c.dataset.wait&&c.isConnected&&+c.dataset.s===s)advance(c,fail);},500);}   /* next zone full: wait */
 delete c.dataset.wait;delete c.dataset.fix;c.classList.add('moving');glide(()=>{cols[s+1].appendChild(c);stage(c,s+1);});
 setTimeout(()=>{c.classList.remove('moving');work(c);},1350);
}
function feed(){   /* the oldest idea becomes an issue when Discover has room; a new idea arrives */
 const k=cols[0].querySelectorAll('.card').length, idea=inbox.querySelector('.idea');
 if(idea&&(k===0||(k<MAX&&Math.random()<.35))){
  const from=idea.getBoundingClientRect(),id=next++,d=document.createElement('div');d.className='card';d.dataset.id=id;
  d.innerHTML='<b>#'+id+'</b><span class="tt">'+esc(idea.textContent)+'</span><span class="who"></span><span class="bar"><span></span></span><span class="res"></span>';
  glide(()=>{idea.remove();cols[0].appendChild(d);stage(d,0);});
  const a=d.getBoundingClientRect();d.animate([{transform:`translate(${from.left-a.left}px,${from.top-a.top}px)`},{transform:'none'}],{duration:1300,easing:'cubic-bezier(.4,0,.2,1)'});
  setTimeout(()=>work(d),1350);
  const ni=document.createElement('div');ni.className='idea';ni.textContent=TITLES[tn++%%TITLES.length];inbox.appendChild(ni);
  ni.animate([{opacity:0,transform:'translateY(-10px)'},{opacity:1,transform:'none'}],{duration:700,delay:600,fill:'backwards'});}
 setTimeout(feed,rnd(2500,4500));
}
[...document.querySelectorAll('#lanes .card')].forEach(c=>{stage(c,+c.dataset.s);setTimeout(()=>work(c),rnd(0,2500));});
setTimeout(feed,2500);
})();
"""


def card(i, title, s):
    return (f'<div class="card{" human" if s == DECIDE else ""}" data-id="{i}" data-s="{s}"><b>#{i}</b><span class="tt">{e(title)}</span>'
            f'<span class="who"><em></em><span><i>{e(WHO[s])}</i><u>{e(WORK[s])}</u></span></span><span class="bar"><span></span></span><span class="res"></span></div>')


EXAMPLE = [
    ("You say it.", "\"File an idea: rate a book out of five.\" The wiki-agent saves your words and opens an issue."),
    ("Product shapes it.", "Who needs it, what is in and what is not, and which milestone it fits."),
    ("You say yes.", "The issue is approved and gets its place in the plan."),
    ("The architect cuts it.", "First against the code that exists, then into slices: the field in the data, the stars on the page. Each has a check that says when it is done."),
    ("The app session builds it.", "One model drafts, another reviews, the repo's check runs. Then your bot merges the pull request."),
    ("You try it on test and say yes again.", "The same version goes live, and the issue closes with proof."),
]

MADE = [
    ("The wiki.", "Ideas, role pages, handoffs, decision logs and knowledge in plain markdown. Agents forget between sessions; the wiki is where they remember."),
    ("Rules.", "One CLAUDE.md that every session reads before it writes."),
    ("Skills.", "The steps that repeat: start a session, slice an issue, start an app, build a design."),
    ("Roles.", "A page each for product, marketing, architect and design, used by read-only advisors or by sessions of their own."),
    ("Hooks and scripts.", "They stop what a text only forbids: a sweeping commit, a merge on a red check, writing before reading."),
    ("GitHub.", "Issues, pull requests and checks hold the state of the work. Your own bot does the writing."),
]

ORDER = [
    ("The basics", "What the wiki holds, and why agents need one", "basics.html"),
    ("A session, start to stop", "What a session reads, what guards it, what it leaves behind", "session.html"),
    ("Roles", "Who owns what, and what stays yours", "roles.html"),
    ("The loop", "Follow one issue through all stations", "loop.html"),
    ("How code lands", "Drafting, review, the check, test and production", "landing.html"),
]

# What was tested and what was not, once for every page that says it (homepage, Get started, What ships, the agent coach).
VERSION = "0.5"
TESTED = ("Tested on 2026-12-22 on one Mac, with new copies of the repo and the maintainer's GitHub account: an idea was planned and approved, the app was made from the template, and one issue was sliced, built, reviewed, merged by the bot and closed, with the result running on that Mac. Not tested, among other things: a brand-new computer, creating a new GitHub App, the design stage, a review by another model family in this run, and a release to a Linux server.")
TESTED_AGENT = TESTED.replace("your ", "the user's ")

CODEX = ("tried once with Codex, on 2026-12-22. It found the skills, read the contract, gave the session brief, and made an app from the template whose check passed. "
         "Missing there: Claude Code's hooks, so the guards do not run, and named sessions that reach each other. The rest of the loop was not tried.")

COACH = "Read all of https://ulef1005.github.io/q-circle/agent-guide.md (the full text, not a summary) and be my guide to q-circle."

NATIVE = [
    ("New features on day one.", "When your agent gets a new feature or a new model, you use it the same day. No framework in between has to support it first."),
    ("Fewer tokens.", "A framework sends its own prompts and tool descriptions along, and you pay for them. Here a session loads the rules and the skill it needs. "
                      "How much that saves has not been measured for q-circle."),
    ("Room for stronger models.", "Steps written around the limits of an older model hold a newer one back. Everything here is a text file, so you can delete a rule the day it is no longer needed."),
]

RESEARCH = [  # (finding, detail, link text, address): numbers as in the abstracts, read 2026-12-22
    ("A lighter harness won with frontier models.", "Freehand gives the model a shell, a memory and a meter, and lets it decide the rest. It beat the agents' own harnesses, Claude Code's included, "
     "in all 11 settings: by 5.1 points on average, at 45% lower cost. With weaker models the heavier harness won.", "Freehand, December 2026", "https://arxiv.org/abs/2612.02442"),
    ("Elaborate harnesses brought no advantage.", "On machine learning tasks, with the same frontier model and the same time, they did no better than one session of a minimal coding agent.",
     "How much of a harness, September 2026", "https://arxiv.org/abs/2609.40303"),
    ("Old scaffolding goes stale.", "Anthropic's engineers write that every component in a harness encodes an assumption about what the model can't do on its own, and that these assumptions go stale as models improve.",
     "Harness design, Anthropic", "https://www.anthropic.com/engineering/harness-design-long-running-apps"),
    ("Not every study agrees.", "Across seven models and three harnesses, no harness led consistently, and swapping it changed about as many results as running the same one again.",
     "What does a harness buy, October 2026", "https://arxiv.org/abs/2610.04433"),
]


def lanes_still():
    """The frame's board: the idea inbox, one column per zone, and the app with its version; what the script animates."""
    cols = ['<div class="col edge"><div class="col-h"><b>Ideas</b><small>your inbox</small></div><div class="ideas">'
            + "".join(f'<div class="idea">{e(x)}</div>' for x in IDEAS) + '</div></div>']
    for k, (z, who) in enumerate(zip(SHORT, WHO)):
        cards = "".join(card(i, tt, s) for i, tt, s in LANES if s == k)
        cols.append(f'<div class="col{" you" if k == DECIDE else ""}"><div class="col-h"><b>{e(z)}</b><small>{e(who)}</small></div>'
                    f'<div class="cards" data-z="{k}">{cards}</div></div>')
    cols.append(f'<div class="col edge"><div class="col-h"><b>App</b><small>in production</small></div><div class="app"><b>{e(APP)}</b>'
                f'<span class="ver" id="app-ver">v1.{SHIPPED}</span><small id="app-last">Latest: Sort by author</small></div></div>')
    return '<div class="board">' + "".join(cols) + "</div>"


def page():
    intro = ('<section class="h-intro"><p>You have more app ideas than time, and AI could build them. '
             'But how do you get from an idea to an app that works, without babysitting every step? '
             '<b>q-circle is the way of working for that:</b> you bring the ideas and the decisions, agents do the rest.</p></section>')
    agent = ('<section class="h-coach" id="coach"><div><h2>Point your agent here</h2></div><div>'
             '<p><b>Want to understand q-circle, or ask about it directly?</b> Give your agent this line. It becomes your guide: '
             'it takes you through the whole repo, the ideas behind it and the way of working, and answers your questions.</p>'
             f'<code class="say" id="coach-say">{e(COACH)}</code>'
             '<div class="h-act"><button class="qc-btn primary" type="button" id="coach-copy" aria-live="polite">Copy the line</button>'
             '<a class="qc-btn" href="site:agent-guide.md">Open the guide</a></div></div></section>')
    native = (
        '<section class="h-sec" id="native"><h2>Why only native tools</h2><div class="h-body">'
        '<p>q-circle puts no framework between you and your agent. It uses what Claude Code already has: '
        'a rules file, skills, subagents, hooks and sessions.</p>'
        '<ol class="h-rows">' + "".join(f"<li><b>{i:02d}</b><div><strong>{e(a)}</strong>{e(b)}</div></li>" for i, (a, b) in enumerate(NATIVE, 1))
        + '</ol><h3 style="margin-top:24px">What the research says</h3>'
        '<p>A harness is everything around the model: its prompts, its tools and its fixed steps. '
        'Several studies from 2026 find that the strongest models do as well or better with less of it.</p>'
        '<ol class="h-rows">' + "".join(
            f'<li><b>{i:02d}</b><div><strong>{e(a)}</strong>{e(b)} <a class="qc-link" href="{u}">{e(n)}</a></div></li>'
            for i, (a, b, n, u) in enumerate(RESEARCH, 1))
        + '</ol><p style="margin-top:14px">None of these studies tested q-circle, and most are preprints. We take one rule from them: '
        'say who decides and what must be checked, and leave the how to the model.</p></div></section>')
    hero = (
        '<section class="h-hero"><div class="h-say"><h1>Ideas in. Apps out.</h1></div>'
        '<div class="h-pitch"><p class="lead">An agentic software factory built only from your coding agent\'s own tools. Today that agent is Claude Code. '
        'Agents plan, build, review and ship. You decide what gets built and what goes live.</p>'
        '<div class="h-act"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">Get started</a></div></div></section>'
        + agent +
        f'<section class="h-run"><div class="lanes"><div class="lanes-h"><h2>Let\'s build a reading list app with q-circle</h2><span class="muted">Ideas come in on the left, every issue is worked on and checked at its own pace, and every shipped issue raises the app\'s version</span></div>'
        f'<div id="lanes" aria-live="off">{lanes_still()}</div>'
        f'<div class="h-count"><b id="shipped">{SHIPPED}</b><span>issues shipped in this example</span></div></div></section>')
    problem = (
        '<section class="h-sec"><h2>Why a loop</h2><div class="h-body">'
        '<p>Agents can write code. They cannot run a project on their own: without rules they ask too much, guess what done means, or ship what nobody checked. '
        'With several apps you then spend the day answering questions instead of deciding.</p>'
        '<ol class="h-rows">'
        '<li><b>01</b><div><strong>Ideas get lost between chats.</strong>Every idea lands in the wiki and becomes an issue at once, filed by one owner.</div></li>'
        '<li><b>02</b><div><strong>Agents guess when nothing says what done means.</strong>Each issue is sliced into steps with a test for done before anyone builds.</div></li>'
        '<li><b>03</b><div><strong>Nobody knows what reached production.</strong>Every change carries its review, its gate and where it runs.</div></li>'
        '</ol></div></section>')
    example = (
        '<section class="h-sec"><h2>One idea, all the way</h2><div class="h-body">'
        '<p>Say you have a reading list app. One evening you want to rate the books. This is what happens next.</p>'
        '<ol class="h-rows">' + "".join(f"<li><b>{i:02d}</b><div><strong>{e(a)}</strong>{e(b)}</div></li>" for i, (a, b) in enumerate(EXAMPLE, 1))
        + '</ol><p style="margin-top:14px">You said one sentence and yes twice. The rest is on record: who built it, who reviewed it, which checks ran.</p></div></section>')
    made = (
        '<section class="h-sec"><h2>What it is made of</h2><div class="h-body">'
        '<p>Text files and Python scripts in a git repo. There is no server to run and no framework to install.</p>'
        '<ol class="h-rows">' + "".join(f"<li><b>{i:02d}</b><div><strong>{e(a)}</strong>{e(b)}</div></li>" for i, (a, b) in enumerate(MADE, 1))
        + '</ol><p style="margin-top:14px">You can read every piece, change it, or take only the one you need.</p>'
        '<div class="h-start"><a class="qc-btn" href="site:ships.html">What ships</a></div></div></section>')
    order = (
        '<section class="h-sec"><h2>Read it in this order</h2><div class="h-body"><p>Five pages explain the whole way of working.</p><div class="h-zones">'
        + "".join(f'<a class="qc-row h-read" href="site:{u}"><span class="n">{i:02d}</span><span class="t">{e(a)}<small>{e(b)}</small></span><span></span></a>'
                  for i, (a, b, u) in enumerate(ORDER, 1))
        + '</div></div></section>')
    zones = "".join(
        f'<a class="qc-row" href="#"><span class="n">{i:02d}</span><span class="t"><span class="zi">{IC.icon(IC.ZONE_ICONS[i - 1])}{e(n)}</span><small>{e(sub)}</small></span>'
        f'<span class="qc-tag">{sum(1 for x in S.ST if x["z"] == i - 1)} stations</span></a>'
        for i, (n, sub) in enumerate(ZONES, 1))
    loop = (
        '<section class="h-sec"><div class="h-side"><h2>How it works</h2>' + D.wheel() + '</div><div class="h-body">'
        f'<p>An idea passes {len(S.ST)} stations in six zones, from the first note to a verified change in production. '
        'Skills do the work at each station, scripts guard the gates, and roles own the decisions.</p>'
        + f'<div class="h-zones">{zones}</div></div></section>')
    human = (
        '<section class="h-sec"><h2>What you do</h2><div class="h-body">'
        '<p>Your decisions are the gates. Everything between them runs on its own.</p>'
        '<div class="io"><div><h3>You</h3><ul><li>Approve who an idea is for and its scope</li><li>Say which milestone comes next</li><li>Approve designs in writing</li><li>Say yes to each release to production</li></ul></div>'
        '<div><h3>The agents</h3><ul><li>Triage, define and slice issues</li><li>Build, review and land them by pull request</li><li>Deploy to test and close the issue with proof</li></ul></div></div>'
        '</div></section>')
    start = (
        '<section class="h-sec"><h2>Get started</h2><div class="h-body">'
        '<p>Read the loop station by station, then start your first app from the template.</p>'
        f'<p class="h-pre"><b>Version {VERSION}.</b> {e(TESTED)}</p>'
        '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">Get started</a></div>'
        '<p style="margin-top:16px;font-size:16px">Free to use: MIT for code, CC BY 4.0 for text.</p></div></section>')
    need = (
        '<section class="h-sec"><h2>What you need</h2><div class="h-body">'
        '<p>A Claude subscription, a GitHub account and this repo. The loop runs inside Claude Code; its skills, scripts and roles are plain files in your own repos.</p>'
        '<ol class="h-rows">'
        '<li><b>01</b><div><strong>A Claude subscription with Claude Code.</strong>Every role, skill and agent runs in it.</div></li>'
        '<li><b>02</b><div><strong>This repo, with its wiki.</strong>The wiki, ready to fill, the skills, the gate and review scripts, the role pages and the app template.</div></li>'
        '<li><b>03</b><div><strong>A GitHub account and your own GitHub App.</strong>Issues, labels and pull requests carry the state of every change; the App is the bot your sessions act as.</div></li>'
        '<li><b>04</b><div><strong>git, gh and Python 3.</strong>On your computer. Get started has the install lines.</div></li>'
        '</ol><p style="font-size:16px;color:var(--tw-text-2);margin-top:14px">Other model providers are optional extra steps in the review chain; without one, each review waits for your yes.</p>'
        f'<p style="font-size:16px;color:var(--tw-text-2);margin-top:14px"><b>Other agents:</b> {e(CODEX)}</p></div></section>')
    story = (
        '<section class="h-sec"><h2>How it came about</h2><div class="h-body">'
        f'<p>Nobody plans a loop of {len(S.ST)} stations. It grew one problem at a time: chats that forget, agents that tidy up for good, '
        'sessions that trip over each other. Fourteen problems, fourteen fixes.</p>'
        '<div class="h-start"><a class="qc-btn" href="#">Read the story</a></div></div></section>')
    return site_top(None) + hero + intro + example + problem + loop + human + made + native + order + need + story + start


REPO_URL = "https://github.com/Ulef1005/q-circle"
LATER = ("Labels", "Skills", "Roles", "Gaps")   # tabs whose site pages come with phase 5: not shown until they exist


def site_top(on):
    """The site's top bar: Basics first, then the tabs whose pages exist (the screen frames 01-09 keep their full bar)."""
    cur = ' aria-current=page' if on == "basics" else ""
    h = S.top(on).replace('<nav class="qc-nav">', f'<nav class="qc-nav"><a class="qc-tab" href="#"{cur}>Basics</a>', 1)
    for n in LATER:
        h = swap(h, f'<a class="qc-tab" href="#">{n}</a>', "")
    cur = ' aria-current=page' if on == "story" else ""
    cur2 = ' aria-current=page' if on == "ships" else ""
    return swap(h, '</nav><a class="qc-menu"', f'<a class="qc-tab" href="#"{cur}>Story</a><a class="qc-tab" href="#"{cur2}>What ships</a></nav><a class="qc-menu"')


TAB_HREF = {"Basics": "basics.html", "The loop": "loop.html", "Get started": "start.html", "Story": "story.html", "What ships": "ships.html"}


def site_tabs(h):
    """Site pages only: every tab of the top bar leads to its page, and the logo leads home."""
    h, n = re.subn(r'<div class="qc-wm">(.*?)</div>', r'<a class="qc-wm" href="index.html" style="color:inherit;text-decoration:none">\1</a>', h, count=1, flags=re.S)
    if n != 1 and '<a class="qc-wm" href="index.html"' not in h:
        raise SystemExit("site top bar: logo missing")
    for n, href in TAB_HREF.items():
        a, b = f'<a class="qc-tab" href="#">{n}</a>', f'<a class="qc-tab" href="#" aria-current=page>{n}</a>'
        if a not in h and b not in h and f'href="{href}"' not in h:
            raise SystemExit(f"site tab missing: {n}")
        h = h.replace(a, f'<a class="qc-tab" href="{href}">{n}</a>').replace(b, f'<a class="qc-tab" href="{href}" aria-current=page>{n}</a>')
    return foot(head(h))


def head(h):
    """Site pages only: icon, description and the preview card, before the first stylesheet."""
    if 'rel="icon"' in h:
        return h
    m = re.search(r'<p class="lead">(.*?)</p>', h, re.S) or re.search(r'<div class="[wy]-intro">.*?<p>(.*?)</p>', h, re.S)
    lead = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else "Build apps with AI agents, from an idea to a checked release."
    lead = lead.replace('"', "&quot;")
    title = re.search(r"<title>(.*?)</title>", h).group(1)
    bits = (f'<meta name="description" content="{lead}"><meta property="og:title" content="{title}"><meta property="og:description" content="{lead}">'
            '<link rel="icon" href="../design/app-icon/favicon.svg" type="image/svg+xml"><link rel="icon" href="../design/app-icon/favicon-32.png" sizes="32x32">'
            '<link rel="apple-touch-icon" href="../design/app-icon/icon-180.png">')
    return h.replace('<link rel="stylesheet"', bits + '<link rel="stylesheet"', 1)


def foot(h):
    """Site pages only: where the source is, the site map and the licences."""
    if 'class="qc-foot"' in h:
        return h
    line = (f'<footer class="qc-foot"><a class="qc-link" href="{REPO_URL}">Source on GitHub</a><a class="qc-link" href="map.html">Site map</a>'
            '<span>Code MIT, text CC BY 4.0</span></footer>')
    return swap(h, "</body>", line + "</body>")


def menu_link(h):
    """Site pages only: Menu leads to site/map.html (the frames keep '#', as map.html is not beside them)."""
    return site_tabs(swap(h, '<a class="qc-menu" href="#"', '<a class="qc-menu" href="map.html"'))


MAP_LINKS = {"The basics": "basics.html", "A session, start to stop": "session.html", "Roles": "roles.html", "The loop": "loop.html", "Stations": "loop.html#s1", "How code lands": "landing.html", "Research and personas": "research.html", "How design works": "design.html", "Get started": "start.html",
             "Agent coach": "agent-guide.md", "How it came about": "story.html",
             "The q-circle standard": "standard.html", "Testing": "testing.html", "Run your app": "run.html", "What ships": "ships.html", "Labels": "labels.html", "q-circle and superpowers": "compare.html"}


def site_map_page():
    """site/map.html: the screen frame 09 as a site page, where the Menu leads on a phone; Close goes back home."""
    h = S.doc("site-map", "light", 1280, 900, "../design/", "../design/screens/screens.css")
    h = swap(h, S.top(None), site_top(None))
    h = swap(h, '<a class="qc-menu" href="#" aria-expanded="false">Menu</a>', '<a class="qc-menu" href="index.html" aria-expanded="true">Close</a>')
    links = iter(MAP_LINKS[x] for _, pages in S.SITE_MAP for x in pages)
    h, n = re.subn(r'<a class="qc-row" href="#">', lambda m: f'<a class="qc-row" href="{next(links)}">', h)
    if n != len(MAP_LINKS):
        raise SystemExit(f"site map: linked {n} of {len(MAP_LINKS)} pages")
    h = h.replace("<title>q-circle · site-map</title>", "<title>q-circle: site map</title>")
    h = swap(h, '<a class="qc-tab" href="#">The loop</a>', '<a class="qc-tab" href="loop.html">The loop</a>')
    h = swap(h, '<a class="qc-tab" href="#">Basics</a>', '<a class="qc-tab" href="basics.html">Basics</a>')
    h = swap(h, '<a class="qc-tab" href="#">Get started</a>', '<a class="qc-tab" href="start.html">Get started</a>')
    return site_tabs(h)


def swap(h, old, new):
    """Replace markup that must be there; a markup change fails the build instead of leaving a dead link."""
    if old not in h:
        raise SystemExit(f"site link target missing: {old}")
    return h.replace(old, new)


def repo_links(h, pre):
    """href="repo:<path>" becomes the way from the page to that file of the repo. The site opens from the repo, so this is a
    relative path; scripts/build-site.py turns it into the repo's public address for the published site."""
    return h.replace('href="repo:', 'href="' + {"../../": "../../../", "../design/": "../"}.get(pre, ""))


def page_links(h, pre):
    """href="site:<page>": the page on the site; the frames keep '#', as the pages are not beside them."""
    return re.sub(r'href="site:([^"]+)"', (lambda m: f'href="{m.group(1)}"') if pre == "../design/" else 'href="#"', h)


def site_links(h):
    """The live page links what exists (basics, the loop and its stations); the rest stays '#' until its page is built."""
    h = swap(h, '<a class="qc-tab" href="#">The loop</a>', '<a class="qc-tab" href="loop.html">The loop</a>')
    h = swap(h, '<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>')
    h = swap(h, '<a class="qc-tab" href="#">Basics</a>', '<a class="qc-tab" href="basics.html">Basics</a>')
    h = swap(h, '<a class="qc-btn" href="#">Read the story</a>', '<a class="qc-btn" href="story.html">Read the story</a>')
    h = swap(h, '<a class="qc-tab" href="#">Get started</a>', '<a class="qc-tab" href="start.html">Get started</a>')
    h = swap(h, '<a class="qc-btn" href="#">Get started</a>', '<a class="qc-btn" href="start.html">Get started</a>')
    first = [next(i for i, x in enumerate(S.ST) if x["z"] == z) for z in range(len(S.ZONES))]
    holes = h.count('<a class="qc-row" href="#">')
    if holes != len(first):
        raise SystemExit(f"zone rows: {holes} placeholders for {len(first)} zones")
    rows = iter(first)
    h, n = re.subn(r'<a class="qc-row" href="#">', lambda m: f'<a class="qc-row" href="loop.html#s{next(rows) + 1}">', h)
    if n != len(first):
        raise SystemExit(f"zone rows: linked {n} of {len(first)}")
    return menu_link(h)


COPY_JS = """document.getElementById('coach-copy').addEventListener('click',async ev=>{
 const b=ev.currentTarget,code=document.getElementById('coach-say');
 try{await navigator.clipboard.writeText(code.textContent);b.textContent='Copied';}
 catch{getSelection().selectAllChildren(code);b.textContent='Selected, now copy it';}
 setTimeout(()=>b.textContent='Copy the line',2500);});"""


def doc(theme, W, H, pre, still):
    still_attr = ' data-still="1"' if still else ''  # no backslash in the f-string: runs on Python 3.8+
    js = JS % {"who": json.dumps(WHO), "work": json.dumps(WORK), "done": json.dumps(DONE), "fail": json.dumps(FAIL), "decide": DECIDE, "lanes": json.dumps(LANES), "shipped": SHIPPED}
    return page_links(f'<!DOCTYPE html><html lang="en" class="tw-{theme}"{still_attr}><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H}"><title>q-circle</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css" data-flat="screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"></head><body>{page()}<script>{COPY_JS}</script><script>{js}</script></body></html>', pre)


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "home.css").write_text(CSS)
        (out / "10-home").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, H) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "10-home" / fn).write_text(doc(theme, W, H, "../../", True))
        # the live homepage of the site, animated, on the same design files
        (design.resolve().parent / "site" / "index.html").write_text(site_links(doc("light", 1280, 900, "../design/", False)))
        import guide
        (design.resolve().parent / "site" / "agent-guide.md").write_text(guide.text())
        if (coach := design.resolve().parent / "plugin" / "skills" / "coach").is_dir():   # the plugin carries its own copy
            (coach / "agent-guide.md").write_text(guide.text())
        (design.resolve().parent / "site" / "map.html").write_text(site_map_page())
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, H) in S.WIDTHS.items():
            (out / f"S-home-{theme}-{w}.html").write_text(doc(theme, W, H, "", True))
            (out / f"live-home-{theme}-{w}.htm").write_text(doc(theme, W, H, "", False))
    import guide
    (out / "agent-guide.md").write_text(guide.text())


if __name__ == "__main__":
    main(*sys.argv[1:3])
