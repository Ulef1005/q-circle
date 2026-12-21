"""Round page for logo round 2: python3 icons_review.py <frames-dir> -> <frames-dir>/index.html"""
import html, pathlib, sys
e = html.escape
out = pathlib.Path(sys.argv[1])
ITEMS = [
 ("Small mark (16-23 px)", "proposed", "No corner dots, heavier strokes, fills its box.", "Say pass (the X reads at 16) · Unify pass · Check pass · Simplify pass."),
 ("Clear space and minimum size", "proposed", "Clear space a quarter of the mark's width; minimum 16 px small mark, 24 px full mark; wordmark a quarter mark-width away, centred.", "Check pass · Structure pass (one lockup)."),
 ("Never", "proposed", "Recoloured X, on field blue, stretched, shadow, tilted.", "Check pass · Simplify pass."),
 ("App icon I1 or I2", "your call", "I1 paper ground; I2 ink ground with the white frame. Icons 120-1024, maskable 192/512 inside the safe zone, favicon 16/32 and SVG, manifest.", "I1: Unify pass (same as the site). I2: Express pass (stands out on a home screen, closest to the bot's tile). Both: Check pass (orange X on ink 4.1:1, on paper 4.0:1)."),
 ("Splash light and dark", "derived", "Mark and wordmark centred on paper (light) and ink (dark), the same for either icon.", "Simplify pass."),
]
QS = [("Size step at 24 px", "The small mark fills its box, so 20 px small looks larger than 24 px full. Recommendation: accept; the switch happens only in favicons and tiny UI."),
      ("Favicon ground", "Follows the icon you pick (I1 paper, I2 ink).")]
h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>q-circle design: logo round 2</title><style>',
 "body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1240px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px}",
 ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}.pair{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}.pair img{width:100%;display:block;border:2px solid #111}",
 "td{border-top:2px solid #111;padding:8px 10px;vertical-align:top}table{border-collapse:collapse}.tag{background:#E2DCCD;padding:1px 6px;font-size:13px;font-weight:600}",
 "</style></head><body><main><h1>q-circle — logo, round 2</h1>",
 "<p class='muted'>Design builder step 4 · 05.12.2026 · builds on logo L3 (approved). Light only, 1280 and 390.</p>",
 "<div class='box'><b>Asked of you:</b> pick the app icon (I1 or I2) and approve the small mark, clear space, minimum size and the never list.</div><h2>Items</h2><table>"]
h += [f"<tr><td><b>{e(a)}</b> <span class='tag'>{e(b)}</span></td><td>{e(c)}<br><span class='muted'>SUCCESS: {e(s)}</span></td></tr>" for a, b, c, s in ITEMS]
h.append("</table><h2>Open questions</h2><ol>")
h += [f"<li><b>{e(a)}</b> — {e(b)}</li>" for a, b in QS]
h.append("</ol>")
for k, t in (("mark", "Small mark, clear space, never"), ("icon", "App icon, favicon, splash")):
    h.append(f"<h2>{e(t)}</h2><div class='pair'><img src='R-{k}-1280.png' alt='{e(t)} desktop'><img src='R-{k}-390.png' alt='{e(t)} mobile'></div>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Direction A picked · logo L3, clay #C2541B · clickable rule approved (version 1796499344-8a2c).</p></main></body></html>")
(out / "index.html").write_text("".join(h))
