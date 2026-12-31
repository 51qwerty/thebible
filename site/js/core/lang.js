// Language names and text direction for the library and the Bible viewer.
// Languages written right to left. Kurdish (ku) and Turkmen-like codes are only right to left in Arabic script, see RTL_SCRIPTS.
const RTL = new Set(['he', 'ar', 'arb', 'apc', 'arz', 'fa', 'pes', 'prs', 'glk', 'mzn', 'ur', 'yi', 'syr', 'arc', 'jrb', 'ps', 'pbt', 'dv', 'ckb', 'sdh', 'lki', 'ug', 'sd', 'ks']);
const RTL_SCRIPTS = new Set(['arab', 'hebr', 'syrc', 'thaa', 'nkoo', 'adlm', 'rohg', 'samr', 'mand']);
// English names for codes Intl.DisplayNames lacks (ISO 639-3 codes and some old browsers). Names only, no other text.
const NAMES = {
  arb: 'Standard Arabic', apc: 'Levantine Arabic', arz: 'Egyptian Arabic', pes: 'Iranian Persian', prs: 'Dari', glk: 'Gilaki', mzn: 'Mazanderani',
  pbt: 'Southern Pashto', sdh: 'Southern Kurdish', lki: 'Laki', ckb: 'Central Kurdish (Sorani)', kmr: 'Northern Kurdish (Kurmanji)', jrb: 'Judeo-Arabic',
  swh: 'Swahili', zlm: 'Malay', cmn: 'Mandarin Chinese', yue: 'Cantonese', lzh: 'Literary Chinese', hbo: 'Ancient Hebrew', grc: 'Ancient Greek',
  enm: 'Middle English', hil: 'Hiligaynon', hne: 'Chhattisgarhi', ki: 'Kikuyu', luo: 'Luo', nd: 'North Ndebele', syr: 'Syriac', yom: 'Yombe',
  cu: 'Church Slavonic', chu: 'Church Slavonic', syc: 'Classical Syriac', ara: 'Arabic', fas: 'Persian', heb: 'Hebrew', und: 'Other',
};
const LOCALES = [typeof navigator !== 'undefined' && navigator.language, 'en'].filter(Boolean);
const dnOf = (list) => { try { return new Intl.DisplayNames(list, { type: 'language' }); } catch { return null; } }; // old browser: use the table
const dn = dnOf(LOCALES);
let dnUi = null; // for the language the site's labels are shown in
const dnEn = dnOf(['en']);
const ask = (d, b) => { try { const n = d?.of(b); return n && n.toLowerCase() !== b ? n : null; } catch { return null; } };

export const baseLang = (c) => String(c || '').split('-')[0].toLowerCase();
// Right to left by script when the item says which (script: 'Arab' for Kurdish, 'Deva' for Urdu in Devanagari, which is
// left to right), and by language when it does not.
export const isRtl = (c, script) => {
  if (script) return RTL_SCRIPTS.has(String(script).toLowerCase());
  return RTL.has(baseLang(c));
};
// The name shown in the library: in the reader's language, then English, then our table, then the code.
export const langName = (c) => { const b = baseLang(c) || 'und'; return ask(dnUi || dn, b) || NAMES[b] || b; };
export const setNameLanguage = (code) => { dnUi = code === 'en' ? null : dnOf([code, 'en']); };
// The name used to sort: always English, so the order is the same everywhere.
export const englishName = (c) => { const b = baseLang(c) || 'und'; return ask(dnEn, b) || NAMES[b] || b; };
// Group items by language: English first, then A to Z by English name. Items with no language go to 'und' (last).
export function languageGroups(items, nameOf = englishName) {
  const groups = new Map();
  for (const i of items) {
    const code = baseLang(i.lang) || 'und';
    if (!groups.has(code)) groups.set(code, []);
    groups.get(code).push(i);
  }
  const own = parseTag(reader).base;
  const rank = (c) => (c === own ? 0 : c === 'en' ? 1 : c === 'und' ? 3 : 2);
  const codes = [...groups.keys()].sort((a, b) => rank(a) - rank(b) || nameOf(a).localeCompare(nameOf(b), 'en') || a.localeCompare(b));
  return codes.map((code) => ({ code, items: groups.get(code) }));
}
// ---- the reader's language ---------------------------------------------------------------------------------------
// A language code such as 'es', or 'zh-Hans' / 'zh-Hant' because the script matters for Chinese. main.js sets it after
// the manifest has loaded and before the first draw. Lists then show that language first; English readers see no change.
let reader = 'en';
let region = '';
// Codes that browsers or texts use for a language filed here under another one.
const ALIAS = { no: 'nb', fil: 'tl', swh: 'sw', iw: 'he', in: 'id', cmn: 'zh', yue: 'zh', arb: 'ar', pes: 'fa' };
const TRADITIONAL = new Set(['tw', 'hk', 'mo']);
export function parseTag(tag) {
  const [first, ...rest] = String(tag || '').replace(/_/g, '-').split('-');
  const lang = first.toLowerCase();
  const script = rest.find((p) => p.length === 4);
  const reg = (rest.find((p) => p.length === 2) || '').toUpperCase();
  const base = ALIAS[lang] || lang;
  const zh = base === 'zh' ? (script ? script.toLowerCase() === 'hant' : lang === 'yue' || TRADITIONAL.has(reg.toLowerCase())) : null;
  return { base, region: reg, script: zh === null ? '' : zh ? 'Hant' : 'Hans' };
}
const tagOf = (base, script) => (script ? `${base}-${script}` : base);
const isBibleText = (i) => i.type === 'bible' || i.type === 'translation';
// The languages a reader can choose: those with a Bible here.
export function bibleLanguages(items) {
  const tags = new Set(items.filter((i) => isBibleText(i) && i.lang).map((i) => tagOf(baseLang(i.lang), baseLang(i.lang) === 'zh' ? i.script : '')));
  const rank = (t) => (t === 'en' ? 0 : 1);
  return [...tags].sort((a, b) => rank(a) - rank(b) || englishName(a).localeCompare(englishName(b), 'en') || a.localeCompare(b));
}
// The first of the browser's languages that has a Bible here, or null.
export function detectLanguage(preferred, available) {
  for (const tag of preferred) {
    const { base, script } = parseTag(tag);
    const hit = available.find((a) => a === tagOf(base, script)) || available.find((a) => parseTag(a).base === base);
    if (hit) return hit;
  }
  return null;
}
export function setReaderLang(tag, preferred = []) {
  reader = tag || 'en';
  const base = parseTag(reader).base;
  region = preferred.map(parseTag).find((p) => p.base === base && p.region)?.region || '';
}
export const readerLang = () => reader;
export const readerRegion = () => region;
export const isMine = (i) => !!i?.lang && baseLang(i.lang) === parseTag(reader).base;
// The same list with the reader's language ahead. Unchanged for English.
export const mineFirst = (items) => (reader === 'en' ? items : [...items].sort((a, b) => isMine(b) - isMine(a)));
// A language in its own words, then in English: "Deutsch (German)".
export function languageLabel(tag) {
  const en = ask(dnEn, tag) || englishName(tag); // Intl answers with the code itself for a name it lacks
  let own = null;
  try { own = new Intl.DisplayNames([tag], { type: 'language', fallback: 'none' }).of(tag); } catch { /* old browser */ }
  const name = en === tag ? englishName(tag) : en;
  return own && own !== name && own.toLowerCase() !== tag.toLowerCase() ? `${own} (${name})` : name;
}
// BCP 47 tag for the lang attribute, e.g. zh-Hant, pt-BR, en-GB.
export const htmlLang = (it) => [it?.lang, it?.script, it?.region].filter(Boolean).join('-') || undefined;
// Short badge for the library: only texts that need attribution or that were not made by a translation committee.
export function badge(it) {
  const lic = it.license || '';
  const parts = [];
  if (it.share_alike || /BY-SA/i.test(lic)) parts.push('BY-SA');
  else if (/CC BY/i.test(lic)) parts.push('CC BY');
  if (it.machine_translation) parts.push('AI');
  return parts.join(' · ');
}
