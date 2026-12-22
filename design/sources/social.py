"""The repo's social preview: the picture GitHub shows when someone shares a link to the repo.

python3 social.py <design>   writes <design>/social/preview.html, a 1280x640 page on the token files.
python3 social.py <design> --png   also takes the picture with Chrome (needs playwright): <design>/social/preview.png.
Upload it by hand: the repo's Settings > General > Social preview. GitHub has no API for it.
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import logo  # noqa: E402

ZONES = ["Discover", "Define", "Decide", "Plan", "Build", "Ship"]


def page():
    steps = "".join(f'<li{" class=you" if z == "Decide" else ""}>{z}</li>' for z in ZONES)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>q-circle: social preview</title>
<link rel="stylesheet" href="../tokens/tokens.css"><link rel="stylesheet" href="../tokens/q-circle-tokens.css">
<style>
@font-face{{font-family:"Radio Canada";src:url(../fonts/radio-canada-latin-wght-normal.woff2) format("woff2");font-weight:300 700}}
@font-face{{font-family:"Radio Canada Big";src:url(../fonts/radio-canada-big-latin-wght-normal.woff2) format("woff2");font-weight:400 700}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1280px;height:640px;background:var(--tw-bg);color:var(--tw-text);font-family:"Radio Canada",sans-serif;display:grid;grid-template:1fr 92px/38% 1fr;overflow:hidden}}
.mark{{background:var(--qc-zone-bg);display:grid;place-items:center}}
.say{{padding:0 56px;display:flex;flex-direction:column;justify-content:center}}
h1,.claim,li{{font-family:"Radio Canada Big",sans-serif;font-weight:700}}
h1{{font-size:56px;line-height:1}}
.claim{{font-size:92px;line-height:.98;letter-spacing:-.02em;margin:26px 0 28px}}
.line{{font-size:32px;line-height:1.3;font-weight:600;color:var(--tw-text-2)}}
ol{{grid-column:1/-1;display:grid;grid-template-columns:repeat(6,1fr);list-style:none;border-top:4px solid var(--tw-divider-strong)}}
li{{font-size:30px;display:grid;place-items:center;border-left:4px solid var(--tw-divider-strong);background:var(--tw-surface)}}
li:first-child{{border-left:0}}.you{{background:var(--qc-role-you)}}
</style></head><body>
<div class="mark">{logo.mark(logo.WHITE, logo.O, size=360)}</div>
<div class="say"><h1>q-circle</h1><p class="claim">Ideas in.<br>Apps out.</p>
<p class="line">An agentic software factory built only from your coding agent's own tools.</p></div>
<ol>{steps}</ol>
</body></html>
"""


def main(args):
    out = pathlib.Path(args[0]).resolve() / "social"
    out.mkdir(exist_ok=True)
    (out / "preview.html").write_text(page())
    if "--png" in args:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            g = b.new_page(viewport={"width": 1280, "height": 640}, color_scheme="light")
            g.goto((out / "preview.html").as_uri())
            g.evaluate("document.fonts.ready")
            g.screenshot(path=str(out / "preview.png"))
            b.close()


if __name__ == "__main__":
    main(sys.argv[1:])
