"""Roles (website): who owns what, how a role is asked, and how a decision of yours travels.

python3 rolespage.py <out> <design-dir>
  <out> = <design>/screens: writes 24-roles/<theme>.html and <theme>-1280.html plus roles.css, and site/roles.html;
  else a flat scratch build beside copies of tokens/, fonts/, components/ and screens/.
Facts from roles/*.md, the ask-role skill and CLAUDE.md § Who decides.
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import textpage as T  # noqa: E402

NAME, TAB, FRAME, TITLE = "roles", "basics", "24-roles", "Roles"
CSS = """
.r-list{border-top:var(--qc-stroke) solid var(--tw-divider-strong);margin:8px 0 14px}
.r-role{padding:14px 0;border-bottom:var(--qc-rule) solid var(--tw-divider-strong)}
.r-role h3{display:flex;align-items:center;gap:10px;font-size:18px;line-height:24px;margin:0 0 6px}
.r-role h3 i{width:16px;height:16px;flex:none}
.r-role p{margin:0 0 4px;font-size:16px;line-height:24px;max-width:66ch}
.r-role .not{color:var(--tw-text-2)}
"""
LINKS = []

ROLES = [   # (role colour, name, owns, limit, page in the repo)
    ("you", "You", "Decide what gets built, in what order, how it looks and what goes live.",
     "Nobody decides these for you. A guess or silence never counts as a yes.", ""),
    ("product", "Product", "What gets built next and why: personas, milestones, issues, labels. Checks afterwards whether a shipped change did its job.",
     "Does not decide which milestones exist. It proposes, you decide.", "roles/product.md"),
    ("marketing", "Marketing", "Who the app is for, what they use today, and what is said about it.",
     "Never posts anything. An app only you use can skip this role.", "roles/marketing.md"),
    ("architect", "Architect", "Guards the data model, checks an issue against the code that exists and cuts it into slices.",
     "Writes no code.", "roles/architect.md"),
    ("design", "Design", "Works from a one-page briefing: directions, then every new screen, then the app's own design skill.",
     "Draws nothing without a briefing and never writes app code.", "roles/design.md"),
    ("auto", "App session", "Builds the app: code, tests, review, merge, test deploy, and the note that closes the issue.",
     "Does not release to production without your yes.", "roles/app-session.md"),
    ("wiki-agent", "wiki-agent", "Guards the rules and the main branch, files your ideas, passes your decisions on, and fixes what would trip up more than one session.",
     "Belongs to no app and does not plan one.", "roles/wiki-agent.md"),
]

ASK = [
    ("Look it up", "The session searches the role's decision log. If you decided this before, it reports your answer and stops there.",
     "a decided question is not asked twice.", ""),
    ("Ask the role", "A read-only advisor starts with the role's page, what differs for this app, the log and the role's documents. "
     "It names the source of every claim and marks what is only its opinion.", "advice with sources. The advisor cannot change a file.", ""),
    ("Ask you", "If it needs a decision, you get the question with the role's recommendation first. If the session sees it differently, it says so.",
     "your answer.", "the decision is yours, whatever the role advised."),
    ("Write it down", "The question, the advice and your words, quoted, go to the top of the role's log.", "the next session finds it.", ""),
]

DECIDE = [
    "Who an idea is for, and its scope",
    "Which milestones exist, and which comes next",
    "Designs, approved in writing",
    "Every release to production",
    "Every deletion, and every change to the rules",
]

TWO = [
    ("Advisor", "One question, one answer. Say \"ask product whether we need an export\" in any session. The advisor has read tools only and is gone after its answer."),
    ("Own session", "A conversation of its own, such as reading-list-product. For when a role has steady work: planning a milestone, sorting many issues, a launch."),
]

TRAVEL = [
    ("You", "Decide", "In the wiki-agent's session, in your own words.", True),
    ("wiki-agent", "Quote", "Passes it on with your words and what they cover.", False),
    ("Session", "Act", "Treats the quoted words as yours and records them.", False),
]

OWN = [
    "A role is a text file with its purpose, its limits, its start prompt and the model it runs on. Change the text and the next start follows it.",
    "What differs for one app goes on a short page of its own, so the role stays the same everywhere else.",
    "When an agent wants to change a role page, it shows you the new wording first.",
]


def role(k, name, does, limit, page):
    link = f' <a class="qc-link" href="repo:{page}">Role page</a>' if page else ""
    return (f'<div class="r-role"><h3><i style="background:var(--qc-role-{k})"></i>{T.e(name)}</h3>'
            f'<p>{T.e(does)}</p><p class="not"><b>Limit:</b> {T.e(limit)}{link}</p></div>')


def page():
    return (T.hero(TITLE, "One agent that does everything agrees with itself. Here each role owns one subject, has a page that says so, "
                   "and has a limit. The decisions stay with you.", ("The basics", "site:basics.html"))
            + T.section("Who owns what", '<div class="r-list">' + "".join(role(*r) for r in ROLES) + "</div>")
            + T.section("What stays yours", T.text("Five things wait for you. Everything between them runs without asking.") + T.bullets(DECIDE)
                        + T.text("A yes counts when you gave it in words. It is recorded with those words and the date."))
            + T.section("Two ways a role works", T.rows(TWO)
                        + T.text("Start with advisors. A small app needs no role session at all: the app session asks when it needs advice."))
            + T.section("How a question is asked", T.steps(ASK))
            + T.section("How your decision travels", T.flow(TRAVEL)
                        + T.text("This works in one direction only. When a session says \"that was approved\", the wiki-agent asks you before it acts on it. "
                                 "A message between sessions is a request, never an approval."))
            + T.section("Make a role your own", T.bullets(OWN)
                        + T.links(("The loop", "loop.html"), ("How code lands", "landing.html"), primary=True)))


if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
