"""Run your app page (website): test and prod, deploying and promoting, rollback, health and monitoring, backup and
restore, versions and releases, dependency updates, and the GitHub set-up.

python3 run.py <out> <design-dir>
  <out> = <design>/screens: writes 21-run/<theme>.html and <theme>-1280.html plus run.css, and site/run.html;
  else a flat scratch build: S-runpage-<theme>-<w>.html beside copies of tokens/, fonts/, components/ and screens/.
Facts from the q-circle standard (deploy and monitoring, backup and recovery, maintenance, GitHub), made generic, written for "you".
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import textpage as T  # noqa: E402

NAME, FRAME, TITLE = "run", "21-run", "Run your app"
CSS = ""
BACK = ("The q-circle standard", "#")

PATH = [
    ("Pull request, green check", "Every change goes to test first, as a pull request whose check is green.",
     "the change merged to main.", ""),
    ("Deploy to test", "A narrow test-deploy script puts one commit, named by its hash, on test. It can only reach test. "
     "A database change is rehearsed there on a fresh copy of prod's data; a screen change is looked at there.",
     "the commit running on test.", "you check it on test; your yes is recorded against that exact commit."),
    ("Promote to prod", "promote.sh moves the very commit you approved to prod and tags it prod-<hash>. It never rebuilds, and it refuses "
     "any other commit. A one-way database change names itself, cites a fresh, checked backup and says the way back.",
     "prod running the approved commit; /health shows the new version.", "you say yes to every prod deploy."),
    ("Rollback, written down", "Each app writes down how to go back one release and what that means for its data, "
     "and tries it once on test before the first release.",
     "a rollback you have already seen work.", "you say yes to going back."),
]

ENVS = [
    "Every app runs twice: test and prod, each with its own address, port, checkout and data folder.",
    "Prod holds the real data. Test holds a throwaway copy made by refresh-test-data.sh, never copied back; a reviewed sample set is fine "
    "if the app's decision records say why.",
    "Test gets a test token and no real integrations. Only prod is backed up and monitored.",
    "No secrets in a plain .env file: the template holds references to your secret store only.",
    "You decide who can reach each one, private or public, and that decision is written down.",
]

HEALTH = [
    "GET /health returns the status and the version, and checks the app's own store, for example with one database query.",
    "An uptime monitor watches /health on prod.",
    "Every backup job has its own missed-run check, so a backup that did not happen raises an alert.",
    "Scheduled jobs and their times are listed in the runbook; updates and reboots of the server avoid them.",
    "Every run writes all its counters, zero included: a missing number means the step did not run.",
]

BACKUP = [
    "The state table in the README lists every place the app keeps data. Each one is backed up, or marked rebuildable with how.",
    "Databases are dumped consistently first (for SQLite, its backup API), and only the dump is archived. The dump step fails if the "
    "database is missing, instead of backing up nothing.",
    "The runbook says how to restore: what to extract, where each file goes, how to stop and start the app, and how to prove the data is back.",
    "One restore is tested before go-live: the latest archive into a scratch folder, every database opened, row counts compared with the live store.",
    "The restore test is repeated after every database change and every six months, with the date and the result written down. "
    "A backup you have never restored is a hypothesis.",
]

RELEASES = [
    "One version number (semantic), shown in /health and in the app. Every deployed change raises it.",
    "CHANGELOG.md has one entry per version: what changed, and what was not checked.",
    "At each release the docs are read again against the code, and what is stale is fixed in the same release.",
    "The order: release commit, the full gate, CI and the build for the tag, the candidate once on test (with the database upgrade on a copy "
    "of real data), prod after a checked backup, and the tag last, on the commit you name.",
    "A fix for a released version is built on a branch from that release's tag. New upstream releases of the app's key "
    "dependencies are tracked, so you notice them.",
]

UPKEEP = [
    "Dependabot runs weekly: minor and patch updates grouped into one pull request per ecosystem, each major version on its own. "
    "Packages that must move together share a group.",
    "Every update runs the full gate before it is deployed. A stale update is brought up to date by merging main into it.",
    "A new runtime version waits until every compiled dependency supports it; the image, CI and local setup move in one commit.",
    "Before an API changes in a breaking way, every client of the old version is found and listed.",
    "Each app writes down when it would no longer be needed, and what then happens to its data.",
]

GITHUB = [
    "The repo is made from the app template: issue templates, the check workflow, Dependabot, the community files and a folder for decisions (ADRs).",
    "A set-up script adds the labels and deletes merged branches automatically; templates do not copy them.",
    "Every code change lands as a pull request, one concern each, about 100 to 400 lines. A draft runs no check; ready for review starts it.",
    "Agents write to GitHub through one GitHub App of yours, with write access to issues, pull requests and contents only. "
    "Its merge refuses any pull request without a green check.",
    "Decisions that bind later work are written as ADRs. An accepted ADR is never edited, only replaced by a new one.",
]


def page():
    return (T.hero(TITLE, "Every app runs on test and prod. A change reaches prod only as the exact commit you approved on test; "
                   "it is monitored, backed up, and restorable.", BACK)
            + T.section("From pull request to prod", T.steps(PATH))
            + T.section("Test and prod", T.bullets(ENVS))
            + T.section("Health and monitoring", T.bullets(HEALTH))
            + T.section("Backup and restore", T.bullets(BACKUP))
            + T.section("Versions and releases", T.bullets(RELEASES))
            + T.section("Keeping it up to date", T.bullets(UPKEEP))
            + T.section("GitHub set-up", T.bullets(GITHUB)
                        + '<p style="font-size:16px;line-height:24px">The stations: <a class="qc-link" href="#s17">Deploy to test</a>, '
                        '<a class="qc-link" href="#s19">Promote to prod</a>.</p>'
                        '<div class="h-start"><a class="qc-btn primary" href="#">The q-circle standard</a>'
                        '<a class="qc-btn" href="#">Testing</a></div>'))


LINKS = [('<a class="qc-link" href="#">← The q-circle standard</a>', '<a class="qc-link" href="standard.html">← The q-circle standard</a>'),
         ('<a class="qc-btn primary" href="#">The q-circle standard</a>', '<a class="qc-btn primary" href="standard.html">The q-circle standard</a>'),
         ('<a class="qc-btn" href="#">Testing</a>', '<a class="qc-btn" href="testing.html">Testing</a>'),
         ('href="#s17"', 'href="loop.html#s17"'), ('href="#s19"', 'href="loop.html#s19"')]

if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
