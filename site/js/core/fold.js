// The dictionary key of a word. scripts/lang_rules.py does the same when the site is built: change both together.
const KEEP = { pt: '̧', es: '̃', tl: '̃', sv: '̊̈' }; // combining marks that make another letter
const VOWEL_MARKS = /[\u0900-\u109f\u1780-\u17ff]/; // Indian and South-East Asian scripts write vowels as marks: kept
// Accented letters that are letters of their own. Any other accent (stress, tone, pitch) is dropped.
const LETTERS = Object.fromEntries(Object.entries({
  eo: 'ĉĝĥĵŝŭ', et: 'äöõüšž', fi: 'äöåšž', hr: 'čćšž', sr: 'čćšž', ht: 'èòà', is: 'áéíóúýö',
  lt: 'ąčęėįšųūž', sk: 'áäčďéíĺľňóôŕšťúýž', uk: 'йї', ceb: 'ñ',
}).map(([lang, letters]) => [lang, new Set(letters.normalize('NFC'))]));
const ALL_MARKS = new Set(['yo']); // tone marks and underdots both tell Yoruba words apart
const JOINERS = new Set(['ar', 'fa', 'ur', 'bn', 'hi', 'gu', 'pa', 'my']); // the zero-width joiners don't change the word

export function fold(word, lang) {
  let w = String(word).normalize('NFC').replace(/[’‘ʼ]/g, "'").replace(/­/g, '');
  if (lang === 'he') return w.normalize('NFD').replace(/[֑-ֽֿ-ׇ/]/g, '');
  const keep = KEEP[lang] || '';
  const letters = LETTERS[lang];
  const bare = (text) => text.normalize('NFD').replace(/\p{M}/gu, (m) => (keep.includes(m) || VOWEL_MARKS.test(m) ? m : ''));
  w = w.toLowerCase().normalize('NFC');
  if (!ALL_MARKS.has(lang)) w = (letters ? [...w].map((c) => (letters.has(c) ? c : bare(c))).join('') : bare(w)).normalize('NFC');
  if (JOINERS.has(lang)) w = w.replace(/[\u200c\u200d]/g, '');
  if (lang === 'ar') w = w.replace(/\u0671/g, '\u0627').replace(/\u0640/g, ''); // alef wasla is written as a plain alef; no tatweel
  if (lang === 'tl') w = w.replace(/-/g, '');
  if (lang === 'grc') w = w.replace(/[ςϲ]/g, 'σ'); // final and lunate sigma are one letter (toLowerCase itself makes a final ς)
  return w.replace(/^[ .,;:!?"'()[\]]+|[ .,;:!?"'()[\]]+$/g, '');
}
