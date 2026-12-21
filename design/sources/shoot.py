"""Shoot every frame in <dir> to PNG: python3 shoot.py <dir> [chromium-executable]
Viewport from each frame's frame-size meta, deviceScaleFactor 2, light scheme, fonts loaded per face, full page."""
import pathlib, re, sys
from playwright.sync_api import sync_playwright

FACES = ["700 16px 'Radio Canada Big'", "400 16px 'Radio Canada Big'", "400 16px 'Radio Canada'",
         "600 16px 'Radio Canada'", "500 16px 'Radio Canada'"]


def main(d, exe=None):
    d = pathlib.Path(d).resolve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        for f in sorted(d.glob("*.html")):
            m = re.search(r'name="frame-size" content="(\d+) (\d+)"', f.read_text())
            if not m:   # a round's review page (index.html) is not a frame
                continue
            W, H = map(int, m.groups())
            ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2, color_scheme="light")
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f.as_uri())
            pg.evaluate("Promise.all(%s.map(f=>document.fonts.load(f)))" % FACES)
            pg.evaluate("document.fonts.ready")
            over = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            pg.screenshot(path=str(f.with_suffix(".png")), full_page=True)
            print(f.name, "overflow-x" if over > 0 else "ok", errs or "")
            ctx.close()
        b.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
