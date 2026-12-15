// Search queries, without any page code so that node can test it (tests/search.test.mjs).
//
//   love faith        every word                       "in the beginning"  a phrase
//   love | faith      either (also: love OR faith)     love -hate          without a word
//   faith NEAR/5 love within 5 words of each other     war*                words beginning "war"
//   G26  H430         a Strong's number                lemma:ἀγαπάω        a dictionary form
//   form:ἠγάπησεν     this exact inflected form        morph:V-AAI         a morphology code
//                                                      (? is any one character, e.g. morph:V-?AI)
// A verse is a string or a list of tokens [text, post, strongs, morph, lemma] (core/text.js).
const norm = (s) => String(s).normalize('NFD').replace(/\p{M}/gu, '').replace(/[’‘ʼ`]/g, "'").toLowerCase();
const WORD = /([\p{L}\p{M}\p{N}][\p{L}\p{M}\p{N}'’‘ʼ`-]*)/u;
const esc = (s) => s.replace(/[.+^${}()|[\]\\]/g, '\\$&');
const strongsId = (s) => { const m = /^([hg])0*(\d+)[a-z]?$/i.exec(s); return m ? m[1].toUpperCase() + +m[2] : null; };

// The units of a verse: one per token or per word.
export function units(v) {
  if (Array.isArray(v)) {
    return v.map((t) => ({ text: t[0] + (t[1] || ''), w: norm(t[0]).replace(/[־]/g, ''), s: (t[2] || '').split(' ').filter(Boolean).map(strongsId), m: t[3] || '', l: t[4] ? norm(t[4]) : '' }));
  }
  const parts = String(v || '').split(WORD);
  const out = [];
  parts.forEach((p, j) => {
    if (j % 2) out.push({ text: p, w: norm(p), s: [], m: '', l: '' });
    else if (p) { if (out.length) out.at(-1).text += p; else out.push({ text: p, w: '', s: [], m: '', l: '', lead: true }); }
  });
  return out;
}

const wordMatcher = (term, whole) => {
  const t = norm(term);
  if (!whole) return (w) => w.includes(t.replace(/\*/g, ''));
  if (!t.includes('*')) return (w) => w === t;
  const re = new RegExp(`^${t.split('*').map(esc).join("[\\p{L}\\p{M}'-]*")}$`, 'u');
  return (w) => re.test(w);
};

// An atom becomes a function: units -> Set of unit indexes it covers (empty if it is not there).
function atom(text, whole) {
  let neg = false;
  if (text.length > 1 && text[0] === '-' && !text.startsWith('-"') ) { neg = true; text = text.slice(1); }
  else if (text.startsWith('-"')) { neg = true; text = text.slice(1); }
  let needsTokens = false;
  let fn;
  const key = /^(lemma|form|morph):(.+)$/i.exec(text);
  const q = /^"(.*?)"?$/.exec(text);
  if (key) {
    const [, k, val] = key;
    needsTokens = k.toLowerCase() !== 'form';
    if (k.toLowerCase() === 'morph') {
      const re = new RegExp(esc(val).replace(/\\?\?/g, '.').replace(/\*/g, '.*'), 'i');
      fn = (u) => u.map((x, i) => (x.m && re.test(x.m) ? i : -1)).filter((i) => i >= 0);
    } else {
      const f = wordMatcher(val, true);
      const pick = k.toLowerCase() === 'lemma' ? (x) => x.l : (x) => x.w;
      fn = (u) => u.map((x, i) => (pick(x) && f(pick(x)) ? i : -1)).filter((i) => i >= 0);
    }
  } else if (q) {
    const ws = q[1].split(WORD).filter((p, j) => j % 2).map(norm);
    const ms = ws.map((w) => wordMatcher(w, whole));
    fn = (u) => {
      const hit = [];
      for (let i = 0; i + ms.length <= u.length; i++) {
        if (ms.every((m, j) => u[i + j].w && m(u[i + j].w))) for (let j = 0; j < ms.length; j++) hit.push(i + j);
      }
      return hit;
    };
    if (!ms.length) fn = () => [];
  } else if (strongsId(text) && /^[hg]\d/i.test(text)) {
    const id = strongsId(text);
    needsTokens = true;
    fn = (u) => u.map((x, i) => (x.s.includes(id) ? i : -1)).filter((i) => i >= 0);
  } else {
    const f = wordMatcher(text.replace(/^[^\p{L}\p{N}*]+|[^\p{L}\p{N}*]+$/gu, ''), whole);
    fn = (u) => u.map((x, i) => (x.w && f(x.w) ? i : -1)).filter((i) => i >= 0);
  }
  return { neg, fn, needsTokens, text };
}

// Returns { test(verse) -> null | Set of unit indexes to mark, needsTokens, empty }.
export function compile(query, { whole = true } = {}) {
  const raw = String(query || '').match(/"[^"]*"?|-"[^"]*"?|\||[^\s|"]+/g) || [];
  const alts = [[]];
  for (const t of raw) {
    if (t === '|' || t === 'OR') alts.push([]); else alts.at(-1).push(t);
  }
  const alternatives = alts.filter((a) => a.length).map((a) => {
    // groups of atoms joined by NEAR/n; the groups are ANDed
    const groups = [];
    let join = null;
    for (const t of a) {
      const near = /^NEAR(?:\/(\d+))?$/.exec(t);
      if (near) { join = near[1] ? +near[1] : 5; continue; }
      const at = atom(t, whole);
      if (join && groups.length && !at.neg) groups.at(-1).push({ at, n: join }); else groups.push([{ at, n: 0 }]);
      join = null;
    }
    return groups;
  });
  const flat = alternatives.flat(2);
  const needsTokens = flat.some((x) => x.at.needsTokens);
  const run = (groups, u) => {
    const marks = new Set();
    for (const g of groups) {
      if (g[0].at.neg) { if (g[0].at.fn(u).length) return null; continue; }
      // positions of each member; every consecutive pair must have members within n of each other
      const sets = g.map((x) => x.at.fn(u));
      if (sets.some((s) => !s.length)) return null;
      let cur = sets[0];
      for (let k = 1; k < g.length; k++) {
        const n = g[k].n;
        cur = sets[k].filter((p) => cur.some((q) => Math.abs(p - q) <= n));
        if (!cur.length) return null;
      }
      if (g.length === 1) sets[0].forEach((i) => marks.add(i));
      else {
        // mark the positions that take part in a near pair
        for (let k = 0; k < g.length; k++) {
          const nb = (p) => (k > 0 ? sets[k - 1].some((q) => Math.abs(p - q) <= g[k].n) : true) && (k + 1 < g.length ? sets[k + 1].some((q) => Math.abs(p - q) <= g[k + 1].n) : true);
          sets[k].filter(nb).forEach((i) => marks.add(i));
        }
      }
    }
    return marks;
  };
  const positive = alternatives.filter((g) => g.some((x) => !x[0].at.neg));
  return {
    needsTokens,
    empty: !positive.length,
    test(v) {
      if (v == null || !positive.length) return null;
      const u = units(v);
      const tokens = Array.isArray(v);
      for (const g of positive) {
        if (!tokens && g.flat().some((x) => x.at.needsTokens)) continue;
        const m = run(g, u);
        if (m) return { marks: m, units: u };
      }
      return null;
    },
  };
}
