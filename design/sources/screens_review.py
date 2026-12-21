"""Round page for step 6 round 2: python3 screens_review.py <frames-dir> -> <frames-dir>/index.html"""
import html, pathlib, sys
e = html.escape
out = pathlib.Path(sys.argv[1])
ITEMS = [
 ("role-wiki-agent", "Role: wiki-agent", "The standing helper session: who starts it, what it does, when to use it, who it works with. No segment: it runs only as its own session.", "Say: the lead names its job in one sentence. Unify: same layout as the product role, minus the segment. Structure: started by and does side by side."),
 ("loop", "The loop", "The lifecycle from idea to shipped issue: the figures on top, then every station by zone with its status and gaps. At 1280 the detail of the selected station sits beside the list; at 390 the list stands alone.", "Say: three figures answer how big, how new, how open. Express: zone bars group the stations, tags carry status. Structure: figures, list, detail."),
 ("station", "Station", "One station: zone, who acts, labels, the rule it comes from, and the previous and next station. At 390 it is its own page with a back button.", "Say: the title and status first. Unify: the same list and tags as the loop page. Structure: description, then facts, then the way on."),
 ("gaps", "Gaps", "The open gaps as cards with a way to the station, and what was closed on 05.12.", "Say: the lead counts open and closed. Express: warning tag for open, success tag for closed. Check: every open gap has a card."),
 ("site-map", "Site map", "Every page of the site, in the order of the tabs. At 390 it shows the open menu.", "Say: one section per tab. Structure: stations as one entry; the loop page is their list."),
]
QS = [("CO13 menu button replaces the scrolling tab bar at 390", "The tabs stay at 1280; at 390 one bordered Menu button takes their place. Recommendation: approve."),
      ("The loop at 390 shows the list only; a tap opens the station page", "No detail column on a phone. Recommendation: accept."),
      ("The site map lists the stations as one entry, not 19", "The loop page is the station list. Recommendation: accept."),
      ("Content", "The texts are drawn from the wiki today and become the site's copy; the wording is not part of this approval.")]
h = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>q-circle design: screens round 2</title><style>",
     "body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1240px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:40px 0 6px}",
     ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}.pair{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}.pair img{width:100%;display:block;border:2px solid #111}",
     "table{border-collapse:collapse;width:100%;background:#fff}td{border-top:2px solid #111;padding:8px 10px;vertical-align:top}</style></head><body><main>",
     "<h1>q-circle — screens, round 2</h1><p class='muted'>Design builder step 6 · 05.12.2026 · on the approved tokens and components. Light at 1280 and 390 for approval; dark derived.</p>",
     "<div class='box'><b>Asked of you:</b> approve the wiki-agent role page, the three lifecycle screens (loop, station, gaps), the site map and the new menu button CO13, which also changes the mobile top bar of screens 01–04.</div><h2>Items</h2><table>"]
ITEMS.append(("menu", "Menu button CO13", "A bordered Menu button at 390 in place of the tab bar: closed on the labels page, open (reads Close) on the site map.", "Express: a border marks it clickable. Check: the touch target is at least the hit size. Unify: the same top bar on every screen."))
h += [f"<tr><td><b>{e(t)}</b></td><td>{e(d)}<br><span class='muted'>SUCCESS: {e(s)}</span></td></tr>" for _, t, d, s in ITEMS]
h.append("</table><h2>Open questions</h2><ol>")
h += [f"<li><b>{e(a)}</b> — {e(b)}</li>" for a, b in QS]
h.append("</ol>")
for k, t, _, _ in ITEMS:
    if k == "menu":
        h.append(f"<h2>{e(t)}</h2><div class='pair' style='grid-template-columns:1fr 1fr'><img src='S-labels-light-390.png' alt='menu closed, labels mobile'><img src='S-site-map-light-390.png' alt='menu open, site map mobile'></div>")
    else:
        h.append(f"<h2>{e(t)}</h2><div class='pair'><img src='S-{k}-light-1280.png' alt='{e(t)} desktop'><img src='S-{k}-light-390.png' alt='{e(t)} mobile'></div>")
h.append("<h2>Dark (derived)</h2><div class='pair'><img src='S-loop-dark-1280.png' alt='loop dark desktop'><img src='S-gaps-dark-390.png' alt='gaps dark mobile'></div>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Direction A · logo L3 · clickable rule · app icon I2 · base assets · screens round 1 (version 1796500642-1475).</p></main></body></html>")
(out / "index.html").write_text("".join(h))
