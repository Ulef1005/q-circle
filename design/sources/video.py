"""The story as a short silent video: site/story.mp4, from the steps in story.py.

python3 design/sources/video.py [chrome-binary]   needs Playwright, Pillow and ffmpeg; run it again when STEPS or SHORT change
Each problem is two cards: the problem, then the piece that fixed it, with the toolkit filling up below. All words are on the
cards, and the story page has the full text, so nothing depends on sound. Not part of the frame check (it compares text files).
"""
import pathlib, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import screens as S  # noqa: E402
import story  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[2]
e = S.e
SHORT = [  # one line per problem, one per fix, in the order of story.STEPS
    ("New chat, and the agent has never heard of you.", "Pages in git that it reads first and keeps itself."),
    ("Two pages merged. Half of one is gone.", "Before anything goes, it stops and asks."),
    ("Dead links, and three pages that disagree.", "Written rules, checked before every commit."),
    ("Every repo has its own idea of done.", "One template, one gate, the same stages."),
    ("Four sessions push at once.", "One guardian owns the rules."),
    ("You clear the chat, and the work is forgotten.", "Every stop writes what the next start reads."),
    ("All green. The app does not start.", "Test first. Production only with your yes."),
    ("A half-written file, and a night job trips over it.", "One worktree per session."),
    ("Your apps look like a flea market.", "One design, approved by you before anything is built."),
    ("“Who is this for?” You answered that last week.", "Decided once, looked up after that."),
    ("It reviews its own code and finds it excellent.", "One model writes, another family reviews."),
    ("The limit hits in the middle of the work.", "The next model takes over, or the session asks you."),
    ("“Make it better”, says the issue.", "Ideas become issues with a check for done."),
    ("One private wiki, one user.", "Written down, so it runs for anyone."),
]
if len(SHORT) != len(story.STEPS):
    raise SystemExit(f"video: {len(SHORT)} short lines for {len(story.STEPS)} steps")

CSS = """
*{box-sizing:border-box}body{margin:0;width:1280px;height:720px;background:var(--tw-bg);color:var(--tw-text);font-family:var(--tw-font);display:flex;flex-direction:column}
.c{flex:1;display:flex;flex-direction:column;justify-content:center;padding:0 80px}
.k{font:700 26px var(--tw-font-alt);margin-bottom:18px}h1{font:700 76px/84px var(--tw-font-alt);margin:0 0 22px;text-wrap:balance}
p{font-size:34px;line-height:46px;margin:0;max-width:30em}.fix{background:var(--tw-accent);color:var(--tw-on-accent)}
.t{display:flex;height:64px;border-top:4px solid var(--tw-divider-strong);background:var(--tw-surface)}.t i{flex:1;border-right:2px solid var(--tw-divider-strong)}
.t i:last-child{border:0}.t i.on{background:var(--tw-success)}.t i.now{background:var(--tw-accent)}img{width:150px;margin-bottom:24px}
"""


def card(kick, head, line, done, fix=False, logo=False):
    cells = "".join(f'<i class="{"now" if fix and i == done - 1 else "on" if i < done else ""}"></i>' for i in range(len(SHORT)))
    d = (REPO / "design").as_uri()
    return (f'<!DOCTYPE html><html class="tw-light"><head><meta charset="utf-8"><link rel="stylesheet" href="{d}/tokens/tokens.css">'
            f'<link rel="stylesheet" href="{d}/tokens/q-circle-tokens.css"><style>{CSS}</style></head><body><div class="c{" fix" if fix else ""}">'
            + (f'<img src="{d}/logo/mark-on-light.svg" alt="">' if logo else "") + f'<div class="k">{e(kick)}</div><h1>{e(head)}</h1><p>{e(line)}</p></div>'
            f'<div class="t">{cells}</div></body></html>')


def cards():
    n = len(SHORT)
    yield 3.0, card("How it came about", "Fourteen problems, fourteen fixes", "Building with AI agents goes well for about a day.", 0, logo=True)
    for i, ((title, _, _, piece), (bad, good)) in enumerate(zip(story.STEPS, SHORT), 1):
        yield 2.8, card(f"Problem {i} of {n}", title, bad, i - 1)
        yield 2.6, card("What you add", piece, good, i, fix=True)
    yield 4.5, card("Ideas in. Apps out.", "q-circle", "Problem 15 is already out there. Read the story, and share yours.", n, logo=True)


def main(chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        tmp = pathlib.Path(tmp)
        page = p.chromium.launch(executable_path=chrome).new_page(viewport={"width": 1280, "height": 720})
        lines = []
        for i, (sec, html) in enumerate(cards()):
            (tmp / "c.html").write_text(html)
            page.goto((tmp / "c.html").as_uri())
            page.evaluate("document.fonts.ready")
            if page.evaluate("Math.max(...[...document.querySelectorAll('h1,p')].map(x=>x.getBoundingClientRect().right))") > 1240:
                raise SystemExit(f"video: card {i} is too wide")
            page.screenshot(path=tmp / f"{i:02d}.png")
            lines += [f"file '{i:02d}.png'", f"duration {sec}"]
        lines.append(f"file '{i:02d}.png'")   # ffmpeg drops the last duration without this
        (tmp / "list.txt").write_text("\n".join(lines))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(tmp / "list.txt"), "-vf", "fps=12,format=yuv420p",
                        "-c:v", "libx264", "-crf", "24", "-movflags", "+faststart", str(REPO / "site/story.mp4")], check=True)
    print("wrote site/story.mp4")


if __name__ == "__main__":
    main(*sys.argv[1:2])
