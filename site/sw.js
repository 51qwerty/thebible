// Offline support.
// The app (pages, scripts, styles, icons and data/manifest.json) is stored as one complete copy per version, listed
// in data/shell.json by scripts/build.py. Opening a page while online first checks that list and, after a deploy,
// downloads the whole new copy before using it, so old scripts are never mixed with new ones or with new data.
// Data files carry ?v=<hash>, so they never change under the same URL: cache first, stored as they are read.
// The app (pages, scripts, manifest) comes from the page's own origin; the hash-named data files may come from another
// origin (the bucket, manifest.dataBase). They are public, need no cookies, and are stored the same way.
// Production (/) and stage (/stage/, or earlier /staging/) share one origin: each has its own worker and its own caches.
const SCOPE = new URL(self.registration.scope).pathname;
const STAGE = /\/stage(?:ing)?\/$/.test(SCOPE);
const SUFFIX = STAGE ? '-stage' : '';
const DATA = `thebible-4${SUFFIX}`; // the name earlier workers used, so data already stored is kept
const APP = 'thebible-app-'; // + version + SUFFIX
const LIST = new URL('data/shell.json', self.registration.scope).href;
// On a developer's machine files change without a rebuild, so there the stored copy is only for offline use.
const DEV = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
const mine = (key) => key.startsWith('thebible-') && key.endsWith('-stage') === STAGE;
const immutable = (u) => u.pathname.includes('/data/') && u.search.startsWith('?v=');
// The production worker's scope also covers /staging/; leave those requests to the stage worker.
const foreign = (u) => !STAGE && /^(?:stage|staging)\//.test(u.pathname.slice(SCOPE.length)) && u.origin === location.origin;
const crossData = (u) => u.origin !== location.origin && u.protocol === 'https:' && immutable(u); // a data file on the bucket
const ours = (u) => crossData(u) || (u.origin === location.origin && u.pathname.startsWith(SCOPE) && !foreign(u));

// ---- the app copy ------------------------------------------------------------------------------------------
// The list itself is stored last, so a cache that has it is complete.
async function appCache() {
  for (const name of (await caches.keys()).filter((k) => mine(k) && k.startsWith(APP)).reverse()) {
    const cache = await caches.open(name);
    if (await cache.match(LIST)) return { name, cache };
  }
  return null;
}
const appFile = async (file) => (await appCache())?.cache.match(new URL(file, self.registration.scope).href, { ignoreVary: true });

// Cloudflare redirects /index.html to /. A stored response marked "redirected" may not answer a page load, so copy it.
const plain = (res) => (res.redirected ? new Response(res.body, { status: res.status, statusText: res.statusText, headers: res.headers }) : res);
async function get(url, ms) {
  const res = await fetch(url, { cache: 'no-cache', signal: AbortSignal.timeout(ms) });
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  return plain(res);
}
async function download(listMs, fileMs) {
  const list = await (await get(LIST, listMs)).text();
  const { version, files } = JSON.parse(list);
  const name = `${APP}${version}${SUFFIX}`;
  if ((await appCache())?.name === name) return;
  const got = await Promise.all(files.map(async (f) => {
    const url = new URL(f, self.registration.scope).href;
    return [url, await get(url, fileMs)];
  }));
  // A deploy that landed while we were downloading would leave a mixture: try again next time.
  if ((await (await get(LIST, listMs)).json()).version !== version) throw new Error('the site changed during download');
  const cache = await caches.open(name);
  await Promise.all(got.map(([url, res]) => cache.put(url, res)));
  await cache.put(LIST, new Response(list));
  const old = (await caches.keys()).filter((k) => mine(k) && k.startsWith(APP) && k !== name);
  await Promise.all(old.map((k) => caches.delete(k)));
}
let updating = null;
function update(listMs = 4000, fileMs = 15000) {
  updating ||= download(listMs, fileMs).finally(() => { updating = null; });
  return updating;
}

// ---- answering requests ------------------------------------------------------------------------------------
// Data files: cache first. Storing a new version of a file drops the old one.
async function dataFile(req, e) {
  const cache = await caches.open(DATA);
  const hit = await cache.match(req, { ignoreVary: true });
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) {
    const copy = res.clone();
    e.waitUntil(cache.delete(req, { ignoreSearch: true }).then(() => cache.put(req, copy)).catch(() => {})); // e.g. storage full
  }
  return res;
}
// Anything else: from the network, else whatever is stored.
async function networkFirst(req, file, e) {
  const cache = await caches.open(DATA);
  try {
    const res = plain(await fetch(req, { cache: 'no-cache' }));
    if (res.ok) e.waitUntil(cache.put(req, res.clone()).catch(() => {}));
    return res;
  } catch (err) {
    const hit = (await appFile(file)) || (await cache.match(req));
    if (hit) return hit;
    throw err;
  }
}
async function appFirst(req, file, e) {
  if (DEV) return networkFirst(req, file, e);
  // A page being opened is the one moment to move to a new version: everything it then asks for comes from that copy.
  if (req.mode === 'navigate') await update().catch(() => {}); // offline or half deployed: keep the copy we have
  return (await appFile(file)) || networkFirst(req, file, e);
}

self.addEventListener('install', (e) => e.waitUntil(update(30000, 30000).then(() => self.skipWaiting())));
self.addEventListener('activate', (e) => e.waitUntil(
  caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => mine(k) && k !== DATA && !k.startsWith(APP)).map((k) => caches.delete(k))))
    .then(() => self.clients.claim())));
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || foreign(u)) return;
  if (crossData(u)) { e.respondWith(dataFile(e.request, e)); return; }
  if (u.origin !== location.origin) return;
  if (u.pathname.endsWith('/build-info.json')) return; // always live
  const file = u.pathname.slice(SCOPE.length) || 'index.html';
  e.respondWith(immutable(u) ? dataFile(e.request, e) : appFirst(e.request, file, e));
});
// A page that opened before this worker was in control sends the addresses it has read, so they work offline too.
self.addEventListener('message', (e) => {
  if (!Array.isArray(e.data?.keep)) return;
  const urls = e.data.keep.map((s) => new URL(s)).filter((u) => ours(u) && immutable(u));
  e.waitUntil(Promise.all(urls.map((u) => dataFile(new Request(u.href, { cache: 'force-cache' }), e).catch(() => {}))));
});
