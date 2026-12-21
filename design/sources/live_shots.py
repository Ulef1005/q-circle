"""Shots of the live (animated or scroll-driven) pages for a review round, beside the still frames.

python3 live_shots.py <frames-dir> [chromium]
  anim-<w>-<s>.png: the homepage lanes at 0, 4 and 9 s; walk-<theme>-<w>-s<n>.png: the loop page scrolled to station n;
  story-light-<w>-p<n>.png: the story page scrolled to problem n.
  home-top.png and home-lower.png: crops of the shot homepage (run shoot.py first). Fails on any page error. Same renderer as shoot.py (Playwright Chromium, scale 2).
"""
import pathlib, sys
from playwright.sync_api import sync_playwright

d = pathlib.Path(sys.argv[1]).resolve()
FONTS = "Promise.all([...document.fonts].map(f => f.load())).then(() => document.fonts.ready)"
exe = sys.argv[2] if len(sys.argv) > 2 else None
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
    for w, h in ((1280, 900), (390, 844)):
        pg = b.new_page(viewport={"width": w, "height": 900}, device_scale_factor=2)
        pg.on("pageerror", lambda x: errs.append(str(x)))
        pg.goto((d / f"live-home-light-{w}.htm").as_uri())
        pg.evaluate(FONTS)
        for t, wait in ((0, 0), (4, 4000), (9, 5000)):
            pg.wait_for_timeout(wait)
            pg.locator(".lanes").screenshot(path=f"{d}/anim-{w}-{t}.png")
        for th in ("light", "dark"):
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce")
            pg.on("pageerror", lambda x: errs.append(str(x)))
            pg.goto((d / f"live-walk-{th}-{w}.htm").as_uri())
            pg.evaluate(FONTS)
            pg.wait_for_timeout(300)
            for n in ((1, 8, 9, 19) if th == "light" else (10,)):
                pg.evaluate(f"document.getElementById('s{n}').scrollIntoView({{block:'center'}})")
                pg.wait_for_timeout(400)
                pg.screenshot(path=f"{d}/walk-{th}-{w}-s{n}.png")
        story = d / f"live-story-light-{w}.htm"
        if story.exists():   # the story page scrolled to problems 1, 7 and 14
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce")
            pg.on("pageerror", lambda x: errs.append(str(x)))
            pg.goto(story.as_uri())
            pg.evaluate(FONTS)
            pg.wait_for_timeout(300)
            for n in (1, 7, 14):
                pg.evaluate(f"document.getElementById('p{n}').scrollIntoView({{block:'center'}})")
                pg.wait_for_timeout(400)
                pg.screenshot(path=f"{d}/story-light-{w}-p{n}.png")
    b.close()
if errs:
    sys.exit("page errors: " + "; ".join(errs))
try:  # crops of the still homepage for the round page (home-top.png, home-lower.png), when Pillow is there
    from PIL import Image
    im = Image.open(d / "S-home-light-1280.png")
    w_, h_ = im.size
    im.crop((0, 0, w_, h_ // 2)).save(d / "home-top.png")
    im.crop((0, int(h_ * 0.45), w_, h_)).save(d / "home-lower.png")
    im.crop((0, int(h_ * 0.42), w_, int(h_ * 0.62))).save(d / "S-home-light-1280-crop.png")   # the zone rows
except ImportError as x:
    print(f"homepage crops skipped, no Pillow: {x}")
