// Every fetch of static data goes through here. Paths must match scripts/build.py.
const cache = new Map();
let M;

function getJSON(url) {
  if (!cache.has(url)) {
    cache.set(url, fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return r.json();
    }).catch((e) => { cache.delete(url); throw e; }));
  }
  return cache.get(url);
}

export async function loadManifest() { return (M = await getJSON('data/manifest.json')); }
export const manifest = () => M;
export const item = (id) => M.items.find((i) => i.id === id);
export const itemsOf = (...types) => M.items.filter((i) => types.includes(i.type));
export const lexicon = (kind) => M.items.find((i) => i.type === 'lexicon' && i.kind === kind);
export const isText = (it) => !!it && ['bible', 'translation', 'original'].includes(it.type);
const url = (dir, id, file) => `data/${dir}/${id}/${file}?v=${item(id).h}`;

// ---- Bible text -----------------------------------------------------------------------------------------------
export const hasBook = (id, b) => !!item(id)?.books?.includes(b);
export const getBook = (id, b) => (hasBook(id, b) ? getJSON(url('text', id, `${b}.json`)).catch(() => null) : Promise.resolve(null));
export async function getChapter(id, b, c) { return (await getBook(id, b))?.c[c - 1] || []; }
export const getRed = (id) => (item(id)?.features?.red ? getJSON(url('text', id, 'red.json')).catch(() => ({})) : Promise.resolve({}));
// Verses whose number in the text's own edition differs from the English one used by the site: { 'Ps.51.1': '51:1–3' }.
export const getNative = (id) => (item(id)?.features?.native ? getJSON(url('text', id, 'native.json')).catch(() => ({})) : Promise.resolve({}));
export const getXrefs = (id, b) => (item(id)?.books?.includes(b) ? getJSON(url('xrefs', id, `${b}.json`)).catch(() => ({})) : Promise.resolve({}));
export const getCommentary = (id, b, c) => (item(id)?.books?.includes(b) ? getJSON(url('commentary', id, `${b}/${c}.json`)).catch(() => []) : Promise.resolve([]));
export const getPlaces = (id) => getJSON(url('map', id, 'places.json')).catch(() => ({ places: [] }));
export const getImages = (id) => (item(id)?.features?.images ? getJSON(url('manuscript', id, 'images.json')).catch(() => []) : Promise.resolve([]));

// The Hebrew or Greek text that covers a book (OT -> Hebrew, NT -> Greek).
export const originalFor = (b) => itemsOf('original').find((i) => i.books.includes(b));
export async function originalVerse(ref) {
  const o = originalFor(ref.b);
  const ch = o ? await getChapter(o.id, ref.b, ref.c) : [];
  return Array.isArray(ch[ref.v - 1]) ? ch[ref.v - 1] : null;
}

// ---- Strong's -------------------------------------------------------------------------------------------------
const SH = 100;
const shard = (n) => String(Math.floor((n - 1) / SH)).padStart(3, '0');
export const parseStrongs = (s) => {
  const m = /^([hg])0*(\d+)$/i.exec(String(s).trim());
  return m ? { L: m[1].toUpperCase(), n: +m[2], id: m[1].toUpperCase() + +m[2] } : null;
};

export async function getStrongs(ref) {
  const lex = lexicon('strongs');
  const p = parseStrongs(ref);
  if (!lex || !p) return null;
  try { return (await getJSON(url('lex', lex.id, `${p.L}/${shard(p.n)}.json`)))[p.id] || null; } catch { return null; }
}
export function getGlosses(L) {
  const lex = lexicon('strongs');
  return lex ? getJSON(url('lex', lex.id, `gloss-${L}.json`)).catch(() => ({})) : Promise.resolve({});
}

// A crude stem used on both sides of a comparison ("created" and "create" both become "creat").
// A suffix is only removed when at least three letters remain, so "thing" is not confused with "the".
export const stem = (w) => {
  let x = String(w).toLowerCase().replace(/[^a-z]/g, '');
  for (const re of [/ies$/, /(ing|ed|eth|est|es|s|ly)$/, /e$/, /(.)\1$/]) {
    const y = x.replace(re, re.source.startsWith('ies') ? 'y' : re.source.startsWith('(.)') ? '$1' : '');
    if (y.length >= 3) x = y;
  }
  return x;
};

// English word forms to try: "created" -> created, create; "heavens" -> heavens, heaven.
export function forms(word) {
  const w = String(word).toLowerCase().replace(/[^a-z]/g, '');
  const out = new Set([w]);
  for (const [re, rep] of [[/ies$/, 'y'], [/ied$/, 'y'], [/(eth|est|es|s|ed|ing|ly)$/, ''], [/(ed|ing)$/, 'e'], [/(.)\1(ed|ing)$/, '$1']]) {
    if (re.test(w)) out.add(w.replace(re, rep));
  }
  return [...out].filter((x) => x.length > 1);
}

// Strong's numbers whose KJV usage includes this English word (candidates, not proof). Primary renderings
// come first; renderings that only appear in parentheses ("God (gods)") come last.
export async function reverse(word) {
  const lex = lexicon('strongs');
  const strong = new Set();
  const weak = new Set();
  if (!lex) return [];
  for (const f of forms(word)) {
    try {
      for (const i of (await getJSON(url('lex', lex.id, `rev/${f.slice(0, 2)}.json`)))[f] || []) (i[0] === '~' ? weak.add(i.slice(1)) : strong.add(i));
    } catch { /* none */ }
  }
  return [...strong, ...[...weak].filter((i) => !strong.has(i))];
}

export async function getConcordance(strongsId) {
  const p = parseStrongs(strongsId);
  const o = p && itemsOf('original').find((i) => i.lang === (p.L === 'H' ? 'he' : 'grc') && i.features?.conc);
  if (!o) return null;
  try { return (await getJSON(url('conc', o.id, `${p.L}/${shard(p.n)}.json`)))[p.id] || []; } catch { return []; }
}

// ---- Dictionary -----------------------------------------------------------------------------------------------
const dictOf = (id) => (id ? item(id) : itemsOf('lexicon').find((i) => i.kind === 'dictionary'));
// Shards are keyed by the first two letters; very common prefixes were split by three letters at build time.
const dictKey = (d, w) => {
  const k = `${w}__`.slice(0, 2);
  return d.features?.split?.includes(k) ? `${w}___`.slice(0, 3) : k;
};
// [[heading, key]] for a work whose headings can be several words.
export const dictionaryIndex = (dictId) => getJSON(url('dict', dictId, '_index.json'));
export async function getDictionary(word, dictId) {
  const d = dictOf(dictId);
  if (!d) return null;
  for (const f of forms(word)) {
    try {
      const s = await getJSON(url('dict', d.id, `${dictKey(d, f)}.json`));
      if (s[f]) return { word: f, text: s[f], source: d.name };
    } catch { /* shard missing */ }
  }
  return null;
}
export async function dictionaryPrefix(prefix, dictId) {
  const d = dictOf(dictId);
  const p = String(prefix).toLowerCase().replace(/[^a-z]/g, '');
  if (!d || p.length < 2 || (d.features?.split?.includes(p.slice(0, 2)) && p.length < 3)) return [];
  try { return Object.keys(await getJSON(url('dict', d.id, `${dictKey(d, p)}.json`))).filter((k) => k.startsWith(p)).sort().slice(0, 30); } catch { return []; }
}
