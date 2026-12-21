"""A session, start to stop (website): what a session is, what it reads, what stops it, and what it leaves behind.

python3 session.py <out> <design-dir>
  <out> = <design>/screens: writes 23-session/<theme>.html and <theme>-1280.html plus session.css, and site/session.html;
  else a flat scratch build beside copies of tokens/, fonts/, components/ and screens/.
Facts from CLAUDE.md § Sessions, the start-agent and stop-agent skills and the hooks in .claude/settings.json.
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import textpage as T  # noqa: E402

NAME, TAB, FRAME, TITLE = "session", "basics", "23-session", "A session, start to stop"
CSS = ""
LINKS = []

FLOW = [
    ("You", "Start it by name", "One Claude Code conversation in your q-circle folder. The name says what it may do.", True),
    ("Session", "Read", "The rules, its role, its last handoff, the current milestone. Then it prints a short brief.", False),
    ("Session", "Work", "In its own copy of the files, one issue after the other, without waiting to be told.", False),
    ("Session", "Stop", "Write the handoff, commit, push, and check that nothing is left behind.", False),
    ("You", "Clear", "Empty the conversation. The next start picks up from the handoff.", True),
]

KINDS = [
    ("wiki-agent", "The standing helper. It guards the rules, files your ideas and passes your decisions to the other sessions."),
    ("App session", "Builds one app, issue by issue. It has the app's name, such as reading-list."),
    ("Role session", "Works as one role on one app and writes only that role's files. Its name joins the two: reading-list-product."),
    ("Project session", "Works on something that has a plan but is not an app. It has the project's name."),
]

BRIEF = """## Reading list: building

Handoff:    written yesterday, 2 commits since
Milestone:  Notes (4 open, 6 closed)
Next:       #46 Rate a book out of five
Product:    moved #48 to the next milestone
Deviations: none that matter now"""

READS = [
    ("The rules", "CLAUDE.md, the whole file: what each page is for, who decides, what is never done without asking."),
    ("Its role", "The role's page and, for one app, a short page with what differs there."),
    ("Its handoff", "What the last session of that name left behind. A script shows its age and what changed since, because a handoff describes "
     "the moment it was written."),
    ("The milestone", "Read from GitHub, not from a page: the first one in the plan that still has open issues."),
]

GUARDS = [
    ("Rules first", "Before the first edit or commit, the session must have read the rules and run its start skill. Until then, writing is blocked."),
    ("Named files only", "A commit that takes everything that happens to be changed is blocked. So is a push that deletes a branch."),
    ("The bot writes", "Issues, labels and comments go to GitHub through your bot. A plain gh command that would write under your name is blocked."),
    ("No hidden failure", "A check whose result would get lost, for example because its output is cut, is blocked."),
    ("Long conversations", "Before Claude Code shortens a long conversation, the branch, the changed files and the unpushed commits are saved, and shown again afterwards."),
    ("Less waste", "A picture that is still in the conversation is not read twice, and a very long git output brings a hint for a shorter command."),
]

HANDOFF = [
    ("Summary", "What the session did, in two to four sentences."),
    ("Read first", "Only what the next session needs before it starts."),
    ("State", "Branches, pull requests and milestones, printed by a script and never typed from memory."),
    ("Open threads", "Unfinished work, and what was tried and did not work, so nobody tries it again."),
    ("Next steps", "The next tasks in order, with their issue numbers."),
    ("Do not touch", "What has to stay as it is, and why."),
]

WORK = [
    "Several sessions share one repo. Each works in a git worktree: its own folder, its own branch. None edits another's files.",
    "A change to the q-circle repo reaches main through a script that checks the session touched only its own files.",
    "A change to an app reaches main by pull request.",
    "Work outside its files goes to the wiki-agent as a message: what is needed, why, the evidence, and whether it blocks.",
    "A question to you comes alone, with options and a recommendation. Decided questions are looked up, not asked again.",
]


def page():
    return (T.hero(TITLE, "Agents forget everything between conversations. So every session starts by reading, works in its own copy of the files, "
                   "and stops by writing down what the next one needs.", ("The basics", "site:basics.html"))
            + T.section("The cycle", T.flow(FLOW)
                        + T.text("Every session runs the same cycle, whatever its role. This is what you type:")
                        + T.code("claude -n reading-list", "/start-agent reading-list", "# ... it works, and asks you when a decision is yours ...",
                                 "/stop-agent", "/clear"))
            + T.section("Four kinds of session", T.text("The name decides what a session reads and which files it may change.") + T.rows(KINDS))
            + T.section("Start: read before you write", T.text("The start skill reads four things, in this order.")
                        + T.rows(READS) + T.text("Then it prints a brief like this one and begins with the next step.") + T.code(*BRIEF.split("\n")))
            + T.section("Work: a folder of its own", T.bullets(WORK) + T.links(("How code lands", "landing.html")))
            + T.section("What holds it to the rules", T.text("Rules in a text can be missed. The important ones are also hooks: small scripts that Claude Code runs "
                                                              "before or after a step, and that can stop it.")
                        + T.rows(GUARDS)
                        + T.text("The guards catch mistakes. They do not stop someone who wants to get around them.")
                        + T.links(("The hooks in the repo", "repo:.claude/settings.json")))
            + T.section("Stop: write it down", T.text("What is not in the handoff, a page or an issue is gone after a clear. The handoff has six parts.")
                        + T.rows(HANDOFF)
                        + T.text("There is one handoff per name, and each stop writes over the last; git keeps the older ones. At the end a script looks through "
                                 "your repos for uncommitted files, unpushed commits and forgotten worktrees. The session settles what is its own, or tells you why it stays."))
            + T.section("When to clear", T.text("When a task is done, or the conversation runs long. Always stop first. When the context is nearly full, "
                                                 "the handoff is the first thing written.")
                        + T.links(("Roles", "roles.html"), ("Get started", "start.html"), primary=True)))


if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
