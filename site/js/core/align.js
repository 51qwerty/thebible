// Pairs each original-language word with the English word that renders it in a given verse, using the KJV
// renderings listed in the lexicon. This is verse-local and never invents a link: if no English word of the verse
// appears among a lexicon entry's renderings, the dictionary meaning is returned and flagged as such.
import { stem } from './data.js';

export const ENGLISH_WORD = /[A-Za-z][A-Za-z’'-]*/g;
const wordsOf = (text) => (String(text).match(ENGLISH_WORD) || []).map((raw) => ({ raw: raw.toLowerCase(), stem: stem(raw) }));

// English words that only help another word along; in a usage list such as "be justified" they are not the rendering.
const HELPERS = new Set('a an the and or of to in on at by for from with be is am are was were been being have has had do does did shall will should would may might can could not no that this it as up out self one'.split(' '));

export const isHelper = (word) => HELPERS.has(String(word).toLowerCase());

// Editorial notes inside a usage list, which are not renderings ("[as such unrepresented in English]").
const USAGE_NOTE = /\[(?:as such unrepresented in english|doubtful\.?|defective plural)\]/g;

// [primary words, words given in parentheses] of a whole KJV usage list, for counting renderings. Idioms (marked ×)
// and words joined with others (+) are left out. With `content`, so are helper words, unless nothing else is left.
export function usageHeads(use, content) {
  const primary = [];
  const weak = [];
  const list = String(use || '').toLowerCase().replace(USAGE_NOTE, ' ').replace(/\(([^()]*)\)/g, (m, inner) => {
    if (!inner.startsWith('-') && !inner.endsWith('-')) weak.push(...(inner.match(/[a-z]{2,}/g) || []));
    return '';
  });
  for (const part of list.split(/[,.]/)) if (!/[×+]|(?:^|\s)x(?=\s)/.test(part)) primary.push(...(part.match(/[a-z]{2,}/g) || []));
  primary.push(...joinedForms(use));
  const keep = (words) => { const rest = words.filter((w) => !HELPERS.has(w)); return content && rest.length ? rest : words; };
  // "justify" is also written "justified", which the stemmer alone would not pair with it
  const past = (words) => words.flatMap((w) => (/[^aeiou]y$/.test(w) ? [w, `${w.slice(0, -1)}ied`] : [w]));
  return [past(keep(primary)), past(keep(weak))];
}

// The renderings of an entry that an English word of a verse may be paired with: pick 2 is the primary list, 3 the
// weak one (parentheses and idioms). A helper word is often in a list only as part of a phrase ("children of", "the
// other", "both ... and"), so it counts only for a preposition, conjunction, pronoun or the verb "to be", only from the
// primary list, never as an article or "be", and "and" only for a conjunction. The entry's own short meaning, and the
// renderings of an entry that has nothing but helper words, always count.
const ARTICLES = ['a', 'an', 'the', 'be'];
const COPULAS = new Set(['H1961', 'H1933', 'H1934', 'G1510']);
// Read from the parsing code: "HC/Ncmsa" and "V-PAI-3S" are content words, "HR/Sp3ms" and "CONJ" are not.
function isContentWord(morph) {
  if (!morph) return false;
  if (/^[NVA]-/.test(morph)) return true;
  return /^[HA](?!DV|RAM)/.test(morph) && morph.slice(1).split('/').some((p) => /^[NVA]/.test(p));
}
const isConjunction = (morph) => !morph || /^CONJ/.test(morph) || /^[HA]C(\/|$)/.test(morph);
function renderingStems(entry, pick, id, morph) {
  const e = entry || [];
  const own = stem(e[0] || '');
  const onlyHelpers = ![...(e[2] || []), ...(e[3] || [])].some((h) => !HELPERS.has(h));
  const drop = (h) => {
    if (!HELPERS.has(h)) return false;
    if (COPULAS.has(id)) return ARTICLES.includes(h) && h !== 'be';
    return pick === 3 || isContentWord(morph) || ARTICLES.includes(h) || (h === 'and' && !isConjunction(morph));
  };
  return new Set((e[pick] || []).filter((h) => onlyHelpers || stem(h) === own || !drop(h)).map(stem));
}

// tokens: [[text, post, strongs, ...]], glosses: { H430: [gloss, xlit, primaryHeads, weakHeads] }
export function contextGlosses(tokens, glosses, englishText) {
  const words = wordsOf(englishText);
  const used = new Set();
  return tokens.map((t) => {
    const ids = (t[2] || '').split(' ').filter(Boolean);
    for (const pick of [0, 2, 3]) { // the entry's own short meaning, then primary renderings, then weak ones
      for (const reuse of [false, true]) {
        for (const id of ids) {
          const listed = renderingStems(glosses[id], pick || 2, id, t[3]);
          const own = stem(glosses[id]?.[0] || '');
          const heads = pick ? listed : new Set(listed.has(own) ? [own] : []);
          if (!heads.size) continue;
          const i = words.findIndex((w, k) => heads.has(w.stem) && (reuse || !used.has(k)));
          if (i >= 0) { used.add(i); return { g: words[i].raw, ctx: true, at: i }; }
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
  // the parsing of the first word of the verse that carries a number
  const morph = (id) => tokens.find((t) => (t[2] || '').split(' ').includes(id))?.[3];
  const tiers = [
    (id) => renderingStems(glosses[id], 2, id, morph(id)).has(st) || has(joinedForms(entries[id]?.use)),
    (id) => renderingStems(glosses[id], 3, id, morph(id)).has(st),
    (id) => st.length >= 3 && !VAGUE.has(String(word).toLowerCase())
      && has((String(entries[id]?.def || '').replace(/\([^()]*\)/g, ' ').toLowerCase().match(/[a-z]+/g) || []).filter((w) => !VAGUE.has(w))),
  ];
  for (const fits of tiers) {
    const found = ids.filter(fits);
    if (found.length) return found;
  }
  return [];
}
