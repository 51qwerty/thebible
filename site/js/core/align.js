// Pairs each original-language word with the English word that renders it in a given verse, using the KJV
// renderings listed in the lexicon. This is verse-local and never invents a link: if no English word of the verse
// appears among a lexicon entry's renderings, the dictionary meaning is returned and flagged as such.
import { stem } from './data.js';

const wordsOf = (text) => (String(text).match(/[A-Za-z][A-Za-z’'-]*/g) || []).map((raw) => ({ raw: raw.toLowerCase(), stem: stem(raw) }));

// tokens: [[text, post, strongs, ...]], glosses: { H430: [gloss, xlit, primaryHeads, weakHeads] }
export function contextGlosses(tokens, glosses, englishText) {
  const words = wordsOf(englishText);
  const used = new Set();
  return tokens.map((t) => {
    const ids = (t[2] || '').split(' ').filter(Boolean);
    for (const pick of [2, 3]) { // primary renderings first, then parenthetical ones
      for (const reuse of [false, true]) {
        for (const id of ids) {
          const heads = new Set(((glosses[id] || [])[pick] || []).map(stem));
          if (!heads.size) continue;
          const i = words.findIndex((w, k) => heads.has(w.stem) && (reuse || !used.has(k)));
          if (i >= 0) { used.add(i); return { g: words[i].raw, ctx: true }; }
        }
      }
    }
    const e = glosses[ids[0]];
    return { g: (e && e[0]) || '', ctx: false };
  });
}

// ---- an English word clicked in a text without word tags -----------------------------------------------------------
// Words that say nothing about which original word a definition is describing.
const VAGUE = new Set(['the', 'and', 'for', 'but', 'not', 'from', 'with', 'that', 'this', 'which', 'one', 'any', 'all', 'used', 'word', 'sense', 'figuratively',
  'literally', 'properly', 'specially', 'specifically', 'also', 'compare', 'only', 'than', 'thus', 'akin', 'primary', 'i.e']);

// KJV usage lists write "care(-ful)" and "(be-)love(-ed)" for "careful" and "beloved".
export function joinedForms(use) {
  const out = [];
  for (const [, head, tail] of String(use || '').toLowerCase().matchAll(/([a-z]+)\(-([a-z]+)\)/g)) out.push(head + tail);
  for (const [, head, tail] of String(use || '').toLowerCase().matchAll(/\(([a-z]+)-\)([a-z]+)/g)) out.push(head + tail);
  return out;
}

// Strong's numbers of this verse's own original words that can stand behind `word`, in verse order. Nothing from
// outside the verse is returned. KJV renderings count first, then renderings in parentheses, then the words of the
// lexicon's definition ("anxious" is how Strong defines merimnao, though the KJV never writes it).
// tokens: the original verse; glosses: as for contextGlosses; entries: { id: { def, use } } for the verse's numbers.
export function verseMatches(word, tokens, glosses, entries) {
  const st = stem(word);
  const ids = [...new Set(tokens.flatMap((t) => (t[2] || '').split(' ').filter(Boolean)))];
  const has = (list) => (list || []).some((h) => stem(h) === st);
  const tiers = [
    (id) => has(glosses[id]?.[2]) || has(joinedForms(entries[id]?.use)),
    (id) => has(glosses[id]?.[3]),
    (id) => st.length >= 3 && !VAGUE.has(String(word).toLowerCase())
      && has((String(entries[id]?.def || '').replace(/\([^()]*\)/g, ' ').toLowerCase().match(/[a-z]+/g) || []).filter((w) => !VAGUE.has(w))),
  ];
  for (const fits of tiers) {
    const found = ids.filter(fits);
    if (found.length) return found;
  }
  return [];
}
