"""Round page for the design directions: python3 review.py <frames-dir>  -> <frames-dir>/index.html"""
import html, pathlib, sys
e = html.escape
D = {
 "A": ("Slab list", "Raster's structure, drawn thick: the 38 % split, one list of stations in reading order, solid black zone bars. The selected station turns field blue; the detail sits beside the list on desktop.",
       "Say pass · Unify pass · Condense pass (19 stations on one desktop screen) · Check pass · Express pass (an ordered list for an ordered process) · Simplify pass · Structure pass"),
 "B": ("Board", "The zones as six columns of block cards, like a planning board. Status is the card's fill (white in use, cyan new), so the whole loop reads at a glance.",
       "Say pass · Unify pass · Condense pass · Check pass · Express: open question (a board suggests cards move between columns; stations never do) · Simplify pass · Structure pass"),
 "C": ("Track", "The loop as a numbered track: square stops joined by a thick line, one row per zone. Most like the sheet's stepper; the station page steps forward and back.",
       "Say pass · Unify pass · Condense: weaker (more white space, the full line takes two screens on desktop) · Check pass · Express pass (a sequence drawn as a sequence) · Simplify pass · Structure pass"),
}
SC = [("line", "The line"), ("station", "A station"), ("gaps", "Gaps")]
QS = [
 ("Offset shadows and tilted sticker labels from the sheet", "Leave them out: they add no meaning and fail Simplify. Thick strokes and solid blocks carry the look."),
 ("All-caps headings from the sheet", "Sentence case, as every app: easier to read; the heavy Radio Canada Big carries the weight."),
 ("Colour meanings", "Cyan = new, yellow = gap, field blue = selected / here (Raster's live). Magenta stays for the maintainer's role only. Red stays reserved for the logo."),
 ("Dark mode", "Not shown (your 08.11. rule); built from the picked direction's tokens after approval."),
]
CON = "ink on paper 16.5 · muted on paper 6.7 · ink on white 18.9 · white on field 8.5 · ink on yellow 11.6 · ink on cyan 9.9 · ink on magenta 7.1 — all pass 4.5:1"
h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>q-circle design directions</title><style>',
 "body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1200px;margin:auto;padding:24px}",
 "h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px;font-size:24px}h3{margin:18px 0 8px;font-size:17px}",
 ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}ol li{margin:6px 0}.muted{color:#57534c}",
 ".row{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap}.row figure{margin:0}.row img{display:block;border:2px solid #111;background:#fff}",
 ".m img{width:240px}.d img{width:880px;max-width:100%}figcaption{font-size:13px;color:#57534c}.tag{display:inline-block;border:2px solid #111;padding:1px 6px;font-size:13px;font-weight:600;background:#fff}",
 "</style></head><body><main>",
 "<h1>q-circle — design directions, round 1</h1><p class='muted'>Design builder step 3 · 05.12.2026 · inspiration: the Raster design of an earlier app + the neo-brutalist sheet (your words: “combine the [earlier app's] design with the slide i posted”). Light only, mobile 390 and desktop 1280 (your 08.11. rule).</p>",
 "<div class='box'><b>Asked of you:</b> pick one direction (or name what to change). The pick starts BRAND.md; the logo with its X comes next.</div>",
 "<h2>Open questions</h2><ol>"]
h += [f"<li><b>{e(q)}</b> — recommendation: {e(r)}</li>" for q, r in QS]
h += [f"</ol><p class='muted'>Contrast (light): {e(CON)}</p>", "<h2>Index</h2><ol>"]
h += [f"<li><b>{k} · {e(n)}</b> <span class='tag'>derived · your call</span> — {e(v)}</li>" for k, (n, p, v) in D.items()]
h.append("</ol>")
for k, (n, p, v) in D.items():
    h.append(f"<h2>{k} · {e(n)}</h2><p>{e(p)}</p><p class='muted'>SUCCESS: {e(v)}</p>")
    for s, t in SC:
        h.append(f"<h3>{e(t)}</h3><div class='row'><figure class='m'><img src='{k}-{s}-390.png' alt='{e(n)}, {e(t)}, mobile'><figcaption>390</figcaption></figure>"
                 f"<figure class='d'><img src='{k}-{s}-1280.png' alt='{e(n)}, {e(t)}, desktop'><figcaption>1280</figcaption></figure></div>")
h.append("</main></body></html>")
pathlib.Path(sys.argv[1], "index.html").write_text("".join(h))
