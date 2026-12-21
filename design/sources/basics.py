"""Basics page (website): the wiki the loop runs on, where ideas, roles, handoffs, decision logs and knowledge live.

python3 basics.py <out> <design-dir>
  <out> = <design>/screens: writes 12-basics/<theme>.html and <theme>-1280.html plus basics.css, and site/basics.html;
  else a flat scratch build: S-basics-<theme>-<w>.html with tokens/, fonts/, components/ and screens/ copied beside them.
Uses the homepage's section layout (home.css). Site copy never names a person: the human in the loop is "you".
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as H  # noqa: E402
import iconset as IC  # noqa: E402
import walk as W  # noqa: E402
import diagrams as D  # noqa: E402

e = S.e

CSS = """
/* basics: the session flow, three bordered steps in a row */
.b-flow{display:grid;grid-template-columns:repeat(3,1fr);border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface)}
.b-flow>div{padding:14px 16px;border-right:var(--qc-rule) solid var(--tw-divider-strong)}
.b-flow>div:last-child{border-right:0}
.b-flow b{display:block;font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);margin-bottom:4px}
.b-flow h3{font-size:18px;margin-bottom:6px}
.b-flow p{font-size:15px;line-height:22px}
/* basics: when it breaks, a table (four columns); on phones each row stacks with its labels */
.b-break{width:100%;border-collapse:collapse;margin:8px 0 14px;font-size:15px;line-height:22px}
.b-break th,.b-break td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.b-break thead th{font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.b-break tbody th{font-weight:600;width:20%}
.b-break tr{scroll-margin-top:16px}
/* basics: words, a detail list (CO09) with a wider term column */
.b-words.qc-dl{grid-template-columns:200px 1fr;margin:8px 0 14px}
.b-words dd{display:block;font-size:16px;line-height:24px}
.b-words dt{scroll-margin-top:16px}
@media (max-width:600px){
 .b-break thead{display:none}
 .b-break,.b-break tbody,.b-break tr,.b-break th,.b-break td{display:block;width:auto}
 .b-break tr{padding:10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .b-break th,.b-break td,.b-break tbody th{border:0;padding:2px 0;width:auto}
 .b-break td::before{content:attr(data-l);display:block;font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);margin-top:6px}
 .b-words.qc-dl{grid-template-columns:1fr}
 .b-words dt{border-bottom:0;padding-bottom:0}
 .b-flow{grid-template-columns:1fr}
 .b-flow>div{border-right:0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .b-flow>div:last-child{border-bottom:0}
}
"""

HOLDS = [
    ("Ideas", "Every incoming idea, one page each, filed by the wiki-agent with your words and links and the app it belongs to. It becomes an issue as soon as it is saved, and the two link to each other. "
              "Nothing you think of between sessions gets lost in a chat."),
    ("Roles", "One page per role, such as product, architect, marketing or design: its job, its start prompt and the model it runs on. "
              "Each project adds a short variation with what differs there."),
    ("Handoffs", "One per session, overwritten at every close: what changed, what is open, the next step. "
                 "The next session of that name reads it first, with its age and the commits since."),
    ("Decision logs", "One per role and project: the question, the role's advice and your answer, quoted. "
                      "A decided question is looked up, not asked again."),
    ("Knowledge", "Sources, tools and references the agents have learned, with an index per area as the map of what exists."),
    ("Rules", "The operating contract every session reads at its start. It changes only with your approval."),
]
ELSEWHERE = [
    ("Issues and labels", "On GitHub, in each app's repo: the state of every change."),
    ("Code, gates and design approvals", "In each app's repo, beside the code they belong to."),
]
BREAKS = [  # (anchor, what breaks, what you see, what the loop does, what you do); stations link to #b-<anchor>
    ("red-check", "Red check", "The pull request stays open with a failed check.",
     "The session reads the failure, fixes it and pushes again. Nothing merges until the check is green.",
     "Nothing, unless the fix needs a decision: then it asks."),
    ("deploy", "Failed test deploy", "The issue stays to-verify; test still runs the previous commit.",
     "The session fixes the cause and deploys again. Prod only takes a commit approved on test.", "Nothing."),
    ("rollback", "Bad release on prod", "Prod misbehaves after a promote.",
     "Every app has its rollback written down, tried once on test before its first release. The session proposes it.",
     "Say yes to going back. A schema change that only goes forward needs a restore from the backup."),
    ("quota", "Quota runs out", "A model in the review or coding chain has too little quota left.",
     "The chain skips it and takes the next model in its fixed order. If every model fails, the session stops and asks; it never swaps in a model on its own.",
     "Wait for the quota, or allow another model for that one call."),
    ("session", "A session dies", "A crash, a closed window, or a full conversation without a stop.",
     "The work stays in its worktree and on its branch. The next start shows the handoff's age and the commits since; the repo check lists uncommitted work and unpushed branches.",
     "Start the session again. It picks up from the last handoff and the repo."),
]
SMALL = [  # what the standard lets a one-person app leave out or shrink
    ("Role sessions", "The app session works alone. It asks a role for advice when it needs one and makes the milestone deck itself while no product session runs."),
    ("Marketing", "An optional stage. Competitive research stays in its short form."),
    ("Personas", "One is enough. Your own use counts as evidence."),
    ("Design frames", "Only for milestones with new or changed screens."),
    ("Autonomous builds", "Only for issues marked agent-buildable. The app session can build every issue itself."),
]
KEEP = "Your yes at every gate, the check on every pull request, a review before every land, test before prod, and a handoff at every stop."
_nobreak = {k for k, _ in W.FAILS.values()} - {b[0] for b in BREAKS}
if _nobreak:
    raise SystemExit(f"basics: the loop page links rows When it breaks lacks: {sorted(_nobreak)}")

WORDS = [  # alphabetical: a lookup list; slugs are the anchors other pages link to (#w-<slug>)
    ("cold-read", "Cold read", "A fresh agent that knows nothing of the work reads a plan or the slices and says what is unclear. "
                               "It catches what the author takes for granted."),
    ("gate-check", "Gate: the check", "The repo's tests, run in tiers: on commit, before landing and on GitHub. A pull request merges only on a green check."),
    ("gate-milestone", "Gate: the milestone", "The issue that closes a milestone, once its goal check is done and every use case is shown."),
    ("gate-yes", "Gate: your yes", "A decision only you take: scope, milestone order, frames, prod. The loop waits there until you answer."),
    ("handoff", "Handoff", "What a session writes when it stops: what changed, what is open, the next step. The next start reads it first."),
    ("headless", "Headless", "Claude Code without a conversation window: a subagent or a scheduled run that gets a task, does it and reports back."),
    ("milestone", "Milestone", "A set of issues that ships one function together. Its description names the goal, the order and why; it closes at its gate."),
    ("role-session", "Role session", "A session that acts as one role for one app, such as product or marketing, named after both: reading-list-product."),
    ("session", "Session", "One Claude Code conversation with a name. Other sessions reach it by that name."),
    ("slice", "Slice", "A part of an issue small enough to build and test on its own, with its own done check."),
    ("station", "Station", f"One step of the loop. There are {len(S.ST)}, in {len(S.ZONES)} zones from {S.ZONES[0][0]} to {S.ZONES[-1][0]}."),
    ("worktree", "Worktree", "A second checkout of a repo in its own folder, on its own branch. Each task gets one, so sessions working at once never edit the same files."),
]
FLOW = [
    ("Start", "Read the rules and the session's handoff. Open the project or the role."),
    ("Work", "Look up roles, decisions and knowledge before asking. Record every new decision in your words."),
    ("Stop", "Write the handoff, commit and push. The next session picks up from there."),
]
_missing = {k for k, _ in W.LINKED} - {w[0] for w in WORDS}
if _missing:
    raise SystemExit(f"basics: the loop page links words Basics does not define: {sorted(_missing)}")


def rows(items, icons=False):
    mark = (lambda i, t: IC.icon(IC.HOLD_ICONS[t])) if icons else (lambda i, t: f"{i:02d}")
    return '<ol class="h-rows">' + "".join(
        f'<li><b>{mark(i, t)}</b><div><strong>{e(t)}.</strong>{e(d)}</div></li>' for i, (t, d) in enumerate(items, 1)) + "</ol>"


def page():
    hero = ('<section class="h-hero"><div class="h-say"><h1>The basics</h1></div><div class="h-pitch">'
            '<p class="lead">The loop runs on a wiki: plain markdown pages in a git repo that every session reads and writes. '
            'Agents forget everything between sessions; the wiki is where they remember.</p></div></section>')
    holds = ('<section class="h-sec"><h2>What the wiki holds</h2><div class="h-body">'
             '<p>Everything a session needs to pick up where the last one stopped.</p>' + rows(HOLDS, icons=True) + '</div></section>')
    flow = ('<section class="h-sec"><h2>How a session uses it</h2><div class="h-body">'
            '<p>Every session follows the same three steps, whatever its role.</p><div class="b-flow">'
            + "".join(f'<div><b>{i:02d}</b><h3>{e(t)}</h3><p>{e(d)}</p></div>' for i, (t, d) in enumerate(FLOW, 1))
            + '</div></div></section>')
    rest = ('<section class="h-sec"><h2>What lives elsewhere</h2><div class="h-body">'
            '<p>The wiki keeps context. The work itself stays with the app.</p>' + rows(ELSEWHERE) + D.where() + '</div></section>')
    head = "".join(f"<th>{x}</th>" for x in ("What breaks", "You see", "The loop", "You"))
    body = "".join(f'<tr id="b-{k}"><th scope="row">{e(n)}</th><td data-l="You see">{e(a)}</td><td data-l="The loop">{e(b)}</td><td data-l="You">{e(c)}</td></tr>'
                   for k, n, a, b, c in BREAKS)
    breaks = ('<section class="h-sec"><h2>When it breaks</h2><div class="h-body">'
              '<p>What goes wrong most, what the loop does by itself, and the part that is yours.</p>'
              f'<table class="b-break"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></section>')
    small = ('<section class="h-sec"><h2>A small app, fewer steps</h2><div class="h-body">'
             '<p>The loop is built for several apps and roles. One person with one app can leave parts out.</p>'
             '<dl class="qc-dl b-words">' + "".join(f"<dt>{e(t)}</dt><dd>{e(d)}</dd>" for t, d in SMALL) + '</dl>'
             f'<p class="h-pre"><b>Always kept.</b> {e(KEEP)}</p></div></section>')
    why = ('<section class="h-sec"><h2>Why a wiki</h2><div class="h-body">'
           '<p>Plain markdown in git: humans and agents read the same pages, every change is a commit with its reason, '
           'and there is nothing to host.</p></div></section>')
    words = ('<section class="h-sec"><h2>Words</h2><div class="h-body">'
             '<p>The words the loop uses, one meaning each. Other pages link here the first time they use one.</p>'
             '<dl class="qc-dl b-words">' + "".join(f'<dt id="w-{k}">{e(t)}</dt><dd>{e(d)}</dd>' for k, t, d in WORDS) + '</dl>'
             '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">A session, start to stop</a><a class="qc-btn" href="#">Roles</a><a class="qc-btn" href="#">The q-circle standard</a></div></div></section>')
    return H.site_top("basics") + hero + holds + flow + rest + breaks + small + why + words


def doc(theme, W, H_, pre):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H_}"><title>q-circle: the basics</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"><link rel="stylesheet" href="{pre}screens/basics.css"></head>'
            f'<body>{page()}</body></html>')


def site_links(h):
    h = H.swap(h, '<a class="qc-tab" href="#" aria-current=page>Basics</a>', '<a class="qc-tab" href="basics.html" aria-current=page>Basics</a>')
    h = H.swap(h, '<a class="qc-tab" href="#">The loop</a>', '<a class="qc-tab" href="loop.html">The loop</a>')
    h = H.swap(h, '<a class="qc-tab" href="#">Get started</a>', '<a class="qc-tab" href="start.html">Get started</a>')
    h = H.swap(h, '<a class="qc-btn" href="#">A session, start to stop</a>', '<a class="qc-btn" href="session.html">A session, start to stop</a>')
    h = H.swap(h, '<a class="qc-btn" href="#">Roles</a>', '<a class="qc-btn" href="roles.html">Roles</a>')
    h = H.swap(h, '<a class="qc-btn" href="#">The q-circle standard</a>', '<a class="qc-btn" href="standard.html">The q-circle standard</a>')
    return H.menu_link(H.swap(h, '<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>'))


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "basics.css").write_text(CSS)
        (out / "12-basics").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "12-basics" / fn).write_text(doc(theme, W, Hh, "../../"))
        (design.resolve().parent / "site" / "basics.html").write_text(site_links(doc("light", 1280, 900, "../design/")))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(H.CSS)
    (out / "screens" / "basics.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-basics-{theme}-{w}.html").write_text(doc(theme, W, Hh, ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
