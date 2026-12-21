"""Logo round 2 (design builder step 4): small mark, clear space, app icons, favicon, splash.

python3 icons.py <out> [chromium-executable]
  writes <out>/app-icon/<cand>/ (icon PNGs 120-1024, maskable 192/512, favicon.svg/16/32, splash light/dark, manifest.json)
  and review frames <out>/R-<sheet>-<width>.html (shoot them with shoot.py).
Candidates: I1 paper ground, I2 ink ground. Both carry the mark from logo.py (ink or white ring, clay pencil leg).
"""
import json, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import directions as d  # noqa: E402
from logo import ORANGE, glyph, page as lpage  # noqa: E402

INK, PAPER, WHITE = d.T["ink"], d.T["paper"], "#FFFFFF"
O = ORANGE["clay"]
CAND = {"I1": ("Paper ground", PAPER, INK), "I2": ("Ink ground", INK, WHITE)}
SIZES = [120, 152, 167, 180, 192, 512, 1024]
MASK = [192, 512]


def svg(ground, frame, scale=1.0, small=False, size=None, mask_guide=False):
    """Square icon: ground fill, mark scaled about the centre (1.0 = the mark's own 96 box)."""
    t = 48 - 48 * scale
    sz = f' width="{size}" height="{size}"' if size else ""
    g = f'<rect width="96" height="96" fill="{ground}"/>' if ground else ""
    guide = ('<circle cx="48" cy="48" r="38.4" fill="none" stroke="#2B3FB5" stroke-width="0.6" stroke-dasharray="2 2"/>'
             if mask_guide else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"{sz} role="img" aria-label="q-circle">'
            f'<title>q-circle</title>{g}<g transform="translate({t:.2f} {t:.2f}) scale({scale})">{glyph(frame, O, small)}</g>{guide}</svg>')


def splash(ground, frame, ink):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1290 2796" role="img" aria-label="q-circle">'
            f'<rect width="1290" height="2796" fill="{ground}"/>'
            f'<g transform="translate(453 1100) scale(4)">{glyph(frame, O)}</g>'
            f'<text x="645" y="1600" text-anchor="middle" font-family="Radio Canada Big, sans-serif" font-weight="700" font-size="96" fill="{ink}">q-circle</text></svg>')


def render(svgs, out, exe=None):
    """svgs: list of (svg_text, w, h, png_path). Playwright Chromium, scale 1, page loaded from <out> so fonts/ resolves."""
    from playwright.sync_api import sync_playwright
    tmp = out / "_render.html"
    font = "@font-face{font-family:'Radio Canada Big';src:url('fonts/radio-canada-big-latin-wght-normal.woff2');font-weight:400 700}"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        for text, w, h, path in svgs:
            tmp.write_text(f"<!DOCTYPE html><style>{font}html,body{{margin:0}}svg{{display:block;width:{w}px;height:{h}px}}</style>{text}")
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg.goto(tmp.as_uri())
            pg.evaluate("document.fonts.load(\"700 96px 'Radio Canada Big'\")")
            pg.screenshot(path=str(path), omit_background=True)
            pg.close()
        b.close()
    tmp.unlink()


CSS = """
.sheet{padding:24px 16px}.sheet h2{font-size:22px;margin:28px 0 8px}.sheet p{max-width:680px;margin:0 0 12px}
.row{display:flex;gap:20px;align-items:flex-end;flex-wrap:wrap}.row figure{margin:0;text-align:center;font-size:13px;color:var(--muted)}
.row img{display:block;margin:0 auto 4px}
.cmp{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.cmp>div{border:3px solid var(--ink);padding:16px;background:var(--surface)}
.home{display:flex;gap:18px;padding:20px;background:#6B7280;flex-wrap:wrap}.home figure{margin:0;color:#fff;font-size:12px;text-align:center}
.home img{width:60px;height:60px;border-radius:14px;display:block;margin-bottom:4px}
.tab{display:inline-flex;align-items:center;gap:8px;border:2px solid var(--ink);border-bottom:0;padding:6px 12px;background:var(--surface);font-size:13px}
.cs{position:relative;display:inline-block;padding:24px;background:repeating-linear-gradient(45deg,#E2DCCD 0 6px,transparent 6px 12px);border:1px dashed var(--field)}
.cs .lk{display:flex;align-items:center;gap:10px;background:var(--paper);font:700 28px var(--fd)}
.mis{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}.mis figure{margin:0;font-size:13px;text-align:center}
.mis .b{height:96px;display:flex;align-items:center;justify-content:center;border:2px solid var(--ink)}
.splash{display:flex;gap:16px;flex-wrap:wrap}.splash img{width:160px;border:2px solid var(--ink)}
@media (max-width:600px){.cmp{grid-template-columns:1fr}.mis{grid-template-columns:repeat(2,1fr)}}
"""


def top():
    return (f'<header class="top"><div class="wm" style="display:flex;align-items:center;gap:10px">'
            f'{svg(None, INK, size=36)}q-circle</div><nav>{d.nav("loop")}</nav></header>')


def sheet_mark(w):
    small = "".join(f'<figure>{svg(None, INK, 1.0, small=s < 24, size=s)}<br>{s}{" small" if s < 24 else ""}</figure>' for s in (16, 20, 24, 32, 48))
    full16 = f'<figure>{svg(None, INK, size=16)}<br>16 full mark</figure>'
    lock = f'<div class="cs"><div class="lk">{svg(None, INK, size=48)}q-circle</div></div>'
    bad = [("Recoloured leg", svg(None, INK, size=56).replace(O, "#2B3FB5"), ""),
           ("On field blue", svg(None, WHITE, size=56), "background:#2B3FB5"),
           ("Stretched", svg(None, INK, size=56).replace('width="56" height="56"', 'width="84" height="44" preserveAspectRatio="none"'), ""),
           ("Shadow", svg(None, INK, size=56), "filter:drop-shadow(5px 5px 0 #111)"),
           ("Tilted", svg(None, INK, size=56), "transform:rotate(-12deg)")]
    mis = "".join(f'<figure><div class="b"><span style="{st};display:inline-flex">{s}</span></div>✕ {n}</figure>' for n, s, st in bad)
    body = (top() + '<div class="sheet">'
            '<h2>Small sizes</h2><p>Below 24 px the handle and the hinge pin drop out and the strokes get heavier, so the ring and its pencil leg still read. From 24 px on, the full mark.</p>'
            f'<div class="row">{full16}{small}</div>'
            '<h2>Clear space and minimum size</h2><p>Clear space: a quarter of the mark\'s width on every side (the hatched area). Minimum size: 16 px with the small mark, 24 px with the full mark. The wordmark sits a quarter mark-width from the mark, centred on it.</p>'
            f'{lock}'
            f'<h2>Never</h2><div class="mis">{mis}</div></div>')
    return body, CSS


def sheet_icon(w, rel):
    cmp = ""
    for cid, (name, ground, frame) in CAND.items():
        sizes = "".join(f'<figure><img src="{rel}/{cid}/icon-{s}.png" width="{min(s, 96)}" alt="{name} {s}"><br>{s}</figure>' for s in (120, 180, 512))
        cmp += (f'<div><h2 style="margin-top:0">{cid} · {name}</h2><div class="row">{sizes}'
                f'<figure><img src="{rel}/{cid}/maskable-guide.png" width="96" alt="{name} maskable"><br>maskable, safe zone</figure></div>'
                f'<h2>Favicon</h2><div class="row"><span class="tab"><img src="{rel}/{cid}/favicon-16.png" width="16" height="16" alt="">q-circle</span>'
                f'<figure><img src="{rel}/{cid}/favicon-32.png" width="32" alt=""><br>32</figure></div></div>')
    home = "".join(f'<figure><img src="{rel}/{cid}/icon-180.png" alt="{n}">{cid}</figure>' for cid, (n, _, _) in CAND.items())
    home += '<figure><img src="avatar.png" alt="bot avatar">bot</figure>'
    spl = "".join(f'<figure style="margin:0"><img src="{rel}/{cid}/splash-{t}.png" alt="{cid} splash {t}"><figcaption>{t}</figcaption></figure>'
                  for cid in ["I1"] for t in ("light", "dark"))
    body = (top() + '<div class="sheet"><h2>App icon: two grounds</h2><p>Both carry the approved mark. I1 keeps the paper of the site; I2 is the white-frame variant on ink, so it stands out on a home screen.</p>'
            f'<div class="cmp">{cmp}</div><h2>On a home screen</h2><div class="home">{home}</div>'
            f'<h2>Splash (light and dark)</h2><div class="splash">{spl}</div></div>')
    return body, CSS


def build_assets(out, exe=None):
    jobs = []
    for cid, (name, ground, frame) in CAND.items():
        dd = out / "app-icon" / cid
        dd.mkdir(parents=True, exist_ok=True)
        for s in SIZES:
            jobs.append((svg(ground, frame, 0.74), s, s, dd / f"icon-{s}.png"))
        for s in MASK:
            jobs.append((svg(ground, frame, 0.6), s, s, dd / f"maskable-{s}.png"))
        jobs.append((svg(ground, frame, 0.6, mask_guide=True), 384, 384, dd / "maskable-guide.png"))
        for s in (16, 32):
            jobs.append((svg(ground, frame, 0.96 if s < 24 else 0.9, small=s < 24), s, s, dd / f"favicon-{s}.png"))
        (dd / "favicon.svg").write_text(svg(ground, frame, 0.96, small=True) + "\n")
        jobs.append((splash(PAPER, INK, INK), 1290, 2796, dd / "splash-light.png"))
        jobs.append((splash(INK, WHITE, WHITE), 1290, 2796, dd / "splash-dark.png"))
        icons = [{"src": f"icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any"} for s in (192, 512)]
        icons += [{"src": f"maskable-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "maskable"} for s in MASK]
        (dd / "manifest.json").write_text(json.dumps({"name": "q-circle", "short_name": "q-circle", "theme_color": ground,
                                                      "background_color": ground, "icons": icons}, indent=2) + "\n")
    render(jobs, out, exe)


def main(out, exe=None):
    out = pathlib.Path(out)
    (out / "fonts").mkdir(parents=True, exist_ok=True)
    for f in d.FONT_FILES:
        shutil.copy(d.FONTS / f, out / "fonts" / f)
    build_assets(out, exe)
    for w in d.WIDTHS:
        b, c = sheet_mark(w)
        (out / f"R-mark-{w}.html").write_text(lpage(b, c, w))
        b, c = sheet_icon(w, "app-icon")
        (out / f"R-icon-{w}.html").write_text(lpage(b, c, w))


if __name__ == "__main__":
    main(*sys.argv[1:])
