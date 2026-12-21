"""Round page for the homepage, round 3: python3 home_review.py <frames-dir> -> <frames-dir>/index.html"""
import html, pathlib, sys
e = html.escape
out = pathlib.Path(sys.argv[1])
ITEMS = [
 ("Hero", "Claim, one sentence of what q-circle is, and the two ways on (see the loop, get started).", "Say: the claim is the message. Simplify: one primary action."),
 ("Build lanes CO14 (animated)", "Four example issues move through the six zones at once, one step a second. Done cells fill ink, the cell at work fills blue, Decide waits in the maintainer's colour until the yes. A shipped issue frees its lane for a new one and the counter ticks up. With reduced motion the frame stays still.", "Express: the lanes show many builds at once. Unify: zone names, role colour and tags as on the loop screen. Check: labelled as an example run, no real figures implied."),
 ("Why a loop", "The problem in one paragraph, then three failures and what the loop does about each.", "Say: the problem before the answer. Structure: problem, three numbered pairs."),
 ("How it works", "The six zones with their station counts, each a row to the loop page.", "Unify: the same rows as the loop screen. Check: counts come from stations.json."),
 ("What the maintainer does", "Three decisions stay human, beside what the agents do.", "Say: who decides is the message. Express: two columns side by side."),
]
QS = [("The animation", "Parallel build lanes, as chosen. One step every 1.1 s; Decide holds an issue for one to three steps. Recommendation: approve; speed is tuned in the build."),
      ("The counter (17 issues shipped this week)", "An example figure that counts up with the animation. Recommendation: keep it as an example and replace it with real figures only if they are ever public."),
      ("No person named", "The copy says the maintainer, never a name. The earlier screen frames still carry a name as placeholder copy; the site's copy replaces it."),
      ("Content", "This is the first copy for the site; wording changes stay open until the loop details are written.")]
h = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>q-circle design: homepage round 3</title><style>",
     "body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1240px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px}",
     ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}.pair{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}.pair img{width:100%;display:block;border:2px solid #111}",
     "table{border-collapse:collapse;width:100%;background:#fff}td{border-top:2px solid #111;padding:8px 10px;vertical-align:top}a{color:#2b39c4}</style></head><body><main>",
     "<h1>q-circle — homepage, round 3</h1><p class='muted'>Website phase 3 · 05.12.2026 · on the approved tokens and components. Light at 1280 and 390 for approval; dark derived.</p>",
     "<div class='box'><b>Changed since round 2</b> (your note: the headlines still overlap): the build lanes now run the full page width under the claim, each zone column is at least 76 px wide, and where the lanes get narrower than 820 px they switch to one stacked row per issue, with the zone named in its status. Checked at 980, 1100, 1280 and 1440 px: no heading overlaps.</div><div class='box'><b>Asked of you:</b> approve the homepage layout, its copy as a first draft, and the build lanes animation (new component CO14). "
     "<b>Watch it run:</b> <a href='live-home-light-1280.htm'>desktop</a> · <a href='live-home-light-390.htm'>mobile</a> · <a href='live-home-dark-1280.htm'>dark</a>.</div><h2>Items</h2><table>"]
h += [f"<tr><td><b>{e(t)}</b></td><td>{e(d)}<br><span class='muted'>SUCCESS: {e(s)}</span></td></tr>" for t, d, s in ITEMS]
h.append("</table><h2>Open questions</h2><ol>")
h += [f"<li><b>{e(a)}</b> — {e(b)}</li>" for a, b in QS]
h.append("</ol><h2>Homepage (still frame)</h2><div class='pair'><img src='S-home-light-1280.png' alt='homepage desktop'><img src='S-home-light-390.png' alt='homepage mobile'></div>")
h.append("<h2>The lanes, 9 seconds in</h2><div class='pair'><img src='anim-1280-9.png' alt='lanes after nine seconds, desktop'><img src='anim-390-4.png' alt='lanes after four seconds, mobile'></div>")
h.append("<h2>Dark (derived)</h2><div class='pair'><img src='S-home-dark-1280.png' alt='homepage dark desktop'><img src='S-home-dark-390.png' alt='homepage dark mobile'></div>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Direction A · logo L3 · clickable rule · app icon I2 · base assets · screens rounds 1 and 2 (version 1796502213-b217).</p></main></body></html>")
(out / "index.html").write_text("".join(h))
