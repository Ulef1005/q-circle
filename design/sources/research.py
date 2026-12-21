"""Research and personas page (website): what marketing and product research before the personas, and how personas
and use cases turn into milestones and issues.

python3 research.py <out> <design-dir>
  <out> = <design>/screens: writes 18-research/<theme>.html and <theme>-1280.html plus research.css, and site/research.html;
  else a flat scratch build: S-researchpage-<theme>-<w>.html beside copies of tokens/, fonts/, components/ and screens/.
Facts from the q-circle standard (idea and spec, planning, marketing) and the marketing and product roles, written for "you".
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import textpage as T  # noqa: E402

NAME, FRAME, TITLE = "research", "18-research", "Research and personas"
TAB = "loop"   # a subpage of the loop: its tab is marked current
CSS = ""

STEPS = [
    ("You set goal, measure and scope",
     "Before any research, you write down what the app is for, how you will know it works, and what it will not do. "
     "Until you set them, each reads \"Not set yet\".",
     "goal, measure and scope on the app's product page, your words in the decision log.",
     "you set all three."),
    ("Marketing researches the competitors",
     "Which tools already do this job: hosted or self-hosted, price, strengths, where your app would win and where it would lose. "
     "Then the table stakes every tool has, and the openings where the field is weak.",
     "the competitive document, with every page it read, the date, and what it looked for but could not read.", ""),
    ("Marketing researches the audience",
     "Who the app is for and who it is not for, and what they are trying to get done, written as job stories: "
     "\"When …, I want to …, so I can …\", each with the people and sources behind it.",
     "the audience document: segments, job stories, jobs the app will not take on and why.", ""),
    ("Marketing looks at the channels",
     "Where these people already talk: listings, communities, sites. It reads each channel's rules first and notes which pain "
     "a post there would lead with.",
     "the channels document and a first positioning, with a list of what it did not research.", ""),
    ("Product finds the gaps",
     "Product reads the competitive document and adds one section of its own: the gaps in the field and the jobs nobody does well. "
     "It then writes its discovery notes: an opportunity tree, scans of the tools' issue trackers, the top gaps.",
     "a Gaps and jobs section in the competitive document, and the discovery document.", ""),
    ("Product writes the personas",
     "One to three personas, each built from the job stories and the evidence. A persona without evidence is marked as an assumption.",
     "the personas document.",
     "you approve each persona."),
    ("Product proposes milestones",
     "Product groups the use cases into milestones, each with a goal, the personas it serves, why it sits at that position, "
     "and what it leaves out.",
     "milestones on GitHub, each opening with its goal, personas and use cases.",
     "you decide which milestones exist and in what order."),
]

PERSONA = [
    "A role name, never a personal name, and one line on their situation.",
    "The job they hire the app for.",
    "Their use cases: each one is either a use case of a milestone or an open idea.",
    "Evidence for each: an outside request, a forum thread, a real user, or your own use. With none, it is marked as an assumption.",
]

RULES = [
    "Every claim names its source. Evidence is tagged as seen, as a search snippet, or as an estimate; no invented volumes or prices.",
    "A job counts once three people from two sources show it. Below that it is a weak signal and is written down as one.",
    "Only features that have shipped are ever claimed in public.",
    "Go deeper, not broader: a new persona comes only once the existing ones are served.",
    "Marketing and product advise and draft. You approve personas, decide milestones, and post anything public.",
    "No personal data in any of these documents: they may become public with the app.",
]

LATER = [
    "Use cases stay described, not designed, until their milestone is planned for building.",
    "At build time each use case is sliced into issues. The issue template is a job story with who it is for and how they do it today.",
    "Bugs and work done on request need no persona.",
    "If building shows a use case was wrong, the builder stops and product decides: slice it again, cut scope, or move the issue.",
]


def page():
    return (T.hero(TITLE, "Before anyone builds, marketing and product find out who the app is for and what they need. "
                   "The personas and their use cases are what every milestone and every issue is measured against.")
            + T.section("The steps", T.steps(STEPS), "p-steps")
            + T.section("What a persona holds", "<p>One to three per app, in the personas document.</p>" + T.bullets(PERSONA))
            + T.section("Rules for the research", T.bullets(RULES))
            + T.section("From persona to issue", T.bullets(LATER)
                        + '<p style="font-size:16px;line-height:24px">The stations that use this: '
                        '<a class="qc-link" href="#s2">Competitive research</a>, <a class="qc-link" href="#s3">Personas with use cases</a>, '
                        '<a class="qc-link" href="#s6">Milestone definition</a>.</p>'
                        '<div class="h-start"><a class="qc-btn primary" href="#">See the loop</a>'
                        '<a class="qc-btn" href="#">How design works</a></div>'))


LINKS = [('<a class="qc-link" href="#">← The loop</a>', '<a class="qc-link" href="loop.html">← The loop</a>'),
         ('<a class="qc-btn primary" href="#">See the loop</a>', '<a class="qc-btn primary" href="loop.html">See the loop</a>'),
         ('<a class="qc-btn" href="#">How design works</a>', '<a class="qc-btn" href="design.html">How design works</a>'),
         ('href="#s2"', 'href="loop.html#s2"'), ('href="#s3"', 'href="loop.html#s3"'), ('href="#s6"', 'href="loop.html#s6"')]

if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
