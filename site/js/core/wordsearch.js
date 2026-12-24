// Matching words of the Hebrew and Greek texts by Strong's number, dictionary form, written form and grammar.
// A token is [text, after, strongs, morph, lemma]. No DOM and no fetching here.
import { decode } from './morph.js';
import { foldText } from './text.js';
import { msg } from './i18n.js';

// Accents, points, case and surrounding punctuation never prevent a match.
export const wordKey = (s) => foldText(s).replace(/[^\p{L}\p{M}]/gu, '');

// A Greek text carries its own dictionary forms; a Hebrew word's is the lexicon's, found by number.
export const lemmaOf = (t, lang, lemmas) => (lang === 'he' ? lemmas?.[(t[2] || '').split(' ')[0]] || '' : t[4] || '');

const VOICES = {
  active: ['active'], middle: ['middle', 'middle deponent'], passive: ['passive', 'passive deponent'], 'middle or passive': ['middle or passive', 'middle or passive deponent'],
};
const fits = (part, key, want) => {
  if (key === 'voice') return (VOICES[want] || [want]).includes(part.voice);
  if (key === 'pos') return part.pos === want || (want === 'pronoun' && part.pos?.endsWith(' pronoun'));
  return part[key] === want;
};

// q: { strongs: Set | null, lemma: folded | '', form: folded | '', language: 'Hebrew' | 'Aramaic' | '', feats: { pos, ... } }
export function matchToken(t, q, lang) {
  if (q.form && wordKey(t[0]) !== q.form) return false;
  if (q.strongs && !(t[2] || '').split(' ').some((id) => q.strongs.has(id))) return false;
  if (q.lemma && wordKey(t[4] || '') !== q.lemma) return false;
  const feats = Object.entries(q.feats || {}).filter(([, v]) => v);
  if (!feats.length && !q.language) return true;
  const d = decode(t[3], lang);
  if (!d || (q.language && d.lang !== q.language)) return false;
  // All the grammar asked for must be true of one part; an attached pronoun does not stand for the word itself.
  return !feats.length || d.parts.some((p) => (p.pos !== 'suffix' || q.feats.pos === 'suffix') && feats.every(([k, v]) => fits(p, k, v)));
}

export const isEmpty = (q) => !q.form && !q.strongs && !q.lemma && !q.language && !Object.values(q.feats || {}).some(Boolean);

// Indexes of the matching words of a verse. `near` adds a condition on another word of the same verse:
// { q, not: true to require its absence, within: greatest distance in words, or 0 for anywhere in the verse }
export function matchVerse(verse, q, lang, near) {
  if (!Array.isArray(verse)) return [];
  const hits = [];
  verse.forEach((t, i) => { if (matchToken(t, q, lang)) hits.push(i); });
  if (!near || !hits.length) return hits;
  const others = [];
  verse.forEach((t, i) => { if (matchToken(t, near.q, lang)) others.push(i); });
  return hits.filter((i) => others.some((j) => j !== i && (!near.within || Math.abs(i - j) <= near.within)) !== !!near.not);
}

const NT = 'Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev';
const range = (ids, a, z) => { const all = ids.split(' '); return all.slice(all.indexOf(a), all.indexOf(z) + 1); };
const OT = 'Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal';
export const GROUPS = {
  he: [
    ['law', msg('Law (Genesis to Deuteronomy)'), range(OT, 'Gen', 'Deut')], ['history', msg('History (Joshua to Esther)'), range(OT, 'Josh', 'Esth')],
    ['poetry', msg('Poetry and wisdom (Job to Song)'), range(OT, 'Job', 'Song')], ['major', msg('Major prophets (Isaiah to Daniel)'), range(OT, 'Isa', 'Dan')],
    ['twelve', msg('The twelve minor prophets'), range(OT, 'Hos', 'Mal')],
  ],
  grc: [
    ['gospels', msg('Gospels'), range(NT, 'Matt', 'John')], ['lukeacts', msg('Luke and Acts'), ['Luke', 'Acts']], ['paul', msg('Letters of Paul (13)'), range(NT, 'Rom', 'Phlm')],
    ['general', msg('Hebrews to Jude'), range(NT, 'Heb', 'Jude')], ['john', msg('Johannine writings'), ['John', '1John', '2John', '3John', 'Rev']],
  ],
};
