"""Round page for the interaction rule: python3 interact_review.py <frames-dir> -> <frames-dir>/index.html"""
import html, pathlib, sys
e = html.escape
out = pathlib.Path(sys.argv[1])
RULES = [
 ("Buttons and tabs", "A bordered block, at least 44 px. Hover fills white; focus gets a 3 px blue ring."),
 ("Rows that open something", "A trailing arrow. Hover fills the row white and underlines the title (row 04 in the frames)."),
 ("Links in text", "Field blue with a 2 px underline (the Rule file on the station). Never another colour."),
 ("Tags and labels (descriptive)", "A solid fill, no border, no underline, no arrow. Today they have a border, so they read like buttons."),
 ("Plain text", "Ink or muted, never underlined, never blue."),
]
SUCCESS = "Say pass · Unify pass (one look per meaning: border or blue underline = clickable, fill = description) · Condense pass (the arrow takes 24 px per row) · Check pass (blue link on paper 7.4:1; tags 13.8:1; focus visible) · Express pass · Simplify: the arrow on every row is repetition; kept because a row gives no other sign it opens · Structure pass."
QS = [("Legend strip", "The Clickable / Descriptive strip under the top bar is for this review only and does not ship. Recommendation: leave it out of the site."),
      ("Arrow on every row", "Alternative: no arrow, only the hover fill and underline. Then touch screens show no sign at all. Recommendation: keep the arrow.")]
P = [("station", "Station: before and after"), ("gaps", "Gaps: before and after"), ("line", "The loop: before and after")]
h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>q-circle design: clickable vs descriptive</title><style>',
 "body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1240px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px}h3{margin:16px 0 6px;font-size:16px}",
 ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}.pair img{width:100%;display:block;border:2px solid #111}",
 ".m{display:flex;gap:16px;flex-wrap:wrap}.m figure{margin:0;width:300px}.m img{width:300px;display:block;border:2px solid #111}figcaption{font-size:13px;color:#57534c}table{border-collapse:collapse}td{border-top:2px solid #111;padding:8px 10px;vertical-align:top}",
 "</style></head><body><main><h1>q-circle — what is clickable, round 1</h1>",
 "<p class='muted'>Direction A, Slab list (approved) · 05.12.2026 · your words: “in the design we need some indication what text is clickable and what is only descriptive”. Light only, 390 and 1280. Logo L3 now in the top bar.</p>",
 "<div class='box'><b>Asked of you:</b> approve the rule below. It then goes into BRAND.md (components) and every later screen.</div>",
 "<h2>The rule: a border or a blue underline means you can click it</h2><table>"]
h += [f"<tr><td><b>{e(a)}</b></td><td>{e(b)}</td></tr>" for a, b in RULES]
h.append(f"</table><p class='muted'>SUCCESS: {e(SUCCESS)}</p><h2>Open questions</h2><ol>")
h += [f"<li><b>{e(a)}</b> — {e(b)}</li>" for a, b in QS]
h.append("</ol>")
for sc, t in P:
    h.append(f"<h2>{e(t)}</h2><h3>Desktop 1280 (left: today, right: proposed)</h3><div class='pair'><img src='A-{sc}-1280.png' alt='today {sc} desktop'><img src='I-{sc}-1280.png' alt='proposed {sc} desktop'></div>"
             f"<h3>Mobile 390</h3><div class='m'><figure><img src='A-{sc}-390.png' alt='today {sc} mobile'><figcaption>Today</figcaption></figure><figure><img src='I-{sc}-390.png' alt='proposed {sc} mobile'><figcaption>Proposed</figcaption></figure></div>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Directions: A, Slab list, picked 05.12. · Logo: L3, clay #C2541B, picked 05.12. (version 1796498978-0547).</p></main></body></html>")
(out / "index.html").write_text("".join(h))
