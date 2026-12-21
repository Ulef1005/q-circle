"""Round page for the website (round 15): When it breaks on Basics.
python3 walk_review.py <frames-dir> -> <frames-dir>/index.html
Expects in <frames-dir>: the scratch builds of iconset.py, screens.py, home.py, walk.py, basics.py, start.py, their shots
(shoot.py) and the live shots (live_shots.py)."""
import html, pathlib, sys
e = html.escape
out = pathlib.Path(sys.argv[1])
ITEMS = [
 ("Basics: When it breaks", "A new section after What lives elsewhere: five failures (red check, failed test deploy, bad release on prod, quota runs out, a session dies), each with what you see, what the loop does by itself and what is yours. A table on desktop; on phones each row stacks with its labels.",
  "Say: what is yours when it breaks. Express: a table, four columns, the same three questions per row. Check: each row says what the loop does today."),
 ("Rollback", "Bad release on prod promises what the standard asks today: every app writes its rollback down and tries it once on test before its first release; going back is your yes; a forward-only schema change needs a restore from the backup.",
  "Check: no shared command is promised."),
 ("If it fails", "Pull request and gate, Deploy to test and Promote to prod get a row 'If it fails' linking to their row in When it breaks.",
  "Unify: one place per failure, linked where it happens."),
]
QS = []
h = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>q-circle design: round 15, when it breaks</title><style>",
     "body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1240px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px}",
     ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}.pair{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}.pair img,.one{width:100%;display:block;border:2px solid #111}",
     "table{border-collapse:collapse;width:100%;background:#fff}td{border-top:2px solid #111;padding:8px 10px;vertical-align:top}a{color:#2b39c4}</style></head><body><main>",
     "<h1>q-circle — round 15: When it breaks</h1><p class='muted'>Website · 06.12.2026 · light at 1280 and 390 for approval; dark derived.</p>",
     "<div class='box'><b>Asked of you:</b> approve the section; it merges in its own PR after rounds 13 and 14. "
     "<b>Try it:</b> the site preview artifact, Basics. <b>Full pages:</b> <a href='S-basics-light-1280.png'>Basics</a> · <a href='S-basics-light-390.png'>Basics, mobile</a>.</div><h2>Items</h2><table>"]
h += [f"<tr><td><b>{e(t)}</b></td><td>{e(d)}<br><span class='muted'>SUCCESS: {e(s)}</span></td></tr>" for t, d, s in ITEMS]
h.append("</table><h2>Open questions</h2><ol>" + ("" if QS else "<li>None.</li>"))
h += [f"<li><b>{e(a)}</b> — {e(b)}</li>" for a, b in QS]
h.append("</ol><h2>When it breaks (desktop and mobile)</h2><div class='pair'><img src='breaks-1280.png' alt='when it breaks, desktop'><img src='breaks-390.png' alt='when it breaks, mobile'></div><h2>If it fails (loop page, station 16)</h2><img class='one' src='walk-s16.png' alt='station 16 with if it fails'>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Round 14 version 1796544642-11c2.</p></main></body></html>")
(out / "index.html").write_text("".join(h))
