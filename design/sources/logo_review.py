"""Round page for the logo step: python3 logo_review.py <frames-dir> [avatar.png]  -> <frames-dir>/index.html"""
import html, pathlib, shutil, sys
from logo import L
e = html.escape
out = pathlib.Path(sys.argv[1])
if len(sys.argv) > 2:
    shutil.copy(sys.argv[2], out / "avatar.png")
V = {
 "L1": "Say pass · Unify pass (identical to the bot avatar) · Condense pass · Check pass (white on orange 4.6:1) · Express pass (an X, solid) · Simplify pass · Structure pass. Heaviest in the top bar.",
 "L2": "Say pass · Unify: two forms (outline on the site, tile as the avatar) · Condense pass · Check pass (orange on paper 4.0:1, 3:1 needed for graphics) · Express pass · Simplify pass · Structure pass.",
 "L3": "Say pass · Unify pass · Condense pass · Check: the orange X on field blue is weak (1.85:1); never place it on blue · Express pass · Simplify pass · Structure pass. Closest to the slab list's black strokes.",
}
QS = [
 ("Which orange", "Clay #C2541B (a shade darker than the bot avatar's #E2692A): the avatar's orange fails 3:1 on paper (2.9:1). Recommendation: clay; the GitHub App avatar gets updated to it later."),
 ("The avatar on GitHub", "Stays the tile (L1) whatever you pick here: an avatar needs its own ground."),
 ("Wordmark", "Radio Canada Big bold, lower case \"q-circle\", beside the mark, as shown."),
]
h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>q-circle design: logo</title><style>',
 "body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1200px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px}h3{margin:18px 0 8px;font-size:17px}",
 ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}.row{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap}.row figure{margin:0}.row img{display:block;border:2px solid #111;background:#fff}",
 ".m img{width:240px}.d img{width:880px;max-width:100%}figcaption{font-size:13px;color:#57534c}.tag{display:inline-block;border:2px solid #111;padding:1px 6px;font-size:13px;font-weight:600;background:#fff}",
 "</style></head><body><main><h1>q-circle — logo, round 1</h1>",
 "<p class='muted'>Design builder step 4 · 05.12.2026 · direction A, Slab list (approved). Your words: “the logo should the one we currently use for [the bot] - maybe slightly adapted (in orange?)”. Light only, 390 and 1280.</p>",
 "<div class='box'><b>Asked of you:</b> pick one logo variant. Then the app icon set and favicon are generated from it, and step 5 (tokens) starts.</div>",
 "<h3>Today's avatar of the bot</h3><img src='avatar.png' width='120' alt='avatar of the bot' style='border:2px solid #111'>",
 "<h2>Open questions</h2><ol>"]
h += [f"<li><b>{e(q)}</b> — {e(r)}</li>" for q, r in QS]
h.append("</ol><h2>Index</h2><ol>")
h += [f"<li><b>{k} · {e(v[0])}</b> <span class='tag'>derived · your call</span> — {e(V[k])}</li>" for k, v in L.items()]
h.append("</ol>")
for k, v in L.items():
    h.append(f"<h2>{k} · {e(v[0])}</h2><p>{e(v[1])}</p><p class='muted'>SUCCESS: {e(V[k])}</p>")
    for s, t in (("line", "In the top bar"), ("sheet", "Sizes and grounds")):
        h.append(f"<h3>{t}</h3><div class='row'><figure class='m'><img src='{k}-{s}-390.png' alt='{e(v[0])}, {t}, mobile'><figcaption>390</figcaption></figure>"
                 f"<figure class='d'><img src='{k}-{s}-1280.png' alt='{e(v[0])}, {t}, desktop'><figcaption>1280</figcaption></figure></div>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Directions, round 1: direction A, Slab list, picked 05.12. (version 1796498553-9eb4).</p></main></body></html>")
(out / "index.html").write_text("".join(h))
