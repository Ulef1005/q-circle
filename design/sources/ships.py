"""What ships page (website): the skills, scripts, templates, roles and labels q-circle brings, and the stations that use each.

python3 ships.py <out> <design-dir>
  <out> = <design>/screens: writes 16-ships/<theme>.html and <theme>-1280.html plus ships.css, and site/ships.html;
  else a flat scratch build: S-ships-<theme>-<w>.html with tokens/, fonts/, components/ and screens/ copied beside them.
USES maps each station (by its title in stations.json) to the items it uses; the loop page shows them as its Uses row and
this page lists, per item, the stations that use it. The build fails when a station or an item is unknown.
scripts/test_site.py checks that every file an entry links to is in the repo.
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as HOME  # noqa: E402
import diagrams as D  # noqa: E402

e = S.e

GROUPS = [  # (anchor, heading, lead, [(id, name, what it does)]); FILES has the file of each id
    ("skills", "Skills", "Instructions a session loads when the task needs them. You start most of them by name.", [
        ("app-new", "/app-new", "Plans a new app with you. After your yes it makes the app's files from the template, runs their check, sets up its repo and files its milestones."),
        ("coach", "/coach", "Explains q-circle to you or anybody else: the idea, the reasons and every file, one part at a time, and answers questions."),
        ("start-agent", "/start-agent", "Starts a session: reads the rules and the session's handoff, with its age and the commits since, and prints a short brief."),
        ("stop-agent", "/stop-agent", "Stops a session: writes the handoff, commits and pushes, and passes the repo's gate."),
        ("ask-role", "ask-role", "Asks a role, such as product or marketing, for advice as a read-only subagent and records your decision in its log."),
        ("issue-slicer", "issue-slicer", "Checks an approved issue against the code and cuts it into slices with a done check each; product accepts them."),
        ("design-builder", "design-builder", "Builds an app's design system and screens step by step, each step approved by you in writing."),
        ("reviewer-chain", "reviewer-chain", "Runs the review before a change lands and checks each finding against the code."),
        ("handoff-read", "handoff-read", "Shows what another session left: its handoff, its age and what changed since."),
        ("project-start", "project-start", "Creates the page of a project that is not an app: the problem, the phases and the open questions."),
        ("project-open", "project-open", "Opens a project where it stands, or changes its status."),
        ("project-review", "project-review", "Tests a finished plan with questions, one at a time, before you approve it."),
    ]),
    ("scripts", "Scripts", "Plain Python and shell in the q-circle repo and the app template. Sessions run them; so can you.", [
        ("coder-chain", "coder-chain.py", "Drafts code as a diff from the coding chain's models, in their fixed order. The session applies, tests and commits it."),
        ("reviewer-chain-py", "reviewer-chain.py", "Sends a change to the review chain, read-only, and skips reviewers from the author's model family."),
        ("model-chains", "model-chains.toml", "The one file that says which models draft and review, and in which order."),
        ("gh-bot", "gh-bot.py", "Every GitHub write as your App: issues, labels, pull requests and merges, with a token for one repo per call."),
        ("check", "check.sh", "The repo's gate, in tiers: on commit, before landing and on GitHub. A pull request merges only on green."),
        ("promote", "promote.sh", "Moves the commit you approved on test to prod and tags it prod-<sha>. It refuses any other commit."),
        ("refresh-test", "refresh-test-data.sh", "Refreshes test with a disposable copy of prod's data, never copied back."),
        ("guards", "Two guards", "Hooks that run in every session: no commit that takes another session's files along, and no change before the rules are read."),
        ("helpers", "Helper scripts", "Handoffs, worktrees, the check across all repos, and the rest that skills and roles call."),
    ]),
    ("templates", "Templates", "Starting points the loop copies, so every app begins the same way.", [
        ("app-template", "App template", "A new app's repo: folders, the gate, the CI check, the runbook and the design folder."),
        ("issue-templates", "Issue templates", "Idea, enhancement and bug, each asking for what triage needs: the thought itself, the use case, or the steps to reproduce."),
        ("label-set", "Label set", "The labels below, created in every app repo by its set-up script."),
        ("plugin", "Claude Code plugin", "One command adds the coach and the set-up to Claude Code, before you copy the repo."),
    ]),
    ("rules", "Rules", "What every session reads before it works.", [
        ("contract", "CLAUDE.md", "The contract: what each page is for, who decides, how a session starts and stops."),
        ("standard", "q-circle standard", "How an app is planned, built, tested, released and retired, stage by stage."),
        ("wiki", "The wiki", "Ready to fill: an index, and the empty shape of every page."),
    ]),
]

FILES = {  # item id -> its file or folder in the repo
    **{i: f".claude/skills/{i}/SKILL.md" for i in ("app-new", "coach", "start-agent", "stop-agent", "ask-role", "issue-slicer", "design-builder",
                                                   "reviewer-chain", "handoff-read", "project-start", "project-open", "project-review")},
    "coder-chain": "scripts/coder-chain.py", "reviewer-chain-py": "scripts/reviewer-chain.py", "model-chains": "scripts/model-chains.toml",
    "gh-bot": "scripts/gh-bot.py", "check": "template/scripts/check.sh", "promote": "template/deploy/promote.sh",
    "refresh-test": "template/deploy/refresh-test-data.sh", "guards": ".claude/settings.json", "helpers": "scripts/README.md",
    "app-template": "template/README.md", "issue-templates": "template/.github/ISSUE_TEMPLATE", "label-set": "template/.github/labels.json", "plugin": "plugin/README.md",
    "contract": "CLAUDE.md", "standard": "standard/README.md", "wiki": "wiki/index.md",
}
ROLE_FILE = lambda n: f"roles/{n.lower().replace(' ', '-')}.md"

ROLES = [
    ("wiki-agent", "The standing helper session in q-circle: guards the wiki and its rules, files ideas and passes your decisions on."),
    ("Product", "Personas, milestones and triage; accepts the slices and checks at the gate that a milestone did its job."),
    ("Architect", "Plans a milestone with product and slices issues against the code."),
    ("Marketing", "Competitive research before positioning; optional for a small app."),
    ("Design", "Screens and frames for milestones with new or changed screens."),
    ("App session", "One per app: builds, reviews, lands, deploys and closes its issues."),
]

LABELS = [  # (labels, meaning)
    (("needs-triage", "triaged", "candidate", "approved", "sliced", "in-progress", "to-verify"),
     "The status path. Every open issue has exactly one status; who acts next is read from it alone. Sliced means build it."),
    (("needs-info", "possible-duplicate"), "Side states of triage: waiting for the filer, or a suspected duplicate. They count as the status too."),
    (("bug", "enhancement", "question", "documentation"), "The type, exactly one."),
    (("value: high", "value: medium", "value: low"), "Set by product when a milestone is defined, so you can order milestones."),
    (("effort: S", "effort: M", "effort: L"), "Set by the slicing, never before."),
    (("agent-buildable",), "Sliced so an autonomous agent can build it. Comes off when the issue or its slices change."),
    (("ui-design",), "New frames must be signed off before building."),
    (("waiting-on-owner",), "Waits on a decision of yours; assigned to you while it waits."),
    (("on-request", "housekeeping", "outside-request"), "Parked until asked for; repo upkeep; asked for by someone else."),
]

USES = {  # station title in stations.json -> item ids it uses
    "Idea arrives": ["issue-templates", "gh-bot"],
    "Competitive research": ["ask-role"],
    "Personas with use cases": ["ask-role"],
    "Issue filed": ["issue-templates", "gh-bot"],
    "Triage": ["label-set", "gh-bot"],
    "Milestone definition": ["gh-bot"],
    "Candidate for the maintainer": ["label-set", "gh-bot"],
    "The maintainer decides": [],
    "Design frames": ["design-builder"],
    "Milestone planning": ["gh-bot"],
    "Slicing": ["issue-slicer"],
    "Autonomous build": ["coder-chain", "model-chains"],
    "App session build": ["start-agent", "coder-chain", "stop-agent"],
    "Use case proved wrong": ["ask-role"],
    "Review": ["reviewer-chain", "reviewer-chain-py", "model-chains"],
    "Pull request and gate": ["check", "gh-bot"],
    "Deploy to test": [],
    "Close the issue": ["gh-bot"],
    "Promote to prod": ["promote"],
    "Did it do its job?": [],
}

ITEMS = {i: n for _, _, _, rows in GROUPS for i, n, _ in rows}
_titles = [s["t"] for s in S.ST]
if set(USES) != set(_titles):
    raise SystemExit(f"ships: USES and the stations differ: {sorted(set(USES) ^ set(_titles))}")
_bad = {i for v in USES.values() for i in v} - set(ITEMS)
if _bad:
    raise SystemExit(f"ships: USES names items this page lacks: {sorted(_bad)}")
if set(FILES) != set(ITEMS):
    raise SystemExit(f"ships: FILES and the items differ: {sorted(set(FILES) ^ set(ITEMS))}")


def uses_row(title):
    """The loop page's Uses row for one station: links to this page; frames link to #k-<id>, the site to ships.html#k-<id>."""
    ids = USES[title]
    if not ids:
        return ""
    return "<dt>Uses</dt><dd>" + ", ".join(f'<a class="qc-link" href="#k-{i}">{e(ITEMS[i])}</a>' for i in ids) + "</dd>"


CSS = """
/* what ships: items as CO09 rows with the stations that use them */
.k-list.qc-dl{grid-template-columns:200px 1fr}
.k-list dt code{font-size:14px}
.k-at{display:block;margin-top:4px;font-size:14px;color:var(--tw-text-muted)}
.k-lab{display:flex;flex-wrap:wrap;gap:6px}
@media (max-width:600px){.k-list.qc-dl{grid-template-columns:1fr}}
"""


def at(i):
    st = [n for n, s in enumerate(S.ST, 1) if i in USES[s["t"]]]
    if not st:
        return ""
    name = lambda n: D.site_title(S.ST[n - 1]["t"])
    return '<span class="k-at">Used at ' + ", ".join(f'<a class="qc-link" href="#s{n}">{n:02d} {e(name(n))}</a>' for n in st) + "</span>"


def group(anchor, head, lead, rows):
    dl = "".join(f'<dt id="k-{i}"><a class="qc-link" href="repo:{FILES[i]}"><code>{e(n)}</code></a></dt><dd>{e(d)}{at(i)}</dd>' for i, n, d in rows)
    return (f'<section class="h-sec" id="k-{anchor}"><h2>{e(head)}</h2><div class="h-body"><p>{e(lead)}</p>'
            f'<dl class="qc-dl k-list">{dl}</dl></div></section>')


def page():
    hero = ('<section class="h-hero"><div class="h-say"><h1>What ships</h1></div><div class="h-pitch">'
            '<p class="lead">Everything q-circle brings, and the stations of the loop that use each part. All plain files: '
            'skills and roles in markdown, scripts in Python and shell.</p>'
            f'<p class="h-pre"><b>Version {HOME.VERSION}.</b> Each name opens its file. {e(HOME.TESTED)}</p></div></section>')
    body = "".join(group(*g) for g in GROUPS)
    roles = ('<section class="h-sec" id="k-roles"><h2>Roles</h2><div class="h-body"><p>One page per role: its job, its start prompt and its model. '
             'A role runs as its own session or as an advisor you ask.</p><dl class="qc-dl k-list">'
             + "".join(f'<dt><a class="qc-link" href="repo:{ROLE_FILE(n)}">{e(n)}</a></dt><dd>{e(d)}</dd>' for n, d in ROLES) + "</dl></div></section>")
    labs = ('<section class="h-sec" id="k-labels"><h2>Labels</h2><div class="h-body"><p>How the roles hand work on, in every app repo.</p>'
            '<dl class="qc-dl k-list">'
            + "".join(f'<dt><span class="k-lab">{"".join(S.tag(x) for x in ls)}</span></dt><dd>{e(m)}</dd>' for ls, m in LABELS)
            + '</dl><p style="font-size:16px;line-height:24px"><a class="qc-link" href="#">Every label explained: what it means, who sets it, what comes next</a></p>'
            '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">Get started</a></div>'
            '</div></section>')
    return HOME.site_top("ships") + hero + body + roles + labs


def doc(theme, W, H_, pre):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H_}"><title>q-circle: what ships</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"><link rel="stylesheet" href="{pre}screens/ships.css"></head>'
            f'<body>{HOME.repo_links(page(), pre)}</body></html>')


def site_links(h):
    h = HOME.swap(h, '<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>')
    h = HOME.swap(h, '<a class="qc-btn" href="#">Get started</a>', '<a class="qc-btn" href="start.html">Get started</a>')
    h = HOME.swap(h, '<a class="qc-link" href="#">Every label explained', '<a class="qc-link" href="labels.html">Every label explained')
    h = h.replace('href="#s', 'href="loop.html#s')
    return HOME.menu_link(h)


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "ships.css").write_text(CSS)
        (out / "16-ships").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "16-ships" / fn).write_text(doc(theme, W, Hh, "../../"))
        (design.resolve().parent / "site" / "ships.html").write_text(site_links(doc("light", 1280, 900, "../design/")))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(HOME.CSS)
    (out / "screens" / "ships.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-ships-{theme}-{w}.html").write_text(doc(theme, W, Hh, ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
