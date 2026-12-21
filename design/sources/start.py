"""Get started page (website): the first steps, from an empty account to a working loop.

python3 start.py <out> <design-dir>
  <out> = <design>/screens: writes 13-start/<theme>.html and <theme>-1280.html plus start.css, and site/start.html;
  else a flat scratch build: S-start-<theme>-<w>.html with tokens/, fonts/, components/ and screens/ copied beside them.
Uses the homepage's section layout (home.css) and adds CO16, the command block. The human in the loop is "you";
the session skills carry their site names, start-agent and stop-agent.
"""
import pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import home as HOME  # noqa: E402

e = S.e

CSS = """
/* CO16 command block: what to type, ink ground, one command per line, a comment line in muted ink */
.cmd{background:var(--tw-text);color:var(--tw-bg);border:var(--qc-stroke) solid var(--tw-divider-strong);padding:14px 16px;margin:12px 0 4px;
 font:500 15px/24px ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
.cmd i{font-style:normal;opacity:.72}
/* start: a step, its why in a bordered note */
.s-why{border:var(--qc-rule) solid var(--tw-divider-strong);background:var(--tw-surface);padding:12px 16px;margin:4px 0 14px}
.s-why b{display:block;margin-bottom:2px}
.h-body h3{font-size:20px;margin:22px 0 4px}
/* start: what you need, a detail list (CO09) with a wider term column; the App's set-up as numbered lines */
.s-req.qc-dl{grid-template-columns:170px 1fr;margin:8px 0 14px}
.s-req dd{display:block;font-size:16px;line-height:24px}
.s-steps{margin:8px 0 14px;padding-left:24px;font-size:16px;line-height:24px}
.s-steps li{margin:0 0 6px}
.s-docs{font-size:16px;line-height:24px}
/* start: the session cycle, four bordered cells in a row */
.s-cycle{display:grid;grid-template-columns:repeat(4,1fr);border:var(--qc-stroke) solid var(--tw-divider-strong);background:var(--tw-surface);margin:8px 0 18px}
.s-cycle>div{padding:12px 14px;border-right:var(--qc-rule) solid var(--tw-divider-strong)}
.s-cycle>div:last-child{border-right:0}
.s-cycle b{display:block;font:700 13px var(--tw-font-alt);color:var(--tw-text-muted)}
.s-cycle code{display:inline-block;margin:4px 0 6px;font-size:14px}
.s-cycle p{font-size:15px;line-height:21px}
@media (max-width:600px){
 .s-cycle{grid-template-columns:1fr 1fr}
 .s-cycle>div:nth-child(2){border-right:0}
 .s-cycle>div:nth-child(-n+2){border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
 .cmd{font-size:14px;line-height:22px}
 .s-req.qc-dl{grid-template-columns:1fr}
 .s-req dt{border-bottom:0;padding-bottom:0}
}
"""


def cmd(*lines):
    """CO16: lines starting with '#' are comments."""
    return '<div class="cmd">' + "\n".join(f"<i>{e(x)}</i>" if x.startswith("#") else e(x) for x in lines) + "</div>"


def why(text):
    return f'<div class="s-why"><b>Why</b>{e(text)}</div>'


CYCLE = [
    ("Start", "/start-agent <name>", "Reads the rules and the session's handoff, with its age and the commits since, then the app and its current milestone. Prints a short brief."),
    ("Work", "", "The session works through its milestone. It looks up roles and decisions in the wiki before it asks you."),
    ("Stop", "/stop-agent", "Writes the handoff, commits and pushes, and passes the repo's gate. Run it before you leave or clear."),
    ("Clear", "/clear", "Empties the conversation when it runs long or a task is done. Start again: the handoff brings the context back."),
]


REQUIRED = [
    ("GitHub account", "Holds the q-circle repo and one repo per app. Issues and milestones carry the status of all work."),
    ("GitHub App", "The bot your sessions act as. It opens and merges pull requests and files issues, so nothing is written under your name. Set-up below."),
    ("Claude Code", "Runs every session. Use a paid plan: the loop runs several sessions a day."),
    ("git and gh", "git holds the code. gh, logged in, is how you and the sessions reach GitHub."),
    ("Python and gitleaks", "Python runs the loop's scripts: 3.11 or later for q-circle, 3.13 for an app from the template. gitleaks looks for keys before anything is pushed."),
]

LATER = [
    ("Second model provider", "Independent reviews: a model from another family reviews the code Claude wrote. "
     "Until then, see Reviews with one provider below.", "#s-one-provider"),
    ("Test and prod hosts", "Where a release runs: test first, then prod on your yes. Needed at the first release, not for the first milestone.",
     "#s-hosts"),
]

COSTS = [
    ("Claude Code plan", "Every session, subagent and Claude review runs on it. The loop runs several sessions a day: a plan with higher limits means fewer stops for quota."),
    ("Second provider", "Optional. Its own subscription or pay-per-use account."),
    ("Hosts", "Whatever your host costs. One small server can run test and prod of several apps."),
    ("GitHub", "Private repos and the check on GitHub Actions; private repos get a monthly allowance of Actions minutes. "
               "Protecting main in a private repo needs a paid GitHub plan."),
]

HOSTS = [
    ("Test", "A disposable copy of prod's data, or a reviewed sample. Its own hostname and a test token only; no backup."),
    ("Prod", "The real data, backed up, with a health check that is monitored. Its own hostname."),
]

DOCS = [
    ("Claude Code", "https://code.claude.com/docs/en/setup"),
    ("GitHub CLI", "https://cli.github.com/"),
    ("git", "https://git-scm.com/downloads"),
    ("Python", "https://www.python.org/downloads/"),
    ("gitleaks", "https://github.com/gitleaks/gitleaks#installing"),
]

APP_STEPS = [
    "Create the App: on GitHub, Settings, Developer settings, GitHub Apps, New GitHub App. It needs no webhook.",
    "Repository permissions: Contents, Issues, Pull requests, Workflows and Actions read and write; Checks and Metadata read.",
    "Install the App on your account. Add the q-circle repo once you have created it in step 1, and later every app repo. In each app repo, protect main: "
    "require the check to pass before a merge. Not in q-circle: its sessions save their pages straight to main, after the check has run on your computer.",
    "Generate a private key and keep it outside every repo, in a file only you can read. The lines below put it where gh-bot.toml looks for it. "
    "A password manager works too: q-circle.toml says how.",
]


def dl(rows):
    """CO09 rows: (term, text) or (term, text, link) where the link goes to a section on this page."""
    def dd(r):
        return e(r[1]) + (f' <a class="qc-link" href="{r[2]}">Read more</a>' if len(r) > 2 else "")
    return '<dl class="qc-dl s-req">' + "".join(f"<dt>{e(r[0])}</dt><dd>{dd(r)}</dd>" for r in rows) + "</dl>"


def page():
    hero = ('<section class="h-hero"><div class="h-say"><h1>Get started</h1></div><div class="h-pitch">'
            '<p class="lead">What you need, set up once. Then three steps to a working loop: your q-circle repo, which brings the wiki and its tools, '
            'a playground app to try every role on, and sessions you start, stop and clear.</p></div></section>')
    docs = ", ".join(f'<a class="qc-link" href="{u}">{e(t)}</a>' for t, u in DOCS)
    zero = ('<section class="h-sec"><h2>Before you start</h2><div class="h-body">'
            '<p class="h-pre"><b>Pre-release.</b> Every file and command below is in the repo, but starting an app from it is not yet tested end to end. '
            'Put your GitHub account where a command says <code>YOU</code>.</p>'
            '<p>Five things, set up once. The rest comes later, when the loop first needs it.</p>'
            + dl(REQUIRED)
            + cmd("# macOS and Linux; on Windows, use WSL and the Linux lines",
                  "# Claude Code",
                  "curl -fsSL https://claude.ai/install.sh | bash",
                  "# git, gh, gitleaks and Python on macOS, with Homebrew",
                  "brew install git gh gitleaks python python@3.13",
                  "# on Linux: git, gh, gitleaks and Python 3.13 from your package manager or their install pages",
                  "# then log gh in, tell git who you are, and check that Python is 3.11 or later",
                  "gh auth login",
                  'git config --global user.name "YOUR NAME"',
                  'git config --global user.email "YOU@example.com"',
                  "python3 --version")
            + f'<p class="s-docs">Install pages: {docs}.</p>'
            + '<h3>Your GitHub App</h3>'
            '<p style="font-size:16px;line-height:24px">Create it once, under your GitHub account. Every app repo you add later gets it too.</p>'
            '<ol class="s-steps">' + "".join("<li>" + e(s).replace("gh-bot.toml", "<code>gh-bot.toml</code>") + "</li>" for s in APP_STEPS) + '</ol>'
            + cmd("# the key you downloaded, and the App ID from the App's page",
                  "mkdir -p ~/.config/q-circle",
                  "mv ~/Downloads/YOUR-APP.*.private-key.pem ~/.config/q-circle/gh-app.pem",
                  "echo YOUR-APP-ID > ~/.config/q-circle/gh-app-id",
                  "chmod 600 ~/.config/q-circle/gh-app*")
            + why("Sessions merge pull requests and close issues on their own. As a bot they do it under its name, with only the permissions "
                  "you gave the App: each call gets a one-hour token for one repo and nothing more. Every change shows who made it.")
            + '<p class="s-docs">GitHub\'s guide: <a class="qc-link" href="https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app">Registering a GitHub App</a>.</p>'
            + '<h3>Add later</h3>'
            '<p style="font-size:16px;line-height:24px">Each one when the loop first needs it.</p>'
            + dl(LATER)
            + '<h3>What it costs</h3>'
            '<p style="font-size:16px;line-height:24px">No prices here: they change. These are the things that cost money.</p>'
            + dl(COSTS)
            + '<p class="s-docs">Which model does which job is set in one file, <code>model-chains.toml</code>: the coding chain and the review chain, '
            'each a fixed order of models. Change it there; every session picks it up on its next call.</p>'
            + '</div></section>')
    one = ('<section class="h-sec"><h2>1. Create your q-circle repo</h2><div class="h-body">'
           '<p>One private repo named q-circle, made from the template. The template brings the wiki, ready to fill, and the tools every session uses (<a class="qc-link" href="#">what ships</a>). There is no server and nothing to deploy.</p>'
           + why("Agents forget everything between sessions. The roles, handoffs, decision logs, knowledge and rules have to live "
                 "in one place every session reads and writes, apart from any single app, so they outlast each app and serve all of them.")
           + cmd("# create the repo from the template and open it",
                 "gh repo create q-circle --private --template Ulef1005/q-circle",
                 "gh repo clone q-circle && cd q-circle",
                 "# the tools of the repo's own check",
                 "python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt",
                 "# your settings",
                 "cp -n q-circle.toml.example q-circle.toml",
                 "for f in gh-bot repo-registry session-roster; do cp -n scripts/$f.toml.example scripts/$f.toml; done",
                 "# now open the four files: your GitHub account for your-name, your name in q-circle.toml. Then save the three that belong in git",
                 "git add scripts/gh-bot.toml scripts/repo-registry.toml scripts/session-roster.toml",
                 'git commit -m "My settings" && git push',
                 "# add the repo to your GitHub App, then: labels, settings, and can the bot reach it?",
                 "template/scripts/github-setup.sh --repo YOU/q-circle")
           + '<h3>Your first session: the wiki-agent</h3>'
           '<p style="font-size:16px;line-height:24px">The first session you open in q-circle is the wiki-agent. It guards the wiki and its rules, '
           'files your ideas into the wiki and as issues, and passes your decisions to the other sessions. Its name is how the others reach it.</p>'
           + cmd("claude -n wiki-agent", "/start-agent wiki-agent")
           + '</div></section>')
    two = ('<section class="h-sec"><h2>2. Build a playground app</h2><div class="h-body">'
           '<p>Your first app is a small one: a reading list. Books with a status (want to read, reading, done) and a note each.</p>'
           + why("The app matters less than the loop. A reading list is small and needs no private data, yet every station has work: "
                 "research and personas for marketing and product, issues and a milestone, your decision, screens from the design role, slicing for the architect, "
                 "then build, review, test and release.")
           + cmd("# in the wiki-agent session: file the idea",
                 "File an idea: a reading list app. Books with want to read, reading, done, and a note.",
                 "# then plan the app; its repo follows after your yes",
                 "/app-new reading-list")
           + '<p style="font-size:16px;line-height:24px"><code>/app-new</code> first asks what is missing and writes the plan. You have it tested with <code>/project-review</code> in a fresh session and approve it. Then it makes the app\'s files from the app template '
           'in a folder beside q-circle, runs their check, asks before it creates the repo on GitHub, and files the milestones. The app gets its own session, named after it. '
           'From here the loop runs: you decide which milestone comes next and approve the design; the agents do the rest.</p>'
           + '<h3>On another computer</h3>'
           '<p style="font-size:16px;line-height:24px">Install the tools and log gh in as in Before you start. Put the App\'s private key, its ID and your <code>q-circle.toml</code>, which are not in git, where they are on your first computer. Then clone both repos side by side, make the <code>.venv</code> folder as in step 1, and start the sessions as in step 3.</p>'
           + cmd("# q-circle and the app, in the same folder",
                 "gh repo clone q-circle",
                 "gh repo clone reading-list")
           + '</div></section>')
    cycle = "".join(f'<div><b>{i:02d} {e(t)}</b>{f"<code>{e(c)}</code>" if c else ""}<p>{e(d)}</p></div>' for i, (t, c, d) in enumerate(CYCLE, 1))
    three = ('<section class="h-sec"><h2>3. Work with sessions</h2><div class="h-body">'
             '<p>A session is one Claude Code conversation with a name. Each app has its own, named after the app; '
             'the wiki-agent and the role sessions have theirs. Every session runs the same cycle.</p>'
             f'<div class="s-cycle">{cycle}</div>'
             + cmd("# a day on the playground app",
                   "# every session starts in q-circle, where the rules and skills are",
                   "cd q-circle && claude -n reading-list",
                   "/start-agent reading-list",
                   "# ... work ...",
                   "/stop-agent",
                   "/clear",
                   "# picks up from the handoff",
                   "/start-agent reading-list")
             + '<h3>When to clear</h3>'
             '<p style="font-size:16px;line-height:24px">Clear when a task is done or the conversation runs long. '
             'Always stop first: what is not in the handoff, the wiki or an issue is gone after a clear.</p>'
             + '</div></section>')
    hosts = ('<section class="h-sec" id="s-hosts"><h2>Your first release: test and prod</h2><div class="h-body">'
             '<p>Every app runs twice. Any host that can run the app and that you can reach works: a small server, a rented one, a machine at home.</p>'
             + dl(HOSTS)
             + '<p style="font-size:16px;line-height:24px">Every change goes to test first. You approve it on test; then the same commit is promoted to prod and tagged '
             '<code>prod-&lt;sha&gt;</code>. A schema change is rehearsed on a fresh copy of prod first, and the app\'s rollback is written down and tried once on test '
             'before its first release.</p>'
             + '</div></section>')
    single = ('<section class="h-sec" id="s-one-provider"><h2>Reviews with one provider</h2><div class="h-body">'
           '<p>The review chain skips every reviewer from the model family that wrote the code, so Claude never reviews Claude by default.</p>'
           '<p style="font-size:16px;line-height:24px">With Claude alone, every step is skipped and the session stops and asks you. '
           'Your answer for that change: allow a Claude review on its own. It runs read-only on a copy, on a different model than the author\'s, and sees only the change.</p>'
           + why("A reviewer from the same family tends to share the author's blind spots. A Claude review on another model still catches bugs, "
                 "but less independently. Add a second provider when you can.")
           + '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a><a class="qc-btn" href="#">Read the basics</a></div>'
           + '</div></section>')
    return HOME.site_top("start") + hero + zero + one + two + three + hosts + single


def doc(theme, W, H_, pre):
    return (f'<!DOCTYPE html><html lang="en" class="tw-{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><meta name="frame-size" content="{W} {H_}"><title>q-circle: get started</title>'
            f'<link rel="stylesheet" href="{pre}tokens/tokens.css"><link rel="stylesheet" href="{pre}tokens/q-circle-tokens.css">'
            f'<link rel="stylesheet" href="{pre}components/components.css"><link rel="stylesheet" href="{pre}screens/screens.css">'
            f'<link rel="stylesheet" href="{pre}screens/home.css"><link rel="stylesheet" href="{pre}screens/start.css"></head>'
            f'<body>{page()}</body></html>')


def site_links(h):
    for old, new in (('<a class="qc-tab" href="#" aria-current=page>Get started</a>', '<a class="qc-tab" href="start.html" aria-current=page>Get started</a>'),
                     ('<a class="qc-tab" href="#">Basics</a>', '<a class="qc-tab" href="basics.html">Basics</a>'),
                     ('<a class="qc-tab" href="#">The loop</a>', '<a class="qc-tab" href="loop.html">The loop</a>'),
                     ('<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>'),
                     ('<a class="qc-btn" href="#">Read the basics</a>', '<a class="qc-btn" href="basics.html">Read the basics</a>'),
                     ('<a class="qc-link" href="#">what ships</a>', '<a class="qc-link" href="ships.html">what ships</a>')):
        h = HOME.swap(h, old, new)
    return HOME.menu_link(h)


def main(out, design):
    out, design = pathlib.Path(out), pathlib.Path(design)
    out.mkdir(parents=True, exist_ok=True)
    if out.resolve() == (design / "screens").resolve():
        (out / "start.css").write_text(CSS)
        (out / "13-start").mkdir(exist_ok=True)
        for theme in ("light", "dark"):
            for w, (W, Hh) in S.WIDTHS.items():
                fn = f"{theme}.html" if w == "390" else f"{theme}-{w}.html"
                (out / "13-start" / fn).write_text(doc(theme, W, Hh, "../../"))
        (design.resolve().parent / "site" / "start.html").write_text(site_links(doc("light", 1280, 900, "../design/")))
        return
    for sub in ("tokens", "fonts", "components"):
        shutil.copytree(design / sub, out / sub, dirs_exist_ok=True)
    (out / "screens").mkdir(exist_ok=True)
    shutil.copy(design / "screens" / "screens.css", out / "screens" / "screens.css")
    (out / "screens" / "home.css").write_text(HOME.CSS)
    (out / "screens" / "start.css").write_text(CSS)
    for theme in ("light", "dark"):
        for w, (W, Hh) in S.WIDTHS.items():
            (out / f"S-start-{theme}-{w}.html").write_text(doc(theme, W, Hh, ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
