// Which English text to put first, a line on how each reads, and which editions only repeat another.
export const RECOMMENDED = 'bsb';
export const FIRST = ['bsb', 'web', 'bbe', 'kjv']; // listed in this order, ahead of the rest

export const LEVEL = {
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
};
// Other copies of a text already listed. They stay available under "More editions".
export const REPEATS = new Set(['web-ob', 'kjv-ob', 'asv-ob', 'asv-fr', 'darby-ob', 'darby-fr', 'luther1912-fr']);

export const recommended = (items) => items.find((i) => i.id === RECOMMENDED) || items.find((i) => i.id === 'web')
  || items.find((i) => i.type === 'bible') || items.find((i) => i.type === 'translation');
