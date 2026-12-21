// Bump the shell version whenever a shell asset changes.
const CACHE_PREFIX = '__APP_SLUG__-shell-';
const CACHE_NAME = CACHE_PREFIX + 'v0.1.0';
const PRECACHE = [
  '/', '/index.html', '/app.css', '/app.js', '/manifest.webmanifest', '/sw.js',
  '/vendor/htm-preact-3.1.1.module.js', '/design/tokens/tokens.css', '/design/tokens/__APP_SLUG__-tokens.css',
  '/design/fonts/inter-latin-400-normal.woff2',
  '/design/fonts/inter-latin-500-normal.woff2',
  '/design/fonts/inter-latin-600-normal.woff2',
  '/design/fonts/geist-mono-latin-400-normal.woff2',
  '/design/fonts/geist-mono-latin-500-normal.woff2',
  '/design/app-icon/icon-180.png', '/design/app-icon/icon-192.png', '/design/app-icon/icon-512.png',
];
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    // Design icons arrive later; their absence must not prevent offline shell installation.
    await Promise.all(PRECACHE.map(async path => {
      const response = await fetch(path, { cache: 'reload' });
      if (response.ok) await cache.put(path, response);
      else if (!path.startsWith('/design/app-icon/')) throw new Error(`Missing shell asset: ${path}`);
    }));
  })());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin ||
      url.search || !PRECACHE.includes(url.pathname)) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    try {
      const response = await fetch(event.request);
      if (!response.ok) throw new Error('Shell fetch failed');
      await cache.put(url.pathname, response.clone());
      return response;
    } catch (_) {
      return (await cache.match(url.pathname)) || Response.error();
    }
  })());
});
