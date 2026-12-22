// The dictionary key of a word. scripts/lang_rules.py does the same when the site is built: change both together.
const KEEP = { pt: '̧', es: '̃', tl: '̃', sv: '̊̈' }; // combining marks that make another letter
const VOWEL_MARKS = /[\u0900-\u109f\u1780-\u17ff]/; // Indian and South-East Asian scripts write vowels as marks: kept

export function fold(word, lang) {
  let w = String(word).normalize('NFC').replace(/[’‘ʼ]/g, "'").replace(/­/g, '');
  if (lang === 'he') return w.normalize('NFD').replace(/[֑-ֽֿ-ׇ/]/g, '');
  const keep = KEEP[lang] || '';
  w = w.toLowerCase().normalize('NFD').replace(/\p{M}/gu, (m) => (keep.includes(m) || VOWEL_MARKS.test(m) ? m : '')).normalize('NFC');
  if (lang === 'ar') w = w.replace(/\u0671/g, '\u0627').replace(/\u0640/g, ''); // alef wasla is written as a plain alef; no tatweel
  if (lang === 'tl') w = w.replace(/-/g, '');
  if (lang === 'grc') w = w.replace(/[ςϲ]/g, 'σ'); // final and lunate sigma are one letter (toLowerCase itself makes a final ς)
  return w.replace(/^[ .,;:!?"'()[\]]+|[ .,;:!?"'()[\]]+$/g, '');
}
