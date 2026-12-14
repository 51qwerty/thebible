// Language names and text direction for the library and the Bible viewer.
const RTL = new Set(['he', 'ar', 'fa', 'ur', 'yi', 'syr', 'ps', 'dv']);
let dn = null;
try { dn = new Intl.DisplayNames([navigator.language || 'en', 'en'], { type: 'language' }); } catch { /* old browser: show the code */ }

export const baseLang = (c) => String(c || '').split('-')[0].toLowerCase();
export const isRtl = (c) => RTL.has(baseLang(c));
export function langName(c) {
  const b = baseLang(c) || 'und';
  try { return dn?.of(b) || b; } catch { return b; }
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
