// Language names and text direction for the library and the Bible viewer.
// Languages written right to left. Kurdish (ku) and Turkmen-like codes are only right to left in Arabic script, see RTL_SCRIPTS.
const RTL = new Set(['he', 'ar', 'arb', 'apc', 'arz', 'fa', 'pes', 'prs', 'glk', 'mzn', 'ur', 'yi', 'syr', 'arc', 'jrb', 'ps', 'pbt', 'dv', 'ckb', 'sdh', 'lki', 'ug', 'sd', 'ks']);
const RTL_SCRIPTS = new Set(['arab', 'hebr', 'syrc', 'thaa', 'nkoo', 'adlm', 'rohg', 'samr', 'mand']);
// English names for codes Intl.DisplayNames lacks (ISO 639-3 codes and some old browsers). Names only, no other text.
const NAMES = {
  arb: 'Standard Arabic', apc: 'Levantine Arabic', arz: 'Egyptian Arabic', pes: 'Iranian Persian', prs: 'Dari', glk: 'Gilaki', mzn: 'Mazanderani',
  pbt: 'Southern Pashto', sdh: 'Southern Kurdish', lki: 'Laki', ckb: 'Central Kurdish (Sorani)', kmr: 'Northern Kurdish (Kurmanji)', jrb: 'Judeo-Arabic',
  swh: 'Swahili', zlm: 'Malay', cmn: 'Mandarin Chinese', yue: 'Cantonese', lzh: 'Literary Chinese', hbo: 'Ancient Hebrew', grc: 'Ancient Greek',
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
  const rank = (c) => (c === 'en' ? 0 : c === 'und' ? 2 : 1);
  const codes = [...groups.keys()].sort((a, b) => rank(a) - rank(b) || nameOf(a).localeCompare(nameOf(b), 'en') || a.localeCompare(b));
  return codes.map((code) => ({ code, items: groups.get(code) }));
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
