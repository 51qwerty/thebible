// Passage references. Internal form: { b: 'John', c: 3, v: 16, ve?: 18 } using OSIS book ids.
let BOOKS = [];
export const setBooks = (b) => { BOOKS = b; };
export const books = () => BOOKS;
export const bookOf = (id) => BOOKS.find((b) => b.id === id);
const key = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const ALIAS = { jn: 'John', mt: 'Matt', mk: 'Mark', lk: 'Luke', rm: 'Rom', php: 'Phil', phm: 'Phlm', ps: 'Ps', psalm: 'Ps', gn: 'Gen', ex: 'Exod', dt: 'Deut' };

export function findBook(s) {
  const k = key(s);
  if (!k) return null;
  return BOOKS.find((x) => key(x.id) === k || key(x.name) === k)
    ?? BOOKS.find((x) => x.id === ALIAS[k])
    ?? BOOKS.find((x) => key(x.name).startsWith(k) || key(x.id).startsWith(k))
    ?? null;
}

export function parseRef(text) {
  const m = /^\s*((?:[1-3]\s*)?[A-Za-z][A-Za-z ]*?)\.?\s*(\d+)?(?:\s*[:.]\s*(\d+))?(?:\s*[-–]\s*(\d+))?\s*$/.exec(text || '');
  const b = m && findBook(m[1]);
  if (!b) return null;
  const c = Math.min(Math.max(+m[2] || 1, 1), b.ch);
  return { b: b.id, c, v: m[3] ? +m[3] : null, ve: m[4] ? +m[4] : undefined };
}

export function parseOsis(s) {
  const [a, z] = String(s).split('-');
  const [b, c, v] = a.split('.');
  let ve;
  if (z) { const n = +z.split('.').pop(); if (n && n !== +v) ve = n; }
  return { b, c: +c, v: +v, ve };
}

export function fmtRef(r) {
  const b = bookOf(r.b);
  return `${b ? b.name : r.b} ${r.c}${r.v ? `:${r.v}${r.ve ? `-${r.ve}` : ''}` : ''}`;
}
export const osisKey = (r) => `${r.b}.${r.c}.${r.v}`;

// The chapter before (dir -1) or after (dir 1) `r`. Books for which has(id) is false are passed over.
export function step(r, dir, has = () => true) {
  const i = BOOKS.findIndex((b) => b.id === r.b);
  if (dir < 0 ? r.c > 1 : r.c < BOOKS[i]?.ch) return { b: r.b, c: r.c + dir };
  for (let k = i + dir; k >= 0 && k < BOOKS.length; k += dir) {
    if (has(BOOKS[k].id)) return { b: BOOKS[k].id, c: dir < 0 ? BOOKS[k].ch : 1 };
  }
  return null;
}
