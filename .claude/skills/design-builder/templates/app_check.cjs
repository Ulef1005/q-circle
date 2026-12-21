// Compare the running app with its approved frames (DESIGN-CHECK: "the rendered app matches each approved frame").
// Template of the design-builder skill: copy to
// design/sources/app_check.cjs and fill in the APP block and the STATES table; everything below them is generic.
// Two ways to feed the shell, chosen by APP.api:
//   - APP.api unset (an app with a test instance): check.sh starts the app on a free port with a temporary store and its
//     schedulers off; only /health is mocked per state (s.health).
//   - APP.api set (an app without a test instance, or one whose API must not run): the shell is served alone and every call
//     to APP.api is answered from the synthetic FIXTURES in design/sources/app_fixtures.cjs (see
//     app_fixtures.cjs in these templates). A call no fixture answers fails the shot ("unmocked GET /x"), so fixture drift shows.
// Usage: node design/sources/app_check.cjs [--all] [--probe] [--only=<folder>[,<folder>]] http://127.0.0.1:PORT
//   --all    report every state in STATES without failing (how a manifest entry earns built: true)
//   --probe  list the API calls each state makes with the fixture's answer, and take no shots (mock mode)
//   --only   run only the named manifest folders
// Each state is driven in the real shell, served under APP.host (so host-derived labels match), with the clock started at the
// frames' sample time, then a 2x screenshot is diffed with the approved frame's HTML rendered in the same browser in the same run
// (not the committed PNG: another browser build shifts text by parts of a pixel; passes up to 0.1 % of differing pixels, notes up to 2 %, fails above; see PASS and FAIL below). Only manifest entries with built: true fail the run.
// Precondition for 0 %: the app's CSS is generated from the frames' own CSS and reuses their markup classes.
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
let FIXTURES = {}, EXTRA_STATES = {};   // mock mode: design/sources/app_fixtures.cjs exports { FIXTURES, STATES } (both optional)
try { ({ FIXTURES = {}, STATES: EXTRA_STATES = {} } = require('./app_fixtures.cjs')); } catch (e) { if (e.code !== 'MODULE_NOT_FOUND' || !/^Cannot find module '\.\/app_fixtures(\.cjs)?'/.test(String(e.message))) throw e; }
const args = process.argv.slice(2);
const ALL = args.includes('--all'); const PROBE = args.includes('--probe');
const ONLY = (args.find(a => a.startsWith('--only=')) || '').slice(7).split(',').filter(Boolean);
const base = args.find(a => !a.startsWith('--'));
if (!base) { console.error('usage: app_check.cjs [--all] [--probe] [--only=<folder>] <base url>'); process.exit(2); }
const SCREENS = path.join(__dirname, '..', 'screens');

// ---- APP: fill in per app ----------------------------------------------------------------------------------------
const APP = {
  host: 'https://<app>-test.example.com',          // the test host name the shell reads its environment from
  tokenKey: '<app>-token',                          // localStorage key of the caller token
  token: 'sample-token-0000000',                    // synthetic, never a real token
  health: { status: 'ok', version: '0.0.0' },       // the /health answer for health: 'ok' (no APP.api)
  api: null,                                        // mock mode: the API origin the shell calls, e.g. 'https://api.<domain>'
  time: '2026-01-01T07:30:00Z', timezone: 'UTC',  // the frames' sample time: the clock starts here
  fonts: ['400 16px "<Face>"'],                     // every face the app ships, loaded before the shot
  ready: 'main',                                    // selector present once the shell has rendered
};
// How to reach each frame state (manifest folder -> state): token (stored before load; false = none; with APP.api unset it must be true to store, with APP.api set the default is to store), health ('ok' | 401 |
// 'down' | 'pending' = never answered; no APP.api), noStorage (setItem throws), overlay (viewport shot, not full page),
// steps (after load), and for mock mode: time (ISO, default APP.time), storage ({ key: value } stored before load),
// hash (appended to the start URL, so include the '#', e.g. '#settings'), api (per-state answers that override FIXTURES; key "METHOD /path", `*` = one path segment;
// an answer is { json, status } | { pending: true } | { abort: true } | a function of the URL returning one of them).
// States may also be exported from app_fixtures.cjs, which wins on a clash.
const STATES = {
  // '01-launch': { token: true, health: 'pending', overlay: true },
  // '02-token-entry': { steps: async p => p.fill('#token', APP.token) },
  // '03-home-offline': { token: true, health: 'down' },       // mock mode: api: { 'GET /health': { abort: true } }
  ...EXTRA_STATES,
};
// -------------------------------------------------------------------------------------------------------------------

// Gate (function before pixel perfection): up to PASS passes; PASS to FAIL passes with a note in the PR naming the
// differing regions (no review round); above FAIL fails. A height difference is cropped to the shorter shot and reported; it fails above HEIGHT_FAIL of the taller shot's height.
const PASS = 0.001, FAIL = 0.02, HEIGHT_FAIL = 0.10;
const HEIGHTS = { 320: 568, 375: 667, 390: 844, 768: 1024, 1440: 900 };

async function diff(page, a, b) {   // { ratio, dh }: share of pixels differing by more than 16 in a channel (as the frame shoot), over the shorter height; dh = height difference in device pixels
  return page.evaluate(async ([a, b]) => {
    const load = s => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.src = 'data:image/png;base64,' + s; });
    const [ia, ib] = await Promise.all([load(a), load(b)]);
    if (ia.width !== ib.width) return { ratio: 1, dh: 0, widthDiffers: true };
    const h = Math.min(ia.height, ib.height);
    const px = i => { const c = new OffscreenCanvas(i.width, h).getContext('2d'); c.drawImage(i, 0, 0); return c.getImageData(0, 0, i.width, h).data; };
    const da = px(ia), db = px(ib); let n = 0;
    for (let k = 0; k < da.length; k += 4) if (Math.max(...[0, 1, 2, 3].map(j => Math.abs(da[k + j] - db[k + j]))) > 16) n++;
    return { ratio: n / (ia.width * h), dh: Math.abs(ia.height - ib.height), tall: Math.max(ia.height, ib.height) };
  }, [a.toString('base64'), b.toString('base64')]);
}

function answer(state, method, url) {     // the fixture for one API call: the state's overrides first, then the shared set
  for (const table of [state.api || {}, FIXTURES]) {
    for (const [pattern, value] of Object.entries(table)) {
      const [m, p] = pattern.split(' ');
      if (m !== method) continue;
      const re = new RegExp('^' + p.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '[^/]+') + '$');
      if (re.test(url.pathname)) return typeof value === 'function' ? value(url) : value;
    }
  }
  return { unmocked: `${method} ${url.pathname}` };
}

function cors() {
  return { 'Access-Control-Allow-Origin': APP.host, 'Access-Control-Allow-Headers': '*',
           'Access-Control-Allow-Methods': 'GET, POST, PUT, PATCH, DELETE' };
}

async function fulfil(route, s, calls, problems) {   // one mocked API call (APP.api origin)
  const req = route.request(); const url = new URL(req.url()); const headers = cors();
  if (req.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
  const a = answer(s, req.method(), url) || { unmocked: `${req.method()} ${url.pathname} (fixture returned nothing)` };
  calls.push(`${req.method()} ${url.pathname}${url.search} -> ${a.unmocked ? 'UNMOCKED' : a.pending ? 'pending' : a.abort ? 'abort' : a.status || 200}`);
  if (a.unmocked) { problems.push('unmocked ' + a.unmocked); return route.fulfill({ status: 404, headers, json: {} }); }
  if (a.pending) return;                                         // never answers
  if (a.abort) return route.abort('internetdisconnected');
  if ([204, 304].includes(a.status)) return route.fulfill({ status: a.status, headers });   // no body, no content-type
  return route.fulfill({ status: a.status || 200, headers, json: a.json === undefined ? {} : a.json });
}

async function shoot(browser, folder, theme, width, height, calls = []) {
  const s = STATES[folder];
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: theme,
    reducedMotion: 'reduce', timezoneId: APP.timezone, serviceWorkers: 'block' });
  const page = await context.newPage(); const problems = [];
  page.on('pageerror', e => problems.push(e.message));
  await page.clock.install({ time: new Date(s.time || APP.time) });
  await context.route(`${APP.host}/**`, async route => {
    const url = new URL(route.request().url());
    if (!APP.api && url.pathname === '/health') {
      if (s.health === 'pending') return;
      if (s.health === 'down') return route.abort('internetdisconnected');
      if (s.health === 401) return route.fulfill({ status: 401, json: { code: 'unauthorized', message: 'Token rejected.' } });
      return route.fulfill({ json: APP.health });
    }
    const response = await route.fetch({ url: base + url.pathname + url.search });
    return route.fulfill({ response });
  });
  if (APP.api) await context.route(`${APP.api.replace(/\/+$/, '')}/**`, route => fulfil(route, s, calls, problems));   // after the host route: later routes win
  await page.addInitScript(([key, token, keep, noStorage, extra]) => {
    if (keep) localStorage.setItem(key, token);
    for (const [k, v] of Object.entries(extra || {})) localStorage.setItem(k, v);
    if (noStorage) Storage.prototype.setItem = () => { throw new Error('storage unavailable'); };
  }, [APP.tokenKey, APP.token, APP.api ? s.token !== false : !!s.token, !!s.noStorage, s.storage]);
  await page.goto(APP.host + '/' + (s.hash || ''));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForSelector(APP.ready, { state: 'attached' });
  if (s.steps) await s.steps(page).catch(e => problems.push('steps: ' + e.message.split('\n')[0]));
  if (APP.api) await page.waitForLoadState('networkidle', { timeout: 5000 }).catch(() => {});
  await page.addStyleTag({ content: '*, *::before, *::after { caret-color: transparent !important; }' });
  await page.evaluate(f => Promise.all(f.map(x => document.fonts.load(x))).then(() => document.fonts.ready), APP.fonts);
  await page.evaluate(() => (document.activeElement || document.body).blur());
  const png = PROBE ? null : await page.screenshot({ fullPage: !s.overlay, animations: 'disabled' });
  await context.close();
  return { png, problems };
}

async function frameShot(browser, folder, stem, theme, width, height, overlay) {   // the approved frame HTML, same browser, same viewport
  const dir = path.join(SCREENS, folder);
  const file = [`${stem}.html`, `${stem}-${width}.html`].map(n => path.join(dir, n)).find(p => fs.existsSync(p));
  if (!file) return null;   // no frame HTML: the caller reports it as a failure of that screen, not a crash
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: theme, reducedMotion: 'reduce' });
  try {
    const page = await context.newPage();
    await page.goto(require('url').pathToFileURL(file).href);
    await page.evaluate(() => document.fonts.ready);
    await page.addStyleTag({ content: '*, *::before, *::after { caret-color: transparent !important; }' });
    await page.evaluate(f => Promise.all(f.map(x => document.fonts.load(x))).then(() => document.fonts.ready), APP.fonts);
    await page.evaluate(() => (document.activeElement || document.body).blur());   // as shoot(): no focus ring in either shot
    return await page.screenshot({ fullPage: !overlay, animations: 'disabled' });
  } finally { await context.close(); }
}

(async () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(SCREENS, 'manifest.json'), 'utf8')).screens;
  const unknown = ONLY.filter(f => !manifest.some(e => e.folder === f) || !STATES[f]);
  if (unknown.length) { console.error('--only: no such manifest folder with a state: ' + unknown.join(', ')); process.exit(2); }
  const browser = await chromium.launch(); const blank = await browser.newPage(); const failed = [], noted = []; let n = 0;
  for (const entry of manifest) {
    if (ONLY.length && !ONLY.includes(entry.folder)) continue;
    if (!STATES[entry.folder]) {
      if (entry.built) { const line = `${entry.folder} is built, but has no entry in STATES`; failed.push(line); console.error('DIFFERS ' + line); }
      continue;
    }
    if (!(entry.built || ALL || PROBE)) continue;
    let probed = false;
    for (const theme of entry.themes) for (const size of entry.sizes) {
      if (PROBE && probed) continue;   // the API calls do not depend on theme or size
      probed = true;
      const stem = size === 390 ? theme : `${theme}-${size}`;
      const calls = [];
      const { png, problems } = await shoot(browser, entry.folder, theme, size, HEIGHTS[size], calls)
        .catch(async e => {
          await Promise.all(browser.contexts().map(c => c.close().catch(() => {})));   // shots run one at a time
          return { png: null, problems: ['not reached: ' + String((e && e.message) || e).split('\n')[0]] };
        });   // the other screens still run
      if (PROBE) { if (problems.length) failed.push(entry.folder); console.log(`${entry.folder} ${stem}:\n  ${calls.join('\n  ') || '(no API calls)'}${problems.length ? '\n  problems: ' + problems.join('; ') : ''}`); continue; }
      if (!png) { n++; const line = `${entry.folder} ${stem}: ${problems.join('; ')}`; failed.push(line); if (entry.built) console.error('DIFFERS ' + line); else console.log('differs ' + line); continue; }
      const frame = await frameShot(browser, entry.folder, stem, theme, size, HEIGHTS[size], STATES[entry.folder].overlay);
      n++;
      if (!frame) { const line = `${entry.folder} ${stem}: no frame HTML`; failed.push(line); if (entry.built) console.error('DIFFERS ' + line); else console.log('differs ' + line); continue; }
      const { ratio: d, dh, tall, widthDiffers } = await diff(blank, png, frame);
      const hfrac = tall ? dh / tall : 0;
      const line = `${entry.folder} ${stem}: ${(d * 100).toFixed(3)} %${widthDiffers ? ', width differs' : ''}${dh ? `, height differs by ${dh / 2} px` : ''}${problems.length ? ' ' + problems.join('; ') : ''}`;
      if (process.env.APP_SHOTS) fs.writeFileSync(path.join(process.env.APP_SHOTS, `${entry.folder.replace('/', '-')}-${stem}.png`), png);
      if (d > FAIL || hfrac > HEIGHT_FAIL || problems.length) { failed.push(line); if (entry.built) console.error('DIFFERS ' + line); else console.log('differs ' + line); }
      else if (d > PASS || dh) { noted.push(line); console.log('note ' + line + ' (add one line to the PR naming the differing regions)'); }
      else console.log('ok ' + line);
    }
  }
  await browser.close();
  if (PROBE) process.exit(failed.length ? 1 : 0);
  const real = failed.filter(l => manifest.find(e => l.startsWith(e.folder + ' ') && e.built));
  console.log(`app check: ${n} shots, ${failed.length} differ (${real.length} of them built), ${noted.length} noted`);
  process.exit(real.length ? 1 : 0);
})().catch(e => { console.error('app check stopped: ' + e.message); process.exit(1); });   // ends the browser too
