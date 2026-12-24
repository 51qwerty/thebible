// Which text to put first, a line on how each reads, and which editions only repeat another.
import { isMine, parseTag, readerLang, readerRegion } from '../core/lang.js';
import { msgs } from '../core/i18n.js';

export const DEFAULT = 'kjv'; // until the reader picks another in Settings
export const FIRST = ['kjv', 'asv', 'web', 'bsb', 'bbe']; // listed in this order, ahead of the rest

export const LEVEL = msgs({
  bsb: 'Clear modern English. A good place to start.',
  web: 'Modern English that stays close to the older wording.',
  bbe: 'Very simple English with a small vocabulary.',
  kjv: 'Traditional English of 1611. Much loved, harder to read.',
  asv: 'Formal, very literal English of 1901.',
  ylt: 'Word-for-word English of the 1800s. Hard to read.',
  darby: 'Literal English of the 1800s.',
  webbe: 'World English Bible with British spelling. Has the Apocrypha.',
  dra: 'Older Catholic translation from the Latin. Has the Deuterocanon.',
  'oeb-us': 'Modern English, US spelling. Not finished: part of the Old Testament is missing.',
  'oeb-cw': 'Modern English, British spelling. Not finished: part of the Old Testament is missing.',
  osen: 'Everyday spoken English, made by AI rather than by translators.',
  'web-ob': 'World English Bible with the Apocrypha.',
  'kjv-ob': 'King James Version with the Apocrypha.',
});
// Other copies of a text already listed. They stay available under "More editions".
export const REPEATS = new Set(['web-ob', 'kjv-ob', 'asv-ob', 'asv-fr', 'darby-ob', 'darby-fr', 'luther1912-fr']);

// In other languages, the long-standing translation leads where there is more than one.
export const LEAD = { ar: 'arb-vd', cs: 'bkr', de: 'luther1912', es: 'rv1909', fa: 'persian-opv', fr: 'lsg1910', it: 'riveduta', vi: 'cadman' };

// The text that opens for the reader's language: one with the Gospels, written in their script, then from their
// country, then the whole Bible. Undefined for English, and for a language with no New Testament here.
export function ownText(items) {
  const lang = readerLang();
  if (lang === 'en') return undefined;
  const { base, script } = parseTag(lang);
  const score = (i) => [
    !script || i.script === script, !!readerRegion() && i.region === readerRegion(), LEAD[base] === i.id,
    (i.books?.length || 0) >= 66, !REPEATS.has(i.id), i.type === 'bible',
  ].reduce((n, yes) => n * 2 + (yes ? 1 : 0), 0);
  return items.filter((i) => (i.type === 'bible' || i.type === 'translation') && isMine(i) && i.books?.includes('John'))
    .sort((a, b) => score(b) - score(a))[0];
}

// The reader's own choice, kept with the other settings in this browser (main.js passes it in).
let chosen = null;
export const setDefault = (id) => { chosen = id || null; };
const byId = (items, id) => items.find((i) => i.id === id);
export const defaultText = (items) => byId(items, chosen) || ownText(items) || byId(items, DEFAULT) || byId(items, 'asv')
  || items.find((i) => i.type === 'bible') || items.find((i) => i.type === 'translation');
