"""Labels page (website), a subpage of What ships: every label of an app repo, what it means, who sets it and what comes next.

python3 labels.py <out> <design-dir>
  <out> = <design>/screens: writes 17-labels/<theme>.html and <theme>-1280.html plus labels.css, and site/labels.html;
  else a flat scratch build: S-labelpage-<theme>-<w>.html with tokens/, fonts/, components/ and screens/ copied beside them.
Facts from the q-circle standard's planning rules (labels and the issue lifecycle), written for "you", the owner.
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as HOME  # noqa: E402
import diagrams as D  # noqa: E402

e = S.e

CSS = """
/* labels: one table per group (as compare); on phones each row stacks with its labels */
.l-tab{width:100%;border-collapse:collapse;margin:8px 0 14px;font-size:15px;line-height:22px}
.l-tab th,.l-tab td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.l-tab thead th{font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.l-tab tbody th{width:22%;font-weight:400}
.l-tab tbody th .qc-tag{margin:0 4px 4px 0}
.l-side{padding:24px 16px}
@media (min-width:1001px){.l-side{border-right:var(--qc-stroke) solid var(--tw-divider-strong)}}
.l-side h2{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1)}
@media (max-width:600px){
 .l-side{border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
 .l-tab thead{display:none}
 .l-tab,.l-tab tbody,.l-tab tr,.l-tab th,.l-tab td,.l-tab tbody th{display:block;width:auto}
 .l-tab tr{padding:10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .l-tab th,.l-tab td,.l-tab tbody th{border:0;padding:2px 0}
 .l-tab td::before{content:attr(data-l);display:block;font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);margin-top:6px}
}
"""

COLS = ("Means", "Set by", "Next")
STATUS = [  # (labels, means, set by, next)
    (("needs-triage",), "Just filed. The issue template sets it.", "The issue template.",
     "triaged, or needs-info, or possible-duplicate."),
    (("needs-info",), "Waiting for the person who filed it to answer a question.", "The session that triages.",
     "Back to needs-triage on an answer; closed after 30 days without one."),
    (("possible-duplicate",), "Triage suspects the same issue exists already. Assigned to you.", "The session that triages.",
     "You close it as duplicate, or it moves on to triaged."),
    (("triaged",), "The type is known, it is no duplicate and holds no personal data.", "The session that triages.",
     "candidate, once a session has fleshed it out."),
    (("candidate",), "Fleshed out, with its open decisions written down. Waiting for you; assigned to you.", "A session.",
     "approved, when you answer the decisions."),
    (("approved",), "You said yes to the scope and the decisions.", "You, or the product session recording your words.",
     "sliced, when its milestone is being built."),
    (("sliced",), "In the milestone being built, cut into slices, cold-read and accepted by product. Means: build it.",
     "The slicing session (issue-slicer).", "in-progress. Back to approved if the issue or its slices change."),
    (("in-progress",), "A build runs. Its task name is in a comment.", "The session that builds.",
     "to-verify once it has landed, or closed once it is on test."),
    (("to-verify",), "Landed but not yet deployed to test.", "The session that builds.",
     "Closed, with a note: what was built, the test that covers it, where it runs."),
]
OTHER = [  # (group, [(labels, means, set by, when it comes off)])
    ("Type: exactly one", [
        (("enhancement",), "A use case from a milestone.", "The issue template.", "Never; it stays with the issue."),
        (("bug",), "Something built does not do what its done check says.", "The issue template.",
         "Never. Bugs skip candidate, approved and to-verify: triaged with a reproduction, then sliced."),
        (("question",), "A question from an outside user.", "The session that triages.", "Never."),
        (("documentation",), "Docs work, or a design audit's tracking issue.", "A session.", "Never."),
    ]),
    ("Scoring", [
        (("value: high", "value: medium", "value: low"), "How much the work is worth, so you can order milestones. High: essential for the release, "
         "a top gap your users have, something that sets the app apart, or work those depend on. Medium: asked for from outside, or a smaller job. "
         "Low: a convenience nobody has asked for yet.",
         "Product, when it defines the milestone.", "Changed when product re-scores."),
        (("effort: S", "effort: M", "effort: L"), "How big the build is, judged from the slices. S: one screen or one export, the data model stays as it is. "
         "M: a new screen or flow, a new data source, or something added to the data model. L: the data model changes across features, "
         "or several screens and sources at once.", "The slicing, never before.",
         "Changed when the issue is sliced again."),
    ]),
    ("Build and design", [
        (("agent-buildable",), "Sliced so an autonomous agent can build it alone: five criteria hold. Without it, the app session builds the issue.",
         "The slicing.", "When the issue or its slices change."),
        (("ui-design",), "New or changed screens: the frames need your written yes before anyone builds.", "A session, with the design hand-off.",
         "When your verdict on the frames is recorded."),
    ]),
    ("Waiting and scope", [
        (("waiting-on-owner",), "The work waits on a decision of yours. Assigned to you while it waits.", "Any session.",
         "When you decide; the answer goes on the issue."),
        (("on-request",), "Parked: built when an outside user asks for it.", "Product.", "When someone asks."),
        (("housekeeping",), "Repo upkeep, not a feature.", "A session.", "Never."),
        (("outside-request",), "Asked for by someone other than you. Counted when you measure outside users.", "The session that triages.", "Never."),
    ]),
]


def rows(data, cols):
    return "".join(
        f'<tr><th scope="row">{"".join(S.tag(x) for x in ls)}</th>'
        + "".join(f'<td data-l="{c}">{e(v)}</td>' for c, v in zip(cols, vals)) + "</tr>"
        for ls, *vals in data)


def table(data, cols):
    head = "<th>Label</th>" + "".join(f"<th>{c}</th>" for c in cols)
    return f'<table class="l-tab"><thead><tr>{head}</tr></thead><tbody>{rows(data, cols)}</tbody></table>'


def page():
    hero = ('<section class="h-hero"><div class="h-say"><h1>Labels</h1></div><div class="h-pitch">'
            '<p class="lead">How the roles hand work on, in every app repo. Every open issue has one type and exactly one status; '
            'who acts next is read from the status alone.</p>'
            '<p style="font-size:16px;line-height:24px"><a class="qc-link" href="#">← What ships</a></p></div></section>')
    status = ('<section class="h-sec l-split" id="l-status"><div class="l-side"><h2>Status</h2>' + D.states() + '</div><div class="h-body">'
              '<p>Exactly one on every open issue, in this order.</p>'
              + table(STATUS, COLS)
              + '<p style="font-size:16px;line-height:24px">Your two queues are one filter each: candidate and to-verify. '
              'An issue is assigned to you exactly while it waits on you; GitHub\'s "Assigned to you" is then your inbox across every app.</p>'
              '</div></section>')
    cols = ("Means", "Set by", "Comes off")
    other = "".join(f'<section class="h-sec"><h2>{e(g)}</h2><div class="h-body">{table(d, cols)}</div></section>' for g, d in OTHER)
    end = ('<section class="h-sec"><h2>Closing an issue</h2><div class="h-body">'
           '<p>Every issue closes once it is deployed, with a note: what was built, the test that covers it and where it runs. '
           'After each release to prod, the issues it shipped get a comment with the prod tag. Issues that will not be built close as '
           'duplicate, wontfix or invalid.</p>'
           '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">What ships</a></div>'
           '</div></section>')
    return HOME.site_top("ships") + hero + status + other + end


def doc(theme, W, H_, pre):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H_}"><title>q-circle: labels</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"><link rel="stylesheet" href="{pre}screens/labels.css"></head>'
            f'<body>{page()}</body></html>')


def site_links(h):
    h = HOME.swap(h, '<a class="qc-link" href="#">← What ships</a>', '<a class="qc-link" href="ships.html">← What ships</a>')
    h = HOME.swap(h, '<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>')
    h = HOME.swap(h, '<a class="qc-btn" href="#">What ships</a>', '<a class="qc-btn" href="ships.html">What ships</a>')
    return HOME.menu_link(h)


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "labels.css").write_text(CSS)
        (out / "17-labels").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "17-labels" / fn).write_text(doc(theme, W, Hh, "../../"))
        (design.resolve().parent / "site" / "labels.html").write_text(site_links(doc("light", 1280, 900, "../design/")))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(HOME.CSS)
    (out / "screens" / "labels.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-labelpage-{theme}-{w}.html").write_text(doc(theme, W, Hh, ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
