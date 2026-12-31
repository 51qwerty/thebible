// Every fetch of static data goes through here. Paths must match scripts/build.py.
import { fold } from './fold.js';
import { baseLang } from './lang.js';
import { books, parseOsis } from './refs.js';
import { chapterOf } from './text.js';
import { dataFetch, useItems } from './bundles.js';

const cache = new Map();
let M;
let BASE = '';

// Where the data/ files are fetched from. data/manifest.json and data/shell.json always come from next to the page (they
// are part of the app copy); every other data/ file comes from manifest.dataBase when the build set one (the bucket copy).
// Without dataBase (a local build) everything is relative to the page.
const OWN = new Set(['data/manifest.json', 'data/shell.json']);
export const dataUrl = (rel) => (BASE && rel.startsWith('data/') && !OWN.has(rel.split('?')[0]) ? BASE + rel : rel);

function getJSON(url) {
  if (!cache.has(url)) {
    cache.set(url, dataFetch(url).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return r.json();
    }).catch((e) => { cache.delete(url); throw e; }));
  }
  return cache.get(url);
}

export async function loadManifest() { M = await getJSON('data/manifest.json'); BASE = typeof M.dataBase === 'string' ? M.dataBase : ''; return M; }
export const manifest = () => M;
// What joins one part of the site to another (scripts/connections.py): null where the build has nothing.
export const getJoined = (name) => (M.connections ? getPacked(dataUrl(`data/connections/${name}.json.gz?v=${M.connections}`)).catch(() => null) : Promise.resolve(null));
useItems((id) => M?.items.find((i) => i.id === id));
export const item = (id) => M.items.find((i) => i.id === id);
export const itemsOf = (...types) => M.items.filter((i) => types.includes(i.type));
export const lexicon = (kind) => M.items.find((i) => i.type === 'lexicon' && i.kind === kind);
export const isText = (it) => !!it && ['bible', 'translation', 'original'].includes(it.type);
const url = (dir, id, file) => dataUrl(`data/${dir}/${id}/${file}?v=${item(id).h}`);
// A build made with --pack stores the large text shards (book text, footnotes, commentary chapters, concordance) as
// name.json.gz and says so in the item's features.packed; otherwise they are plain name.json. getPacked also accepts plain JSON.
const packed = (id) => !!item(id)?.features?.packed;
const shardFile = (id, name) => (packed(id) ? `${name}.gz` : name);
const getShard = (dir, id, name) => (packed(id) ? getPacked : getJSON)(url(dir, id, shardFile(id, name)));

// ---- Bible text -----------------------------------------------------------------------------------------------
export const hasBook = (id, b) => !!item(id)?.books?.includes(b);
export const getBook = (id, b) => (hasBook(id, b) ? getShard('text', id, `${b}.json`).catch(() => null) : Promise.resolve(null));
export async function getChapter(id, b, c) { return chapterOf(await getBook(id, b), c) || []; }
// Whether text `id` has a chapter 0 of book b (only Brenton's Sirach: the Prologue).
export const hasZero = (id, b) => !!item(id)?.features?.zero?.includes(b);
export const getRed = (id) => (item(id)?.features?.red ? getJSON(url('text', id, 'red.json')).catch(() => ({})) : Promise.resolve({}));
// Verses whose number in the text's own edition differs from the English one used by the site: { 'Ps.51.1': '51:1–3' }.
export const getNative = (id) => (item(id)?.features?.native ? getJSON(url('text', id, 'native.json')).catch(() => ({})) : Promise.resolve({}));
// Footnotes, headings, psalm titles and added words that a text's source file has, for one book.
export const getExtra = (id, b) => (item(id)?.features?.extra?.includes(b) ? getShard('text', id, `${b}.extra.json`).catch(() => ({})) : Promise.resolve({}));
export const getXrefs = (id, b) => (item(id)?.books?.includes(b) ? getJSON(url('xrefs', id, `${b}.json`)).catch(() => ({})) : Promise.resolve({}));
// Verses that point at a verse of book b ({ "c.v": [sources] }); see scripts/xrefs_index.py.
export const getCitedBy = (id, b) => (item(id)?.features?.cited?.includes(b) ? getPacked(url('xrefs', id, `by/${b}.json.gz`)).catch(() => ({})) : Promise.resolve({}));
// Groups of parallel passages (scripts/parallels.py); null when the file cannot be loaded.
export const getParallels = (id) => getJSON(url('parallels', id, 'groups.json')).catch(() => null);
// Verses (in Bible order) whose cross references include the verse `at`, also as part of a range.
export async function getIncoming(id, at) {
  const order = books().map((b) => b.id).filter((b) => item(id)?.books?.includes(b));
  const lists = await Promise.all(order.map((b) => getJSON(url('xrefs', id, `${b}.json`)).catch(() => null)));
  const covers = (s) => {
    if (!s.startsWith(`${at.b}.`)) return false;
    const r = parseOsis(s);
    const n = at.c * 1000 + at.v;
    return n >= r.c * 1000 + r.v && n <= (r.ec || r.c) * 1000 + (r.ve || r.v);
  };
  const place = (s) => { const r = parseOsis(s); return r.c * 1000 + r.v; };
  const refs = lists.flatMap((d) => Object.keys(d || {}).filter((from) => d[from].some(covers)).sort((a, z) => place(a) - place(z)));
  return { refs, failed: lists.filter((d) => !d).length };
}
export const getCommentary = (id, b, c) => (item(id)?.books?.includes(b) ? getShard('commentary', id, `${b}/${c}.json`).catch(() => []) : Promise.resolve([]));
export const getPlaces = (id) => getJSON(url('map', id, 'places.json')).catch(() => ({ places: [] }));
export const getJourneys = (id) => getJSON(url('map', id, 'journeys.json')).catch(() => ({ events: [], routes: [] })); // events and routes of the map (scripts/places_routes.py)
export const getRegion = (id, file) => getJSON(url('map', id, `regions/${file}`)).catch(() => null); // OpenBible's own outline for a region
export const getImages = (id) => (item(id)?.features?.images ? getJSON(url('manuscript', id, 'images.json')).catch(() => []) : Promise.resolve([]));

// What each manuscript reads in the verses of book b ({ "c.v": [[siglum, text]] }; scripts/cntr.py). A large book is
// stored a chapter at a time (the item's split names its chapters; scripts/build.py).
export const getReadings = (id, b, c) => {
  const it = item(id);
  if (!it?.features?.readings || !it.books.includes(b)) return Promise.resolve({});
  const chapters = it.split?.[b];
  if (chapters && !chapters.includes(c)) return Promise.resolve({});
  return getJSON(url('manuscript', id, chapters ? `readings/${b}/${c}.json` : `readings/${b}.json`));
};
// Translators' and study notes (scripts/studynotes.py): one gzipped file per book, and the articles they point to.
export const getNotes = (id, b) => getPacked(url('notes', id, `${b}.json.gz`));
export const getArticles = (id) => getPacked(url('notes', id, 'articles.json.gz'));
export const getArticleTitles = (id) => getJSON(url('notes', id, 'titles.json')); // { key: { title } }

// The Hebrew or Greek text that covers a book (OT -> Hebrew, NT -> Greek).
export const originalFor = (b) => itemsOf('original').find((i) => i.books.includes(b));
export async function originalVerse(ref) {
  const o = originalFor(ref.b);
  const ch = o ? await getChapter(o.id, ref.b, ref.c) : [];
  return Array.isArray(ch[ref.v - 1]) ? ch[ref.v - 1] : null;
}

// Word meanings, references and sentence trees for an original text (scripts/syntax.py), one chapter at a time.
export const syntaxOf = (text, b) => itemsOf('syntax').find((i) => i.text === text && i.books.includes(b));
export const getSyntax = (id, b, c) => getPacked(url('syntax', id, `${b}/${c}.json.gz`));

// A primer that explains the terms a word is parsed with: { aorist: [paragraph, ...] } (scripts/grammar.py).
export const grammarOf = (lang) => itemsOf('guide').find((i) => i.features?.grammar === lang);
export const getTerms = (id) => getJSON(url('lookup', id, 'terms.json'));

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
// { H1254: 'בָּרָא' }: the dictionary form of every number, for searching by it.
export function getLemmas(L) {
  const lex = lexicon('strongs');
  return lex ? getJSON(url('lex', lex.id, `lemma-${L}.json`)).catch(() => ({})) : Promise.resolve({});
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
  try { return (await getShard('conc', o.id, `${p.L}/${shard(p.n)}.json`))[p.id] || []; } catch { return []; }
}

// ---- Dictionary -----------------------------------------------------------------------------------------------
const dictOf = (id) => (id ? item(id) : itemsOf('lexicon').find((i) => i.kind === 'dictionary' && baseLang(i.lang) === 'en'));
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
  // A work whose headings have numbers ("666", "AD 70") keys them with the digits kept.
  const exact = d.features?.digits ? [String(word).toLowerCase().replace(/[^a-z0-9]/g, '')] : [];
  for (const f of new Set([...exact, ...forms(word)])) {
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

// ---- Word dictionaries for other languages (gzipped pieces, keyed by the first letters) ------------------------
export const wordDicts = (lang) => itemsOf('lexicon').filter((i) => i.features?.words && baseLang(i.lang) === baseLang(lang));

// The files are stored gzipped to save space; a server that unpacks them itself is fine too.
async function getPacked(u) {
  if (!cache.has(u)) {
    cache.set(u, dataFetch(u).then(async (r) => {
      if (!r.ok) throw new Error(`${r.status} ${u}`);
      const bytes = new Uint8Array(await r.arrayBuffer());
      if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return JSON.parse(new TextDecoder().decode(bytes));
      return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
    }).catch((e) => { cache.delete(u); throw e; }));
  }
  return cache.get(u);
}
const shardList = (id) => getJSON(url('dict', id, 'shards.json'));
const hex = (s) => [...s].map((c) => c.codePointAt(0).toString(16).padStart(4, '0')).join('-');
// The piece holding a key is the one with the longest prefix of it.
async function piece(id, part, key) {
  const prefixes = (await shardList(id))[part];
  const chars = [...key];
  for (let n = chars.length; n > 0; n--) {
    const p = chars.slice(0, n).join('');
    if (prefixes.includes(p)) return getPacked(url('dict', id, `${part}/${hex(p)}.json.gz`));
  }
  return {};
}
const own = (obj, k) => (Object.prototype.hasOwnProperty.call(obj, k) ? obj[k] : null);

// [{ head, text }] for a word met in a text. The build has worked out which headwords each word of the Bibles leads to;
// a Hebrew word is found by its Strong's numbers.
export async function lookupWord(word, dictId, strongs) {
  const d = item(dictId);
  const key = fold(word, baseLang(d?.lang));
  const spelled = String(word).toLowerCase();
  if (!d || !key || d.absent?.includes(spelled)) return [];
  let keys = [];
  const from = async (k) => own(await piece(d.id, 'f', k), k) || [];
  for (const k of strongs || []) keys.push(...(await from(k)));
  if (!keys.length) keys.push(...(await from(key))); // Strong's numbers, where given, are surer than the written form
  if (!keys.length) keys = [key];
  const out = [];
  for (const k of [...new Set(keys)].slice(0, 3)) {
    const all = own(await piece(d.id, 'e', k), k) || [];
    const same = all.filter(([head]) => head.toLowerCase() === spelled); // Deus, not Déu
    for (const [head, text] of same.length ? same : all) out.push({ head, text });
  }
  return out;
}
export async function wordPrefix(prefix, dictId) {
  const d = item(dictId);
  const p = fold(prefix, baseLang(d?.lang));
  if (!d || [...p].length < 2) return [];
  // Either one piece holds every key starting this way, or that range was split: then look in its first few parts.
  const narrower = (await shardList(d.id)).e.filter((x) => x.startsWith(p)).sort().slice(0, 4);
  const parts = await Promise.all([piece(d.id, 'e', p), ...narrower.map((x) => getPacked(url('dict', d.id, `e/${hex(x)}.json.gz`)))]);
  const found = Object.assign({}, ...parts);
  return Object.keys(found).filter((k) => k.startsWith(p)).sort().slice(0, 12).map((k) => found[k][0][0]);
}

// ---- secondary dictionaries (scripts/wiktionary.py; gzipped pieces keyed by the first letters) ------------------
async function wordPiece(id, part, key) {
  const prefixes = (await getJSON(url('words', id, 'shards.json')))[part];
  const chars = [...key];
  for (let n = chars.length; n > 0; n--) {
    const p = chars.slice(0, n).join('');
    if (prefixes.includes(p)) return getPacked(url('words', id, `${part}/${hex(p)}.json.gz`));
  }
  return {};
}
// -> { entries: [[headword, part of speech, [definitions]]], lemmas: [keys this form leads to] }
export async function getWordlist(id, key) {
  if (!key) return { entries: [], lemmas: [] };
  const [e, f] = await Promise.all([wordPiece(id, 'e', key), wordPiece(id, 'f', key)]);
  return { entries: own(e, key) || [], lemmas: (own(f, key) || []).filter((l) => l !== key) };
}

// ---- background texts, not Scripture (gzipped; scripts/build.py build_background) --------------------------------------
export const getBackground = (id, name) => getPacked(url('background', id, `${name}.json.gz`));

// ---- works made of whole articles (scripts/articles.py) -------------------------------------------------------
// [[headword, file, Strong's numbers, gloss]]; an article's number is its place in this list.
export const getArticleIndex = (id) => getPacked(url('articles', id, 'index.json.gz'));
export async function getArticle(id, file, n) {
  return (await getPacked(url('articles', id, `${String(file).padStart(3, '0')}.json.gz`)))[n] ?? null;
}

// ---- reading guides and fuller lexicons -----------------------------------------------------------------------
export const getGuide = (id, part = 'index') => getJSON(url('guide', id, `${part}.json`));
// Old words of the King James Version, by verse (scripts/oldwords.py): { 'Luke.2.49': [[words, heading, passages, meaning]] }.
export const getOldWords = (id) => getJSON(url('lookup', id, 'oldwords.json'));
export const getLexicaIndex = (id) => getJSON(url('lexica', id, '_index.json'));
// An article with no Strong's number is "X1", "X2" ... in the book's order (scripts/build.py, build_lexica).
export async function getLexica(id, sid) {
  const x = /^X(\d+)$/.exec(sid);
  const p = x ? { L: 'X', n: +x[1], id: sid } : parseStrongs(sid);
  if (!p) return null;
  try { return (await getJSON(url('lexica', id, `${p.L}/${shard(p.n)}.json`)))[p.id] || null; } catch (e) {
    if (String(e.message).startsWith('404')) return null; // no number in this range
    throw e;
  }
}

// ---- who's who (scripts/people.py) -------------------------------------------------------------------------------
const peopleFile = (id, file) => getPacked(url('people', id, file));
export const getPeopleIndex = (id) => peopleFile(id, 'index.json.gz');
export const getPeopleChapters = (id) => peopleFile(id, 'books.json.gz');
export async function getPerson(id, n) {
  return (await peopleFile(id, `${String(Math.floor(n / item(id).shard)).padStart(3, '0')}.json.gz`))[n] ?? null;
}

// ---- timeline (scripts/timeline.py) ------------------------------------------------------------------------------
export const getTimeline = (id) => getPacked(url('timeline', id, 'events.json.gz'));
export const getTimelineSources = (id) => getJSON(url('timeline', id, 'sources.json')); // { key: { name, item and head, or url } }
