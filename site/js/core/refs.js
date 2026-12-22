// Passage references. Internal form: { b: 'John', c: 3, v: 16, ve?: 18 } using OSIS book ids.
let BOOKS = [];
export const setBooks = (b) => { BOOKS = b; };
export const books = () => BOOKS;
export const bookOf = (id) => BOOKS.find((b) => b.id === id);
const key = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const ALIAS = {
  jn: 'John', jhn: 'John', mt: 'Matt', mk: 'Mark', mrk: 'Mark', lk: 'Luke', rm: 'Rom', php: 'Phil', phm: 'Phlm', ps: 'Ps', psalm: 'Ps',
  gn: 'Gen', ex: 'Exod', dt: 'Deut', jdg: 'Judg', jud: 'Jude', ezk: 'Ezek', jas: 'Jas', sos: 'Song', sng: 'Song', songofsongs: 'Song',
  canticles: 'Song', revelations: 'Rev',
};
const ORDINAL = { '1st': 1, '2nd': 2, '3rd': 3, first: 1, second: 2, third: 3, i: 1, ii: 2, iii: 3 };

export function findBook(s) {
  const k = key(s);
  if (!k) return null;
  return BOOKS.find((x) => key(x.id) === k || key(x.name) === k)
    ?? BOOKS.find((x) => x.id === ALIAS[k])
    ?? BOOKS.find((x) => key(x.name).startsWith(k) || key(x.id).startsWith(k))
    ?? null;
}

// What a person types: "John 3:16", "john 3 16", "1st Corinthians 13", "Jude 5". Of a list only the first reference
// is used, and of a range running into another chapter only its start. Returns null if it cannot be read.
export function parseRef(text) {
  const one = String(text || '').split(/[;,]/)[0]
    .replace(/^\s*(1st|2nd|3rd|first|second|third|iii|ii|i)\s+/i, (_, o) => `${ORDINAL[o.toLowerCase()]} `);
  // "John 3:16-4:2": a range that ends in a later chapter. Kept as { c, v, ec, ve }.
  const x = /^(.*?\d+(?:\s*[:.]\s*|\s+)\d+)\s*[-–]\s*(\d+)\s*[:.]\s*(\d+)\s*$/.exec(one);
  if (x) {
    const a = parseRef(x[1]);
    const ec = +x[2];
    const bk = a && findBook(a.b);
    if (a?.v && bk && ec > a.c && ec <= bk.ch) return { ...a, ec, ve: +x[3] };
    return a;
  }
  const m = /^\s*((?:[1-3]\s*)?[A-Za-z][A-Za-z ]*?)\.?\s*(?:(\d+)(?:(?:\s*[:.]\s*|\s+)(\d+))?(?:\s*[-–]\s*(\d*))?)?\s*$/.exec(one);
  const b = m && findBook(m[1]);
  if (!b) return null;
  let c = m[2] ? +m[2] : 1;
  let v = m[3] ? +m[3] : null;
  let ve = m[4] ? +m[4] : undefined;
  // A book with one chapter is cited by verse: "Jude 5". ("Jude 1" stays the whole chapter.)
  if (b.ch === 1 && v == null && (c > 1 || ve)) { v = c; c = 1; }
  if (c < firstChapter(b) || c > b.ch) return null;
  if (v == null) ve = undefined;
  return { b: b.id, c, v, ve };
}

// Chapter 0 exists only in the books the manifest marks with `zero` (the texts that have one: Sirach's Prologue in Brenton).
// With `has(id, 0)` a caller can ask whether the texts it shows have it.
export const firstChapter = (b, has = () => true) => (b?.zero?.length && has(b.id, 0) ? 0 : 1);
export const validChapter = (r) => { const b = bookOf(r?.b); return !!b && Number.isInteger(r.c) && r.c >= firstChapter(b) && r.c <= b.ch; };

export function parseOsis(s) {
  const [a, z] = String(s).split('-');
  const [b, c, v] = a.split('.');
  const r = { b, c: +c, v: +v, ve: undefined };
  if (z) {
    const end = z.split('.').map(Number).filter((n) => !Number.isNaN(n)); // "Gen.1.3" or just "3"
    const n = end.at(-1);
    const ec = end.length > 1 ? end.at(-2) : r.c;
    if (ec > r.c) Object.assign(r, { ec, ve: n }); // ends in a later chapter
    else if (n && n !== r.v) r.ve = n;
  }
  return r;
}

export function fmtRef(r) {
  const b = bookOf(r.b);
  return `${b ? b.name : r.b} ${r.c}${r.v ? `:${r.v}${r.ve ? `-${r.ec ? `${r.ec}:` : ''}${r.ve}` : ''}` : ''}`;
}
export const osisKey = (r) => `${r.b}.${r.c}.${r.v}`;

// The chapter before (dir -1) or after (dir 1) `r`. Books for which has(id) is false are passed over; has(id, 0) says
// whether chapter 0 of a book is shown (it is only stepped into then).
export function step(r, dir, has = () => true) {
  const i = BOOKS.findIndex((b) => b.id === r.b);
  if (dir < 0 ? r.c > firstChapter(BOOKS[i], has) : r.c < BOOKS[i]?.ch) return { b: r.b, c: r.c + dir };
  for (let k = i + dir; k >= 0 && k < BOOKS.length; k += dir) {
    if (has(BOOKS[k].id)) return { b: BOOKS[k].id, c: dir < 0 ? BOOKS[k].ch : firstChapter(BOOKS[k], has) };
  }
  return null;
}
