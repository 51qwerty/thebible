// The site's own wording (menus, buttons, labels, notices) in the reader's language. The English text in the code is
// the key: tr('Copy link') gives the translation from site/i18n/<language>.json, or the English when there is none.
// Only our own wording goes through here, never Bible text, books, dictionaries, titles of works, credits or licenses.
// scripts/ui_strings.py collects every key into config/ui-strings.json; tests/test_ui_strings.py checks the languages.
//
//   tr('Verse {0}', n)                        {0}, {1} ... are the values that follow
//   trn(n, '{0} verse', '{0} verses', n)      one and many; a language file gives each plural form its language has
//   trx('Published at {0}.', link)            the same as tr, but returns a list, so that a value may be an element
//   msg('Red letters')                        marks a text that is translated later, with tr(), where it is shown
//   msgs({ OT: 'Old Testament' })             the same for every value of a table
// Text after ## is a note for translators and is not shown: tr('Word##the Microsoft program').

export const LANGUAGES = ['es', 'fr', 'ar', 'zh-Hans', 'zh-Hant']; // the files in site/i18n
const RTL = new Set(['ar']);

let lang = 'en';
let dict = { strings: {}, books: {}, abbr: {} };
let rules = null;

export const msg = (s) => s;
export const msgs = (table) => table;
export const uiLang = () => lang;
export const uiRtl = () => RTL.has(lang);

const NOTE = /##[\s\S]*$/;
// On a right-to-left page a Latin name is isolated, so that its brackets and full stops stay on their own side.
const isolated = (x) => (RTL.has(lang) && typeof x === 'string' && /[A-Za-z]/.test(x) ? `\u2068${x}\u2069` : x);
const fill = (s, args) => (args.length ? s.replace(/\{(\d)\}/g, (_, i) => String(isolated(args[i]))) : s);
// Spaces around a text belong to the layout, not to the key.
function find(s, form) {
  const [, before, key, after] = /^(\s*)([\s\S]*?)(\s*)$/.exec(s);
  const own = Object.prototype.hasOwnProperty.call(dict.strings, key) ? dict.strings[key] : null;
  const text = form && own ? own[form] ?? own.other : own;
  return typeof text === 'string' && text ? before + text + after : null;
}
const english = (s) => String(s).replace(NOTE, '');

export const tr = (s, ...args) => (s == null || s === '' ? s : fill(find(String(s)) ?? english(s), args));
// The entry of a language file is under the English for many.
export function trn(n, one, many, ...args) {
  return fill((rules && find(many, rules.select(n))) ?? english(n === 1 ? one : many), args);
}
export const trx = (s, ...args) => joined((find(s) ?? english(s)).split(/\{(\d)\}/).map((x, i) => (i % 2 ? isolated(args[+x]) : x)));
// Neighbouring texts become one: split texts are spaced very slightly differently.
export const joined = (parts) => parts.flat().filter((x) => x !== '' && x != null).reduce((out, x) => {
  if (typeof x === 'string' && typeof out.at(-1) === 'string') out[out.length - 1] += x; else out.push(x);
  return out;
}, []);

// 12,345 as the reader's language writes it, always with the digits 0-9.
export const num = (n) => n.toLocaleString(lang === 'en' ? 'en' : `${lang}-u-nu-latn`);

// lang and dir for a text that is not our wording. English on an English page needs neither, and gets none.
export function textAttrs(code = 'en', rtl = false) {
  if (lang === 'en' && !rtl && (code || 'en') === 'en') return {};
  return { lang: code || 'en', dir: rtl ? 'rtl' : 'ltr' };
}
// The same for a piece of text inside a sentence of ours: an element where it needs lang and dir, else the bare text.
export function textPart(text, code, rtl) {
  const attrs = textAttrs(code, rtl);
  if (!attrs.lang) return text;
  const span = document.createElement('span');
  for (const [k, v] of Object.entries(attrs)) span.setAttribute(k, v);
  span.textContent = text;
  return span;
}
// dir alone, for an element that states its own lang: left to right is written out only on a right-to-left page.
export const textDir = (rtl) => (rtl ? 'rtl' : uiRtl() ? 'ltr' : null);

// The language file for a reader's language ("es", "zh-Hant", "zh-TW", "pt-BR"), or null.
export function uiFile(code) {
  const parts = String(code || '').split('-');
  const base = parts[0].toLowerCase();
  if (base === 'zh') return parts.slice(1).some((p) => /^(hant|tw|hk|mo)$/i.test(p)) ? 'zh-Hant' : 'zh-Hans';
  return LANGUAGES.includes(base) ? base : null;
}

export function useStrings(code, data) {
  lang = code;
  dict = { strings: data?.strings || {}, books: data?.books || {}, abbr: data?.abbr || {} };
  rules = code === 'en' ? null : new Intl.PluralRules(code);
}
export const bookNames = () => dict.books;
export const bookAbbreviations = () => dict.abbr;

// Load the reader's language. English, an unknown language and a file that cannot be read all leave the page in English.
export async function loadStrings(code) {
  const file = uiFile(code);
  if (!file) return;
  try {
    const r = await fetch(`i18n/${file}.json`);
    if (!r.ok) throw new Error(`${r.status}`);
    useStrings(file, await r.json());
  } catch (err) { console.warn(`The ${file} labels could not be loaded; showing English.`, err); }
}

// The labels written in index.html.
const ATTRS = ['aria-label', 'title', 'placeholder'];
export function translatePage(doc = document) {
  if (lang === 'en') return;
  doc.documentElement.lang = lang;
  doc.documentElement.dir = uiRtl() ? 'rtl' : 'ltr';
  doc.title = tr(doc.title);
  const walk = doc.createTreeWalker(doc.body, 4); // text nodes
  while (walk.nextNode()) if (walk.currentNode.data.trim()) walk.currentNode.data = tr(walk.currentNode.data);
  for (const a of ATTRS) for (const n of doc.body.querySelectorAll(`[${a}]`)) n.setAttribute(a, tr(n.getAttribute(a)));
}
