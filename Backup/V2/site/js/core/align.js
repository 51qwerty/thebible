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
