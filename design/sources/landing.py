"""How code lands (website): from a sliced issue to main and production, with the draft and the review chain.

python3 landing.py <out> <design-dir>
  <out> = <design>/screens: writes 25-landing/<theme>.html and <theme>-1280.html plus landing.css, and site/landing.html;
  else a flat scratch build beside copies of tokens/, fonts/, components/ and screens/.
Facts from standard/coding-delegation.md, scripts/model-chains.toml, gh-bot.py, red-check.py and bar-check.py.
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import textpage as T  # noqa: E402

NAME, TAB, FRAME, TITLE = "landing", "loop", "25-landing", "How code lands"
CSS = ""
LINKS = []

FLOW = [
    ("Session", "Take a slice", "With its done check, in a worktree of its own.", False),
    ("Coder", "Draft and test", "A model drafts, and the tests run on the draft.", False),
    ("Reviewer", "Review", "Another model reads the change and may not touch it.", False),
    ("Session", "Check and fix", "Every finding is held against the code.", False),
    ("Bot", "Merge", "Only on a green check, with the review on record.", False),
    ("You", "Say yes to prod", "After you have seen it on test.", True),
]

DRAFT = [
    "The session writes the code itself, or writes a brief for the coder: the change, the lines that matter, the test command and what done means.",
    "The coder is a subagent on a small model that never writes code by hand. It gets the code from a list of models in a fixed order.",
    "The first usable draft wins. One that fails its test goes back with the error.",
    "The draft comes as a patch. The coder applies it and runs the tests and the repo's check.",
    "After two failures with different causes the coder stops and reports, instead of trying a third guess.",
]

REVIEW = [
    ("Read-only", "The reviewer can read the change and the code around it, and change nothing."),
    ("Another family", "A model from the family that wrote the code is skipped, because it tends to share the author's blind spots. With one provider only, the session asks you."),
    ("Knows the goal", "It gets the issue's text along with the change, and reports where the two differ."),
    ("Findings are claims", "The session checks each one: real and fixed with a test, real but meant that way, or wrong. It never passes on the raw list."),
    ("Rounds that end", "A second round gets the earlier findings and what was done about each. After four rounds, or two that only argue about design, it stops."),
]

SMALL = [
    "It takes about ten steps or fewer.",
    "It touches no login, no security and no personal data.",
    "It touches no production data, no database schema and no migration.",
    "It touches no check, hook, permission, CI file or model list.",
]

GREEN = [
    ("The repo's check", "One script per repo, the same on your computer and on GitHub."),
    ("Review on record", "The bot refuses to merge a code change whose description does not say who drafted it and how it was reviewed."),
    ("Tests that can fail", "A script takes the change away and runs only the new tests: each must fail without it."),
    ("The bar stays up", "A deleted test, a skipped one or a changed limit must be named, with the reason, in the commit."),
    ("The gate guards itself", "A change to the check needs your yes, quoted in the commit."),
]


def page():
    return (T.hero(TITLE, "Whoever writes the code does not get to approve it. A change passes a second model, the repo's own check, "
                   "and a test run you can look at before it goes live.", ("The loop", "site:loop.html"))
            + T.section("The way to production", T.flow(FLOW)
                        + T.text("The first five steps run without you. The last one is yours, unless you gave an app a standing permission in writing."))
            + T.section("Writing it", T.bullets(DRAFT))
            + T.section("Reviewing it", T.rows(REVIEW))
            + T.section("Small changes go faster", T.text("A second model for a typo costs more than it finds. A change is small when all four are true:")
                        + T.bullets(SMALL)
                        + T.text("Then the session reviews it itself: the whole change read again, a look at the edge cases, the tests. The commit says so."))
            + T.section("What green means", T.text("Nothing merges on a red check. These make the green one worth something.") + T.rows(GREEN)
                        + T.text("The two scripts that watch the tests are in the repo. You add them to an app's check when you want them."))
            + T.section("Which model does what", T.text("One file lists the models and their order, for drafting and for review. Change a line there and the next call uses it. "
                                                         "When a model fails or is out of quota, the next in the list takes over. When the list is used up, the session asks you. "
                                                         "It never picks a model that is not on it.")
                        + T.links(("model-chains.toml", "repo:scripts/model-chains.toml"), ("The rule in full", "repo:standard/coding-delegation.md")))
            + T.section("Test, then prod", T.text("Every app runs twice. A merged change goes to test. You look at it there, and the same commit goes to production on your yes. "
                                                   "The way back is written down and tried before the first release.")
                        + T.links(("Testing", "testing.html"), ("Run your app", "run.html"), primary=True)))


if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
