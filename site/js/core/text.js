// A verse is either a string or a list of tokens [text, post, strongs, morph, lemma].
export const WORD = /([\p{L}\p{M}][\p{L}\p{M}’'-]*)/u;
export const MAQAF = '\u05be';
export const isTokens = (v) => Array.isArray(v);
export const plain = (v) => (isTokens(v)
  ? v.map((t) => t[0] + (t[1] || '') + (t[1] && t[1].endsWith(MAQAF) ? '' : ' ')).join('').trim()
  : v || '');

// ---- search ---------------------------------------------------------------------------------------------------------
// Case, accents, Hebrew points and Greek breathings never prevent a match. Folding is done one character at a time, so
// that a match can be traced back to the original text. "/" marks a morpheme break in one Hebrew text.
// The scripts of India and South-East Asia write their vowels as combining marks, so those are kept: without them
// Hindi "day" (din) would find "gift" (dan). Only the dot that marks a borrowed sound (nukta) is dropped, as many leave it out.
const VOWEL_MARKS = /[\u0900-\u109f\u1780-\u17ff]/;
const NUKTA = /[\u093c\u09bc\u0a3c\u0abc\u0b3c\u0cbc]/;
const dropMark = (m) => (VOWEL_MARKS.test(m) && !NUKTA.test(m) ? m : '');
const folds = new Map();
function foldChar(ch) {
  let f = folds.get(ch);
  if (f === undefined) {
    f = ch.normalize('NFD').replace(/[\p{M}\p{Cf}/]/gu, dropMark).normalize('NFC').toLowerCase()
      .replace(/[’‘ʼ᾽᾿]/g, "'").replace(/ς/g, 'σ').replaceAll(MAQAF, ' ')
      .replace(/\u0671/g, '\u0627').replace(/\u0640/g, ''); // Arabic: alef wasla is typed as a plain alef; tatweel is only for looks
    folds.set(ch, f);
  }
  return f;
}
export function foldText(s) {
  let out = '';
  for (const ch of String(s)) out += foldChar(ch);
  return out;
}

// Japanese and Chinese, and one Hebrew source, do not separate words: whole words cannot be told apart there.
const unspaced = (s) => /[\p{sc=Han}\p{sc=Hiragana}\p{sc=Katakana}]/u.test(s) || (s.length > 25 && !/[\s־]/.test(s));

// Words typed separately must all be in the verse; words inside "quotes" must follow one another, whatever punctuation
// lies between. With `whole`, "war" does not find "toward" (a possessive "'s" may still follow).
function matchOne(query, whole) {
  const q = String(query).trim();
  const phrase = /^["“](.+)["”]$/.exec(q);
  const terms = (phrase ? [phrase[1]] : q.split(/\s+/))
    .map((c) => foldText(c.normalize('NFC')).split(/[^\p{L}\p{M}\p{N}']+/u).map((w) => w.replace(/^'+|'+$/g, '')).filter(Boolean))
    .filter((parts) => parts.length);
  // [for text with words, for text without] ; parts hold only letters, vowel marks, digits and apostrophes, so need no escaping
  const res = terms.map((parts) => {
    const body = parts.join('[^\\p{L}\\p{M}\\p{N}]+');
    return [
      new RegExp(whole ? `(?<![\\p{L}\\p{M}\\p{N}])${body}(?![\\p{L}\\p{M}\\p{N}]|'(?!s(?![\\p{L}\\p{N}]))[\\p{L}\\p{N}])` : body, 'u'),
      new RegExp(parts.join('[^\\p{L}\\p{N}]*'), 'u'),
    ];
  });
  return {
    terms,
    unspaced,
    test(text) {
      const k = unspaced(text) ? 1 : 0;
      const f = foldText(text);
      return res.length > 0 && res.every((r) => r[k].test(f));
    },
    // [[start, end]] in the original text, widened to whole words where there are words, for highlighting.
    ranges(text) {
      const loose = unspaced(text);
      let f = '';
      const at = []; // original position of each folded position
      let i = 0;
      for (const ch of text) {
        const x = foldChar(ch);
        for (let k = 0; k < x.length; k++) at.push(i);
        f += x;
        i += ch.length;
      }
      at.push(i);
      const inWord = /[\p{L}\p{M}\p{N}\p{Cf}]/u;
      const found = [];
      for (const r of res) {
        for (const m of f.matchAll(new RegExp(r[loose ? 1 : 0].source, 'gu'))) {
          let a = at[m.index];
          let z = at[m.index + m[0].length];
          if (!loose) {
            while (a > 0 && inWord.test(text[a - 1])) a--;
            while (z < text.length && inWord.test(text[z])) z++;
          }
          found.push([a, z]);
        }
      }
      const out = [];
      for (const [a, z] of found.sort((x, y) => x[0] - y[0])) {
        const last = out.at(-1);
        if (last && a <= last[1]) last[1] = Math.max(last[1], z); else out.push([a, z]);
      }
      return out;
    },
  };
}

// "love | faith" or "love OR faith": a verse with either. Each side is a query of its own (words, or a "phrase").
export function matcher(query, whole) {
  const q = String(query).trim();
  const sides = /^["“].+["”]$/.test(q) ? [q] : q.split(/\s*\|\s*|\s+OR\s+/).filter(Boolean);
  if (sides.length < 2) return matchOne(q, whole);
  const ms = sides.map((x) => matchOne(x, whole));
  return {
    terms: ms.flatMap((m) => m.terms),
    unspaced,
    test: (text) => ms.some((m) => m.test(text)),
    ranges(text) {
      const out = [];
      for (const [a, z] of ms.flatMap((m) => m.ranges(text)).sort((x, y) => x[0] - y[0])) {
        const last = out.at(-1);
        if (last && a <= last[1]) last[1] = Math.max(last[1], z); else out.push([a, z]);
      }
      return out;
    },
  };
}

// Where the tokens chosen by `keep` lie within plain(v).
export function tokenRanges(v, keep) {
  const out = [];
  let at = 0;
  for (const t of v) {
    if (keep(t)) out.push([at, at + t[0].length]);
    at += t[0].length + (t[1] || '').length + (t[1] && t[1].endsWith(MAQAF) ? 0 : 1);
  }
  return out;
}

// ---- chapters -------------------------------------------------------------------------------------------------------
// A book shard is { b, c: [chapter 1, chapter 2 ...], c0?: chapter 0 }. Chapter 0 exists only in a text that has one
// (the Prologue of Sirach in Brenton); every other chapter is c[number - 1].
export const chapterOf = (book, c) => (c === 0 ? book?.c0 : book?.c?.[c - 1]);
// [[number, verses]] of every chapter of a shard, chapter 0 first when there is one.
export const chaptersOf = (book) => [...(book?.c0 ? [[0, book.c0]] : []), ...(book?.c || []).map((ch, i) => [i + 1, ch])];

// ---- quoting --------------------------------------------------------------------------------------------------------
// Verses `from` to `to` of one chapter of one text. `from` and `to` of the result are the first and last verse the text
// actually has in that span, so the reference never claims more than was copied. Null if it has none.
export function quote(chapter, from, to) {
  const found = [];
  for (let n = from; n <= Math.min(to, chapter.length); n++) if (chapter[n - 1] != null) found.push([n, plain(chapter[n - 1])]);
  return found.length ? { text: found.map((x) => x[1]).join(' '), from: found[0][0], to: found.at(-1)[0] } : null;
}
