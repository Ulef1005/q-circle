"""Testing page (website): the kinds of tests an app has, the gate's three tiers, the rules, and what blocks a merge
or a release.

python3 testing.py <out> <design-dir>
  <out> = <design>/screens: writes 20-testing/<theme>.html and <theme>-1280.html plus testing.css, and site/testing.html;
  else a flat scratch build: S-testingpage-<theme>-<w>.html beside copies of tokens/, fonts/, components/ and screens/.
Facts from the q-circle standard's test standard and repo checks, written for "you".
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import textpage as T  # noqa: E402

NAME, FRAME, TITLE = "testing", "20-testing", "Testing"
CSS = ""
BACK = ("The q-circle standard", "#")

KINDS = [
    "Unit tests beside the code: pytest for Python (test_<module>.py), the built-in node --test runner for JavaScript "
    "(<module>.test.mjs). No extra framework.",
    "Shell scripts: shellcheck at warning level.",
    "Static pages: the logic lives in a .js module and that module is tested; markup alone is not.",
    "Screenshot tests in a real browser, compared with the approved design frames.",
    "Golden-output tests that pin the hash of what a command produces.",
    "Delivery that must survive going offline is tested with a scripted fetch that succeeds, fails, goes offline and is refused.",
    "Text written by a model is tested in four steps on fixed inputs: the right facts, numbers that match the source, "
    "a takeaway that follows, then tone and length.",
]

TIERS = [
    ("On commit", "Runs on the staged files within about 5 seconds: linting and the commit-message checks.",
     "a commit that fails never happens.", ""),
    ("Before landing", "Runs on your machine on the files changed against main, within about 30 seconds: only what CI cannot run, "
     "such as screenshot checks when a screen changed. A repo without CI runs everything here.",
     "the session lands nothing that fails.", ""),
    ("On GitHub (CI)", "Runs on every pull request and every push to main: the tests, the build, the docs checks and one secret scan. "
     "About 10 minutes at most for a public repo, 4 for a private one. A draft pull request runs nothing.",
     "the required check that must be green before a merge.", ""),
]

RULES = [
    "Tests never touch the live server, the network, secrets or real settings. A fixture blocks the network and moves every store "
    "to a temporary folder before any test runs, and fails loudly if it cannot.",
    "Test data is small, invented and checked in beside the test. Never a copy of a live database.",
    "A key or token a test needs is generated when the test runs, never written into the code.",
    "Every clock the code reads is pinned; no test compares a fixed date with today.",
    "A bug fix comes with a test that was seen failing on the unfixed code first, and the pull request says so.",
    "A check that cannot run fails. Nothing is skipped silently, and tool versions are pinned.",
    "A command that writes refuses the production data unless it is told so explicitly.",
]

BLOCKS = [
    "Merge: any failing CI check, a secret found, a check that was skipped, an app change with no docs change and no "
    "\"Docs: none\" note, or a change to the gate without your recorded yes.",
    "Public repos: private names found in a commit or a pull request.",
    "Release: a fresh install from the release into an empty data folder, walked through the first-run steps. "
    "A step that needs a hand-made file or setting blocks the release.",
    "Changing the gate itself needs your yes, recorded in the merge commit.",
]


def page():
    return (T.hero(TITLE, "Every app has the same gate in three tiers, and the same rules for its tests. "
                   "A change lands only when the gate is green.", BACK)
            + T.section("The gate, in three tiers", T.steps(TIERS))
            + T.section("Kinds of tests", T.bullets(KINDS))
            + T.section("Rules for every test", T.bullets(RULES))
            + T.section("What blocks a merge or a release", T.bullets(BLOCKS)
                        + '<p style="font-size:16px;line-height:24px">The stations that run the gate: '
                        '<a class="qc-link" href="#s16">Pull request and gate</a>, <a class="qc-link" href="#s17">Deploy to test</a>.</p>'
                        '<div class="h-start"><a class="qc-btn primary" href="#">The q-circle standard</a>'
                        '<a class="qc-btn" href="#">Run your app</a></div>'))


LINKS = [('<a class="qc-link" href="#">← The q-circle standard</a>', '<a class="qc-link" href="standard.html">← The q-circle standard</a>'),
         ('<a class="qc-btn primary" href="#">The q-circle standard</a>', '<a class="qc-btn primary" href="standard.html">The q-circle standard</a>'),
         ('<a class="qc-btn" href="#">Run your app</a>', '<a class="qc-btn" href="run.html">Run your app</a>'),
         ('href="#s16"', 'href="loop.html#s16"'), ('href="#s17"', 'href="loop.html#s17"')]

if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
