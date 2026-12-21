"""The q-circle standard page (website): what counts as an app, the eleven stages with their done checks, and the parts the
loop pages do not cover in depth (stack and data model, open-source release, marketing after research, refactor rounds,
SEO and the app's website, deviations). Links to Research and personas, How design works, Testing and Run your app.

python3 standard.py <out> <design-dir>
  <out> = <design>/screens: writes 22-standard/<theme>.html and <theme>-1280.html plus standard.css, and site/standard.html;
  else a flat scratch build: S-standardpage-<theme>-<w>.html beside copies of tokens/, fonts/, components/ and screens/.
Facts from the q-circle standard and the development guideline, made generic, written for "you".
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import textpage as T  # noqa: E402

e = S.e
NAME, FRAME, TITLE = "standard", "22-standard", "The q-circle standard"
BACK = ("The loop", "#")
CSS = """
.a-stages{width:100%;border-collapse:collapse;margin:8px 0 14px;font-size:15px;line-height:22px}
.a-stages th,.a-stages td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.a-stages thead th{font:700 13px var(--tw-font-alt);color:var(--tw-text-muted);border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}
.a-stages td.n{font:700 15px var(--tw-font-alt);color:var(--tw-text-muted);width:36px}
.a-stages td.s{width:24%;font-weight:700}
.a-stages .qc-tag{margin-left:6px}
@media (max-width:600px){
 .a-stages thead{display:none}
 .a-stages,.a-stages tbody,.a-stages tr,.a-stages td{display:block;width:auto}
 .a-stages tr{padding:10px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .a-stages td{border:0;padding:2px 0}.a-stages td.n{display:inline;width:auto;margin-right:8px}.a-stages td.s{display:inline;width:auto}
}
"""

APP = [
    "An app has its own name, logo and icons, its own data model, a UX concept and a backup concept, and may be released as open source. "
    "Usually it is a web app you can install (a PWA).",
    "A container or script that only runs on your server is a service, not an app: it needs a deploy runbook, not this standard.",
    "Each app has its own repo, and its screens live there. So do the files that run it on your server: "
    "the services, the proxy entry and the scripts that deploy, promote and refresh test, all in the app's deploy folder.",
    "Every app runs as test and prod; a change reaches prod only after you approve it on test.",
    "The stages are a checklist, not a plan: the app's page in the wiki shows where each stands, its project page holds the phases.",
]

# (no, stage, done when, link (page, text) or None, optional/provisional note)
STAGES = [
    (1, "Idea and spec", "The project page is approved and the README links to the spec.", ("research", "Research and personas"), ""),
    (2, "Identity and design", "Logo, icon, tokens, components and one screen per function approved in writing, all in design/.",
     ("design", "How design works"), ""),
    (3, "Stack and data model", "The stack is decided, the data model written down, every database change versioned.", ("#a-stack", "below"), ""),
    (4, "Repo and checks", "scripts/check.sh passes from a fresh clone and is the repo's registered check.", ("testing", "Testing"), ""),
    (5, "Deploy and monitoring", "Test and prod are up, /health answers, the monitor is green.", ("run", "Run your app"), ""),
    (6, "Backup and recovery", "Every place the app keeps data is backed up, and one restore is tested and recorded.", ("run", "Run your app"), ""),
    (7, "UX concept", "Black-and-white wireframes approved; the screen list and the offline rules written.", ("design", "How design works"), ""),
    (8, "Open-source release", "Licence, publication check and the public repo.", ("#a-oss", "below"), "Optional"),
    (9, "Maintenance", "The version in /health, a changelog, upstream releases tracked.", ("run", "Run your app"), ""),
    (10, "Marketing", "A plan as data, posts in order, a dated review against your measure.", ("#a-market", "below"), "Optional"),
    (11, "Code refactor", "A round you start, from a release tag: every package merged or closed with its reason.", ("#a-refactor", "below"), "Optional"),
]

ORDER = ("In practice the order differs from the numbers: the idea and spec first, then the wireframes (7) before the stack (3), "
         "and the design (2) only after a working proof of concept. Repo and checks (4) start with the first commit; deploy and backup "
         "(5 and 6) together gate going live; maintenance (9) starts at go-live.")

STACK = [
    "The stack decision is written on the project page with the options and the reason. A simple default (Python, SQLite, "
    "a frontend without a build step) needs no reason; anything else does.",
    "Dependencies are pinned exactly, the runtime version is declared, container base images are pinned.",
    "docs/data-model.md has one line per field and names who writes each store. The README's state table lists every place data is kept: "
    "the backup is built from it.",
    "The schema has a version number. Changes only go forward, the app refuses a version it does not know, and every change has a test "
    "that keeps existing rows.",
    "A change that rewrites live data follows a runbook rehearsed on test from a fresh backup: test, prod (backup first) and the way back.",
]

OSS = [
    "The decision (what is released, the licence, whether a demo is public) is written on the project page. A checklist marks each item "
    "must, should or later; every must has to pass before the repo goes public.",
    "Rights: a complete LICENSE, upstream notices kept, every file and picture yours to license, compatible dependency licences.",
    "Clean content: a secret scan over the whole history; no personal data, host names, local addresses, absolute paths or real test data.",
    "Community files: README, CONTRIBUTING and SECURITY with a private way to report; supply chain: secret scanning, Dependabot, "
    "CI running check.sh, version tags with release notes.",
    "You switch the repo to public, never an agent. A repo that began private moves to a fresh repo from a snapshot; the old history stays "
    "a private archive.",
    "Every release follows a RELEASING.md checklist. A published tag is never moved: a mistake is fixed with a patch release.",
]

MARKET = [
    "Only for an app you want others to use. The plan is data: channels, events and outside users in one file per app; what GitHub "
    "already knows (releases, stars) is read from there, never copied.",
    "Six phases, each started on your yes: your measure and a landing page a stranger can follow; durable listings; the audience's own "
    "communities; personal outreach; launches on broad channels; a dated review.",
    "Agents draft, you post, from your own accounts. Only shipped features are claimed, one channel per week, each channel's rules read first.",
    "You set a review date and two targets: a public count (such as stars) and outside users, people other than you who run the app. "
    "Below both on the date, promotion stops and the result is written down.",
    "Search: short titles that lead with what people type, slugs that never change, one sitemap and one canonical address, "
    "question pages that answer one real question each.",
    "An app with its own domain gets a static website built in CI, real screenshots, the legal pages your country requires, "
    "and analytics only if you decide so.",
]

REFACTOR = [
    "Only you start a round, on a release tag, never on a moving branch. It gets its own milestone and ends in a patch release.",
    "The goal is one place that reads each concept, then less complexity. Behaviour does not change.",
    "A keep-list names what must never be removed or merged: migrations, the public API, the health check.",
    "No paid model run without your yes on the models and the estimated cost.",
    "Only verified findings become changes, as packages you approve. Done when each package is merged or closed with its reason.",
]

DEVIATIONS = [
    "Where an app departs from the standard, its app page lists it as a numbered deviation.",
    "Each one carries a recommendation (fix or accept, with the reason) and your decision. Until you decide it reads \"recorded, undecided\".",
    "A fix goes into the app's own project plan.",
    "An app is only enforced by the standard's checks once none of its open deviations would block them.",
]


def stage_rows():
    rows = []
    for n, s, done, link, note in STAGES:
        tag = S.tag(note) if note else ""
        if link[0].startswith("#"):
            more = f'<a class="qc-link" href="{link[0]}">{e(link[1])}</a>'
        else:
            more = f'<a class="qc-link" href="#p-{link[0]}">{e(link[1])}</a>'
        rows.append(f'<tr><td class="n">{n:02d}</td><td class="s">{e(s)}{tag}</td><td>{e(done)}</td><td>{more}</td></tr>')
    return ('<table class="a-stages"><thead><tr><th>#</th><th>Stage</th><th>Done when</th><th>More</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


def page():
    return (T.hero(TITLE, "Every app built with the loop meets the same standard: eleven stages, each with a check that says when it is done. "
                   "The loop builds an app's features; the standard makes sure each app can be run, restored and handed on.", BACK)
            + T.section("What counts as an app", T.bullets(APP))
            + T.section("The stages", stage_rows() + f'<p style="font-size:16px;line-height:24px">{e(ORDER)}</p>', "a-stages")
            + T.section("Stack and data model", T.bullets(STACK), "a-stack")
            + T.section("Open-source release", T.bullets(OSS), "a-oss")
            + T.section("Marketing, search and the website", T.bullets(MARKET), "a-market")
            + T.section("Code refactor rounds", T.bullets(REFACTOR), "a-refactor")
            + T.section("Deviations", T.bullets(DEVIATIONS)
                        + '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a>'
                        '<a class="qc-btn" href="#p-run">Run your app</a><a class="qc-btn" href="#p-testing">Testing</a></div>'))


LINKS = [('<a class="qc-link" href="#">← The loop</a>', '<a class="qc-link" href="loop.html">← The loop</a>'),
         ('<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>')]


def site_fix(h):
    for p in ("research", "design", "testing", "run"):
        h = h.replace(f'href="#p-{p}"', f'href="{p}.html"')
    return h


if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
