// The deployed build joins small data files into larger ones (scripts/bundle.py). The rest of the app keeps asking for the
// original addresses; dataFetch() answers them from the bundle. Items without "bundles" in the manifest are fetched as before.
let lookup = () => null; // id -> manifest entry
export const useItems = (fn) => { lookup = fn; };

const DATA = /^(.*?data\/([^/?]+)\/([^/?]+)\/)([^?]+)(\?.*)?$/; // prefix, dir, id, path in the item, ?v=
const indexes = new Map();
const blobs = new Map(); // the few bundles read last
const KEEP = 8;

function once(map, url, read) {
  if (!map.has(url)) {
    map.set(url, fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return read(r);
    }).catch((e) => { map.delete(url); throw e; }));
  }
  return map.get(url);
}

async function locate(url) {
  const m = DATA.exec(url);
  const it = m && lookup(m[3]);
  if (!it?.bundles?.includes(m[2])) return null;
  const listUrl = `${m[1]}_bundles.json?v=${it.h}`;
  const list = await once(indexes, listUrl, (r) => r.json());
  if (!Object.prototype.hasOwnProperty.call(list.f, m[4])) return null; // a file that was left on its own
  const [n, start, length] = list.f[m[4]];
  const [name, hash] = list.b[n];
  return { listUrl, url: `${m[1]}_b/${name}?v=${hash}`, start, length };
}

// Like fetch(url), for data files.
export async function dataFetch(url) {
  const at = await locate(url);
  if (!at) return fetch(url);
  const got = once(blobs, at.url, (r) => r.arrayBuffer());
  const bytes = await got;
  blobs.delete(at.url);
  blobs.set(at.url, got); // most recently used last
  while (blobs.size > KEEP) blobs.delete(blobs.keys().next().value);
  return new Response(bytes.slice(at.start, at.start + at.length));
}

// The addresses that are really requested for `url`: what must be stored for it to work offline.
export async function realUrls(url) {
  const at = await locate(url);
  return at ? [at.listUrl, at.url] : [url];
}
