// Fetches static JSON files and caches them. Every path here must match scripts/build_data.py.
const cache = new Map();
let manifest;

function getJSON(url) {
  if (!cache.has(url)) {
    cache.set(url, fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return r.json();
    }).catch((e) => { cache.delete(url); throw e; }));
  }
  return cache.get(url);
}

export async function loadManifest() {
  return (manifest ??= await getJSON('data/manifest.json'));
}

export async function getChapter(versionId, book, chapter) {
  const v = manifest.versions.find((x) => x.id === versionId);
  const data = await getJSON(`data/bibles/${v.lang}/${v.id}/${book}.json?v=${v.h}`);
  return data.c[chapter - 1] || [];
}

export async function getStrongs(ref) {
  const m = /^([hg])0*(\d+)$/i.exec(ref.trim());
  if (!m || !manifest.strongs) return null;
  const letter = m[1].toUpperCase();
  const n = Number(m[2]);
  const shard = String(Math.floor((n - 1) / manifest.strongs.shard)).padStart(3, '0');
  try {
    const data = await getJSON(`data/strongs/${letter}/${shard}.json?v=${manifest.build}`);
    return data[letter + n] || null;
  } catch { return null; }
}

export async function getWebster(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, '');
  if (!w || !manifest.webster) return null;
  // Try the word, then simple de-inflections (KJV uses -eth, -est, -ed, -ing, plurals).
  const forms = [w, w.replace(/ies$/, 'y'), w.replace(/(eth|est|es|s|ed|ing|ly)$/, ''), w.replace(/(ed|ing)$/, 'e')];
  for (const f of new Set(forms)) {
    if (!f) continue;
    try {
      const shard = await getJSON(`data/webster/${(f + '__').slice(0, 2)}.json?v=${manifest.build}`);
      if (shard[f]) return { word: f, text: shard[f] };
    } catch { /* shard not built for this prefix */ }
  }
  return null;
}
