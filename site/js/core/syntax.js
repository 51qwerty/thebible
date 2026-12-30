// The published word data of an original text (scripts/syntax.py). A word is 0 (nothing for it) or [meaning, ends, subject, refers].
// A tree is [category, child, ...]; a child is a tree, a word's place in the sentence, or [place, part] for part of a word.
export const PARTS = ' · '; // between the meanings of the parts of one Hebrew word

// The published meaning of a word of the text, or '' when there is none.
export function meaning(w, part = null) {
  const m = (w && w[0]) || '';
  if (!Array.isArray(m)) return m;
  return part === null ? m.filter(Boolean).join(PARTS) : m[part] || '';
}

// Part n of a word as it is written: `ends` says how many letters come before the end of each part. A letter keeps the
// points and accents that follow it.
export function written(text, ends, n) {
  if (!ends) return text;
  const letters = text.match(/\p{L}\P{L}*/gu) || [];
  return letters.slice(n ? ends[n - 1] : 0, ends[n]).join('');
}

// '3.16.4' or 'Gen.3.16.4' -> { b, c, v, i }
export function address(t, book) {
  const p = t.split('.');
  const [c, v, i] = p.slice(-3).map(Number);
  return { b: p.length === 4 ? p[0] : book, c, v, i };
}

// The places of a sentence's words: slices [[chapter, verse, first word, number]] -> [{ c, v, i }]
export const places = (slices) => slices.flatMap(([c, v, first, n]) => Array.from({ length: n }, (_, k) => ({ c, v, i: first + k })));
export const covers = (slices, c, v) => slices.some((s) => s[0] === c && s[1] === v);

const ROLES = new Set(['S', 'V', 'VC', 'O', 'O2', 'IO', 'P', 'PP', 'ADV']);
const isTree = (x) => Array.isArray(x) && typeof x[0] === 'string';
export const leaves = (t) => (isTree(t) ? t.slice(1).flatMap(leaves) : [t]);
const hasClause = (t) => isTree(t) && t.slice(1).some((x) => isTree(x) && (x[0] === 'CL' || hasClause(x)));

// The clauses of a sentence, for an outline: [{ rows: [{ role, words, inner }] }]. A clause made of clauses is not a step of
// its own; words that only join clauses are a row without a role. `inner` is the outline of the clauses inside a part, and
// `words` are then the words of that part that stand outside them.
export function outline(tree) {
  const out = [];
  let open = null;
  const row = (role, words, inner = []) => {
    if (!open) out.push(open = { rows: [] });
    open.rows.push({ role, words, inner });
  };
  const inside = (t) => { // -> [the words outside, the clauses inside]
    if (!isTree(t)) return [[t], []];
    if (t[0] === 'CL') return [[], outline(t)];
    const found = t.slice(1).map(inside);
    return [found.flatMap((x) => x[0]), found.flatMap((x) => x[1])];
  };
  const clause = (t) => {
    const kids = t.slice(1);
    const own = t[0] === 'CL' && kids.some((k) => isTree(k) && ROLES.has(k[0]));
    if (own && open?.rows.some((r) => r.role)) open = null; // a new clause; joining words before it stay with it
    for (const k of kids) {
      if (isTree(k) && k[0] === 'CL') { if (open?.rows.some((r) => r.role)) open = null; clause(k); } else if (isTree(k) && !ROLES.has(k[0]) && hasClause(k)) clause(k);
      else if (isTree(k)) {
        const [words, inner] = inside(k);
        row(ROLES.has(k[0]) ? k[0] : '', words, inner);
      } else {
        if (!own && open?.rows.some((r) => r.role)) open = null;
        const last = open?.rows.at(-1);
        if (last && !last.role && !last.inner.length) last.words.push(k); else row('', [k]);
      }
    }
  };
  clause(tree);
  return out;
}
