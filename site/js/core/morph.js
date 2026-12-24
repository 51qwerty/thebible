// Turns the morphology codes of the original texts into words. Three schemes are read:
//   OSHM      Hebrew and Aramaic (Open Scriptures):  "HC/Vqw3ms", "ANcmsd/Td"
//   Robinson  Nestle 1904:                            "V-2AAI-3S", "N-NSM", "PREP"
//   MorphGNT  SBLGNT:                                 "V 3AAI-S", "N NSM", "RA ASM", "C"
// decode() returns { lang, parts: [{ pos, stem, conj, tense, voice, mood, person, case, gender, number, state, ... }] }.
// A Hebrew word has one part per prefix, stem and suffix; a Greek word has one. Values are the words shown to people.

import { tr, msg, msgs } from './i18n.js';

const pick = (table, ch) => table[ch] || undefined;

const PERSON = msgs({ 1: '1st person', 2: '2nd person', 3: '3rd person' });
const CASE = msgs({ N: 'nominative', G: 'genitive', D: 'dative', A: 'accusative', V: 'vocative' });
const NUMBER = msgs({ S: 'singular', P: 'plural' });
const GENDER = msgs({ M: 'masculine', F: 'feminine', N: 'neuter' });

// ---- Hebrew and Aramaic ------------------------------------------------------------------------------------------------
const H_POS = msgs({ A: 'adjective', C: 'conjunction', D: 'adverb', N: 'noun', P: 'pronoun', R: 'preposition', S: 'suffix', T: 'particle', V: 'verb' });
const H_TYPE = msgs({
  A: { c: 'cardinal number', g: 'gentilic', o: 'ordinal number' },
  N: { c: 'common', g: 'gentilic', p: 'proper name' },
  P: { d: 'demonstrative', f: 'indefinite', i: 'interrogative', p: 'personal', r: 'relative' },
  R: { d: 'with definite article' },
  S: { d: 'directional he', h: 'paragogic he', n: 'paragogic nun', p: 'pronoun' },
  T: { a: 'affirmation', d: 'definite article', e: 'exhortation', i: 'interrogative', j: 'interjection', m: 'demonstrative', n: 'negative', o: 'direct object marker', r: 'relative' },
});
const HE_STEM = {
  q: 'Qal', N: 'Niphal', p: 'Piel', P: 'Pual', h: 'Hiphil', H: 'Hophal', t: 'Hithpael', o: 'Polel', O: 'Polal', r: 'Hithpolel', m: 'Poel', M: 'Poal',
  k: 'Palel', K: 'Pulal', Q: 'Qal passive', l: 'Pilpel', L: 'Polpal', f: 'Hithpalpel', D: 'Nithpael', j: 'Pealal', i: 'Pilel', u: 'Hothpaal', c: 'Tiphil',
  v: 'Hishtaphel', w: 'Nithpalel', y: 'Nithpoel', z: 'Hithpoel',
};
const ARC_STEM = {
  q: 'Peal', Q: 'Peil', u: 'Hithpeel', p: 'Pael', P: 'Ithpaal', M: 'Hithpaal', a: 'Aphel', h: 'Haphel', s: 'Saphel', e: 'Shaphel', H: 'Hophal',
  i: 'Ithpeel', t: 'Hishtaphel', v: 'Ishtaphel', w: 'Hithaphel', o: 'Polel', z: 'Ithpoel', r: 'Hithpolel', f: 'Hithpalpel', b: 'Hephal', c: 'Tiphel',
  m: 'Poel', l: 'Palpel', L: 'Ithpalpel', O: 'Ithpolel', G: 'Ittaphal',
};
const CONJ = msgs({
  p: 'perfect', q: 'sequential perfect', i: 'imperfect', w: 'sequential imperfect', h: 'cohortative', j: 'jussive', v: 'imperative',
  r: 'participle', s: 'passive participle', a: 'infinitive absolute', c: 'infinitive construct',
});
const H_GENDER = msgs({ m: 'masculine', f: 'feminine', b: 'masculine or feminine', c: 'common' });
const H_NUMBER = msgs({ s: 'singular', p: 'plural', d: 'dual' });
const STATES = msgs({ absolute: 'absolute state', construct: 'construct state', determined: 'determined state' });
const H_STATE = { a: 'absolute', c: 'construct', d: 'determined' };

function hebrewPart(code, aramaic) {
  const pos = pick(H_POS, code[0]);
  if (!pos) return null;
  const p = { pos };
  const rest = code.slice(1);
  const pgn = (s) => Object.assign(p, { person: pick(PERSON, s[0]), gender: pick(H_GENDER, s[1]), number: pick(H_NUMBER, s[2]) });
  const gns = (s) => Object.assign(p, { gender: pick(H_GENDER, s[0]), number: pick(H_NUMBER, s[1]), state: pick(H_STATE, s[2]) });
  if (code[0] === 'V') {
    p.stem = pick(aramaic ? ARC_STEM : HE_STEM, rest[0]);
    p.conj = pick(CONJ, rest[1]);
    if (rest[1] === 'r' || rest[1] === 's') gns(rest.slice(2)); else pgn(rest.slice(2));
    return p;
  }
  p.type = H_TYPE[code[0]]?.[rest[0]];
  if (code[0] === 'N' || code[0] === 'A') gns(rest.slice(1));
  else if (code[0] === 'P' || code[0] === 'S') pgn(rest.slice(1));
  return p;
}

function hebrew(code) {
  const aramaic = code[0] === 'A';
  const parts = code.slice(1).split('/').map((c) => hebrewPart(c, aramaic)).filter(Boolean);
  return parts.length ? { lang: aramaic ? msg('Aramaic') : msg('Hebrew'), parts } : null;
}

// ---- Greek -------------------------------------------------------------------------------------------------------------
const TENSE = msgs({ P: 'present', I: 'imperfect', F: 'future', A: 'aorist', R: 'perfect', L: 'pluperfect', X: 'perfect', Y: 'pluperfect' });
const VOICE = msgs({
  A: 'active', M: 'middle', P: 'passive', E: 'middle or passive', D: 'middle deponent', O: 'passive deponent', N: 'middle or passive deponent', Q: 'impersonal active',
});
const MOOD = msgs({ I: 'indicative', S: 'subjunctive', O: 'optative', M: 'imperative', D: 'imperative', N: 'infinitive', P: 'participle', R: 'participle (imperative sense)' });

const cng = (p, s) => Object.assign(p, { case: pick(CASE, s[0]), number: pick(NUMBER, s[1]), gender: pick(GENDER, s[2]) });

const GNT_POS = msgs({
  N: 'noun', V: 'verb', A: 'adjective', RA: 'article', C: 'conjunction', D: 'adverb', I: 'interjection', P: 'preposition', X: 'particle',
  RD: 'demonstrative pronoun', RI: 'interrogative or indefinite pronoun', RP: 'personal pronoun', RR: 'relative pronoun',
});
function morphgnt(code) {
  const [tag, s = ''] = code.split(' ');
  const p = { pos: GNT_POS[tag] };
  if (!p.pos) return null;
  if (tag === 'V') {
    const person = /^\d/.test(s);
    const t = person ? s.slice(1) : s;
    Object.assign(p, { person: person ? PERSON[s[0]] : undefined, tense: pick(TENSE, t[0]), voice: pick(VOICE, t[1]), mood: pick(MOOD, t[2]) });
    cng(p, t.slice(3));
  } else if (/^[CS]$/.test(s)) p.degree = s === 'C' ? msg('comparative') : msg('superlative');
  else {
    cng(p, s);
    if (s[3] === 'C' || s[3] === 'S') p.degree = s[3] === 'C' ? msg('comparative') : msg('superlative');
  }
  return { lang: 'Greek', parts: [p] };
}

const ROB_POS = msgs({
  N: 'noun', A: 'adjective', T: 'article', V: 'verb', R: 'relative pronoun', C: 'reciprocal pronoun', D: 'demonstrative pronoun', K: 'correlative pronoun',
  I: 'interrogative pronoun', X: 'indefinite pronoun', Q: 'correlative or interrogative pronoun', F: 'reflexive pronoun', S: 'possessive pronoun', P: 'personal pronoun',
  ADV: 'adverb', CONJ: 'conjunction', COND: 'conditional particle', PRT: 'particle', PREP: 'preposition', INJ: 'interjection', ARAM: 'Aramaic word', HEB: 'Hebrew word',
});
const ROB_EXTRA = msgs({ S: 'superlative', C: 'comparative', N: 'negative', I: 'interrogative', K: 'contracted with another word', ATT: 'Attic form', P: 'with a particle', ABB: 'abbreviated' });
const ROB_INDECL = msgs({ PRI: 'indeclinable proper name', NUI: 'indeclinable numeral', LI: 'letter of the alphabet', OI: 'indeclinable' });
function robinson(code) {
  const [tag, ...rest] = code.split('-');
  const p = { pos: ROB_POS[tag] };
  if (!p.pos) return null;
  const extra = [];
  if (tag === 'V') {
    let t = rest.shift() || '';
    const second = t[0] === '2';
    if (second) t = t.slice(1);
    Object.assign(p, { tense: pick(TENSE, t[0]), voice: pick(VOICE, t[1]), mood: pick(MOOD, t[2]) });
    if (second) p.second = msg('second (strong) form');
    const s = rest.shift() || t.slice(3); // one code in the text lacks its second hyphen
    if (/^\d/.test(s)) Object.assign(p, { person: PERSON[s[0]], number: pick(NUMBER, s[1]) });
    else cng(p, s);
  } else if (rest.length && ROB_INDECL[rest[0]]) extra.push(ROB_INDECL[rest.shift()]);
  else if (rest.length && /^[123]?[NGDAV][SP]/.test(rest[0])) {
    let s = rest.shift();
    if (/^\d/.test(s)) { p.person = PERSON[s[0]]; s = s.slice(1); }
    cng(p, s);
  } else if (rest.length && /^[123][SP][NGDAV][SP][MFN]$/.test(rest[0])) { // possessive: owner, then the noun it goes with
    const s = rest.shift();
    p.person = PERSON[s[0]];
    extra.push(s[1] === 'S' ? msg('singular owner') : msg('plural owner'));
    cng(p, s.slice(2));
  }
  for (const r of rest) if (ROB_EXTRA[r]) extra.push(ROB_EXTRA[r]);
  if (extra.length) p.extra = extra.join(', ');
  return { lang: 'Greek', parts: [p] };
}

const MORPHGNT = /^(N|V|A|C|D|I|P|X|RA|RD|RI|RP|RR)( [0-9A-Z-]+)?$/;
const memo = new Map();
export function decode(code, lang) {
  if (!code) return null;
  const key = `${lang}:${code}`;
  if (!memo.has(key)) memo.set(key, lang === 'he' ? hebrew(code) : MORPHGNT.test(code) ? morphgnt(code) : robinson(code));
  return memo.get(key);
}

export const isAramaic = (code) => !!code && code[0] === 'A' && /^A[ACDNPRSTV]/.test(code);

// One part in words: "verb: Qal sequential imperfect, 3rd person masculine singular".
export function describePart(p) {
  const say = (list, by) => list.filter(Boolean).map((x) => tr(x)).join(by);
  const head = say([p.pos, p.type], ', ');
  const verb = say([p.stem, p.conj, p.second, p.tense, p.voice, p.mood], ' ');
  const agree = say([p.person, p.case, p.gender, p.number], ' ');
  const tail = [verb, agree, p.state && tr(STATES[p.state]), tr(p.degree), say((p.extra || '').split(', '), ', ')].filter(Boolean).join(', ');
  return tail ? `${head}: ${tail}` : head;
}
export function describe(code, lang) {
  const d = decode(code, lang);
  return d ? d.parts.map(describePart).join(' + ') : '';
}
