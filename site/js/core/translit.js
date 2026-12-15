// Reading aids: Greek and pointed Hebrew written in Latin letters (general-purpose style). Mechanical, letter by letter:
// it does not know which qamets is read "o", and whether a sheva is sounded follows a simple rule that can be wrong.

const GREEK = { α: 'a', β: 'b', γ: 'g', δ: 'd', ε: 'e', ζ: 'z', η: 'ē', θ: 'th', ι: 'i', κ: 'k', λ: 'l', μ: 'm', ν: 'n', ξ: 'x', ο: 'o', π: 'p', ρ: 'r', σ: 's', ς: 's', τ: 't', υ: 'y', φ: 'ph', χ: 'ch', ψ: 'ps', ω: 'ō' };
const ROUGH = '̔';
const IOTA_SUB = 'ͅ';
const DIAERESIS = '̈';

export function greek(word) {
  // letters with their marks
  const units = [];
  for (const ch of String(word).normalize('NFD').toLowerCase()) {
    if (GREEK[ch]) units.push({ ch, marks: '' });
    else if (/\p{M}/u.test(ch) && units.length) units.at(-1).marks += ch;
  }
  let out = '';
  let rough = false;
  for (let i = 0; i < units.length; i++) {
    const { ch, marks } = units[i];
    const next = units[i + 1];
    let s = GREEK[ch];
    if (ch === 'γ' && next && 'γκξχ'.includes(next.ch)) s = 'n';
    // υ is "u" as the second half of a diphthong; a diphthong takes its breathing on the second vowel
    else if (ch === 'υ' && i > 0 && 'αεηο'.includes(units[i - 1].ch) && !marks.includes(DIAERESIS)) s = 'u';
    else if (ch === 'υ' && next?.ch === 'ι' && !next.marks.includes(DIAERESIS)) s = 'u';
    if (marks.includes(ROUGH)) {
      if (ch === 'ρ') s = 'rh';
      else rough = true;
    }
    out += s + (marks.includes(IOTA_SUB) ? 'i' : '');
  }
  if (!out) return '';
  const cap = /^\P{L}*\p{Lu}/u.test(word);
  const t = (rough ? 'h' : '') + out;
  return cap ? t[0].toUpperCase() + t.slice(1) : t;
}

const CONS = { 'א': 'ʾ', 'ב': 'v', 'ג': 'g', 'ד': 'd', 'ה': 'h', 'ו': 'v', 'ז': 'z', 'ח': 'ch', 'ט': 't', 'י': 'y', 'כ': 'kh', 'ך': 'kh', 'ל': 'l', 'מ': 'm', 'ם': 'm', 'נ': 'n', 'ן': 'n', 'ס': 's', 'ע': 'ʿ', 'פ': 'f', 'ף': 'f', 'צ': 'ts', 'ץ': 'ts', 'ק': 'q', 'ר': 'r', 'ש': 'sh', 'ת': 't' };
const DAGESH = 'ּ';
const SIN_DOT = 'ׂ';
const HOLAM = ['ֹ', 'ֺ'];
const VOWEL = { 'ְ': 'e', 'ֱ': 'e', 'ֲ': 'a', 'ֳ': 'o', 'ִ': 'i', 'ֵ': 'e', 'ֶ': 'e', 'ַ': 'a', 'ָ': 'a', 'ֹ': 'o', 'ֺ': 'o', 'ֻ': 'u', 'ׇ': 'o' };

export function hebrew(word) {
  const units = [];
  for (const ch of String(word).normalize('NFD')) {
    if (CONS[ch]) units.push({ ch, marks: '' });
    else if (ch >= '֑' && ch <= 'ׇ' && units.length && ch !== '־' && ch !== '׃' && ch !== '׀') units.at(-1).marks += ch;
    else if (ch === '־') units.push({ ch: '-', marks: '' });
  }
  const vowelOf = (u) => [...u.marks].find((m) => VOWEL[m]);
  let out = '';
  let prev = null; // the vowel just written
  let open = false; // a sheva after this vowel is sounded
  for (let i = 0; i < units.length; i++) {
    const u = units[i];
    if (u.ch === '-') { out += '-'; prev = null; continue; }
    const mark = vowelOf(u);
    const dagesh = u.marks.includes(DAGESH);
    // vav as a vowel letter
    if (u.ch === 'ו' && !mark && dagesh && !prev) { out += 'u'; prev = 'u'; open = i > 0; continue; }
    if (u.ch === 'ו' && HOLAM.includes(mark) && !prev) { out += 'o'; prev = 'o'; open = true; continue; }
    // yod after i or e, with no vowel of its own, only lengthens it
    if (u.ch === 'י' && !mark && !dagesh && (prev === 'i' || prev === 'e') && i < units.length - 1) continue;
    let c = CONS[u.ch];
    if (u.ch === 'ש' && u.marks.includes(SIN_DOT)) c = 's';
    if (dagesh && u.ch === 'ב') c = 'b';
    if (dagesh && (u.ch === 'כ' || u.ch === 'ך')) c = 'k';
    if (dagesh && (u.ch === 'פ' || u.ch === 'ף')) c = 'p';
    // a dot after a vowel doubles the letter (a final he with a dot is not doubled)
    if (dagesh && prev && u.ch !== 'ה') c += c;
    // the final ח, ע or ה with patach is read before its consonant
    const furtive = i === units.length - 1 && mark === 'ַ' && 'חעה'.includes(u.ch) && i > 0;
    // sheva: sounded at the start, after a long vowel or another sheva, or in a doubled letter; otherwise silent
    const sheva = mark === '\u05b0';
    const v = !mark || (sheva && i > 0 && !dagesh && !open) ? '' : VOWEL[mark];
    // a final he with no vowel after a or e is silent but written
    out += furtive ? v + c : c + v;
    prev = v || null;
    open = sheva ? !v : ['\u05b5', '\u05b8', '\u05b9', '\u05ba'].includes(mark); // a silent sheva is followed by a sounded one
  }
  return out;
}

export const translit = (word, lang) => (lang === 'he' ? hebrew(word) : greek(word));
