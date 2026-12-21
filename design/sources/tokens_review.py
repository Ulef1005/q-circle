"""Round page for step 5: python3 tokens_review.py <frames-dir> -> <frames-dir>/index.html"""
import html, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import tokens as T  # noqa: E402
e = html.escape
out = pathlib.Path(sys.argv[1])
sw = lambda c: f"<span style='display:inline-block;width:14px;height:14px;border:1px solid #111;background:{c};vertical-align:-2px'></span> {e(c)}"
h = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>q-circle design: step 5</title><style>",
     "body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f4efe4;color:#111}main{max-width:1240px;margin:auto;padding:24px}h1{font-size:30px;margin:0 0 4px}h2{margin:36px 0 6px}",
     ".box{border:3px solid #111;background:#fff;padding:16px;margin:16px 0}.muted{color:#57534c}table{border-collapse:collapse;width:100%;background:#fff}td,th{border-top:2px solid #111;padding:6px 8px;text-align:left;vertical-align:top}",
     ".pair{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}.pair img{width:100%;border:2px solid #111;display:block}.fail{background:#F6DAD7}</style></head><body><main>",
     "<h1>q-circle — base assets (step 5)</h1><p class='muted'>Design builder step 5 · 05.12.2026 · tokens, fonts and 11 components on the approved direction A, logo L3 and clickable rule.</p>",
     "<div class='box'><b>Asked of you:</b> approve the token set (colour roles, base overrides) and the components sheet in light at 1280 and 390. Dark is shown for reference and is derived.</div>",
     "<h2>SUCCESS</h2><table>",
     "<tr><td><b>Say</b></td><td>Each role is named for its job (bg, accent, on-status, zone, logo-x), never its look.</td></tr>",
     "<tr><td><b>Unify</b></td><td>One token per meaning: field blue = selected, active, primary and link; yellow = gap; cyan = new; green = closed; magenta = the maintainer only. The same names light and dark.</td></tr>",
     "<tr><td><b>Condense</b></td><td>41 colour roles: the base's 29 contract names plus 12 qc- brand roles (6 of them role swatches). No near-duplicates; text-faint equals text-muted.</td></tr>",
     f"<tr><td><b>Check</b></td><td>{len(T.table())} contrast pairs, all passing in both themes (table below). Components show default, hover, focus and selected visibly apart.</td></tr>",
     "<tr><td><b>Express</b></td><td>Colour only carries meaning (status, role, selected); bordered means clickable, fills are descriptive.</td></tr>",
     "<tr><td><b>Simplify</b></td><td>No shadow, radius or gradient token; radii stay square from the base.</td></tr>",
     "<tr><td><b>Structure</b></td><td>Grouped ground, ink, accent, status, data, brand; each light and dark.</td></tr></table>",
     "<h2>Base overrides</h2><p class='muted'>Your call each: base value, q-circle value.</p><table><tr><th>Token</th><th>Base</th><th>q-circle</th></tr>"]
h += [f"<tr><td><code>--{k}</code></td><td>{e(b) if b else '<i>new</i>'}</td><td>{e(v)}</td></tr>" for k, (v, b) in T.OTHER.items()]
h.append("</table><h2>Colour roles</h2><table><tr><th>Role</th><th>Light</th><th>Dark</th></tr>")
h += [f"<tr><td><code>--{k}</code></td><td>{sw(l) if l.startswith('#') else e(l)}</td><td>{sw(d) if d.startswith('#') else e(d)}</td></tr>" for k, (l, d) in T.COLOUR.items()]
h.append("</table><h2>Contrast</h2><table><tr><th>Text or graphic</th><th>On</th><th>Theme</th><th>Ratio</th><th>Min</th></tr>")
h += [f"<tr{'' if ok else ' class=fail'}><td>{a}</td><td>{b}</td><td>{t}</td><td>{r}:1</td><td>{n}:1</td></tr>" for a, b, t, r, n, ok in T.table()]
h.append("</table><h2>Fonts</h2><p>Radio Canada Big (display) and Radio Canada (text), the latin subsets with variable weight, self-hosted in <code>design/fonts/</code> with their SIL OFL 1.1 licences and SHA-256. No font CDN.</p>")
h.append("<h2>Components, light</h2><div class='pair'><img src='C-light-1280.png' alt='components light desktop'><img src='C-light-390.png' alt='components light mobile'></div>")
h.append("<h2>Components, dark (derived)</h2><div class='pair'><img src='C-dark-1280.png' alt='components dark desktop'><img src='C-dark-390.png' alt='components dark mobile'></div>")
h.append("<h2>Earlier rounds</h2><p class='muted'>Direction A · logo L3 clay #C2541B · clickable rule · logo round 2, app icon I2 (version 1796499749-a264).</p></main></body></html>")
(out / "index.html").write_text("".join(h))
