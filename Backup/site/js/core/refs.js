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

export function step(r, dir) {
  const i = BOOKS.findIndex((b) => b.id === r.b);
  const bk = BOOKS[i];
  if (dir < 0) {
    if (r.c > 1) return { b: r.b, c: r.c - 1 };
    return i > 0 ? { b: BOOKS[i - 1].id, c: BOOKS[i - 1].ch } : null;
  }
  if (r.c < bk.ch) return { b: r.b, c: r.c + 1 };
  return i < BOOKS.length - 1 ? { b: BOOKS[i + 1].id, c: 1 } : null;
}
