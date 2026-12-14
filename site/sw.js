// Offline support. Data files carry ?v=<hash>, so they never change under the same URL: cache first.
// Pages, scripts and the manifest are network first, falling back to the cache when offline.
// Production (/repo/) and stage (/repo/staging/) share one origin: each has its own worker and its own cache.
const SCOPE = new URL(self.registration.scope).pathname;
const STAGE = SCOPE.endsWith('/staging/');
const CACHE = `thebible-4${STAGE ? '-stage' : ''}`;
const mine = (key) => key.startsWith('thebible-') && key.endsWith('-stage') === STAGE;
const immutable = (u) => u.pathname.includes('/data/') && u.search.startsWith('?v=');
// The production worker's scope also covers /staging/; leave those requests to the stage worker.
const foreign = (u) => !STAGE && u.pathname.startsWith(`${SCOPE}staging/`);

async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) cache.put(req, res.clone());
  return res;
}
async function networkFirst(req) {
  const cache = await caches.open(CACHE);
  try {
    const res = await fetch(req, { cache: 'no-cache' }); // always revalidate, so an updated site is never served stale
    if (res.ok) cache.put(req, res.clone());
    return res;
  } catch (err) {
    const hit = await cache.match(req);
    if (hit) return hit;
    throw err;
  }
}
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(
  caches.keys().then((ks) => Promise.all(ks.filter((k) => mine(k) && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || foreign(u)) return;
  if (u.pathname.endsWith('/build-info.json')) return; // always live
  e.respondWith(immutable(u) ? cacheFirst(e.request) : networkFirst(e.request));
});
