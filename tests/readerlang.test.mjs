// Run: node tests/readerlang.test.mjs
// The reader's language: how it is found from the browser's list, what it puts first, and which Bible it opens.
import { parseTag, bibleLanguages, detectLanguage, setReaderLang, languageGroups, mineFirst, languageLabel } from '../site/js/core/lang.js';
import { defaultText, setDefault, ownText } from '../site/js/ui/versions.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got), 'want', JSON.stringify(want)); } };
const b = (id, lang, extra = {}) => ({ id, lang, type: 'bible', books: Array.from({ length: 66 }, (_, n) => (n ? `b${n}` : 'John')), ...extra });
const nt = (id, lang) => b(id, lang, { books: ['John'] });
const items = [b('asv', 'en'), b('kjv', 'en'), b('bes', 'es'), b('rv1909', 'es'), b('cuv-simp', 'zh', { script: 'Hans' }), b('cuv', 'zh', { script: 'Hant' }),
  nt('tftp', 'pt'), b('arc', 'pt', { region: 'PT' }), b('onbv', 'pt', { region: 'BR' }), b('osnb', 'nb'), b('tagalog', 'tl'),
  b('hlc', 'he', { books: ['Gen'] }), { id: 'strongs', lang: 'fr', type: 'lexicon' }];
const available = bibleLanguages(items);

eq('only languages with a Bible, English first', [available[0], available.includes('fr'), available.includes('zh-Hans'), available.includes('zh-Hant')], ['en', false, true, true]);
const detect = (...p) => detectLanguage(p, available);
eq('plain tag', detect('es-MX', 'en'), 'es');
eq('first language with a Bible', detect('fr-FR', 'es'), 'es');
eq('none', detect('fr', 'xh'), null);
eq('Chinese by region', [detect('zh-TW'), detect('zh-HK'), detect('zh-CN'), detect('zh'), detect('yue')], ['zh-Hant', 'zh-Hant', 'zh-Hans', 'zh-Hans', 'zh-Hant']);
eq('Chinese by script', [detect('zh-Hant-CN'), detect('zh-Hans-TW')], ['zh-Hant', 'zh-Hans']);
eq('other codes', [detect('no'), detect('fil-PH'), detect('iw')], ['nb', 'tl', 'he']);
eq('tag parts', parseTag('pt_BR'), { base: 'pt', region: 'BR', script: '' });
eq('name in both languages', languageLabel('de'), 'Deutsch (German)');
eq('English once', languageLabel('en'), 'English');

const open = (lang, pref = []) => { setReaderLang(lang, pref); return defaultText(items).id; };
eq('English unchanged', open('en'), 'kjv');
eq('leading translation', open('es'), 'rv1909');
eq('script', [open('zh-Hant'), open('zh-Hans')], ['cuv', 'cuv-simp']);
eq('country, then a whole Bible', [open('pt', ['pt-BR']), open('pt', ['pt-PT'])], ['onbv', 'arc']);
eq('no New Testament: English', open('he'), 'kjv');
setDefault('asv');
eq('a chosen default wins', open('es'), 'asv');
setDefault(null);

setReaderLang('en');
eq('English: nothing moves', mineFirst(items), items);
eq('English: no own text', ownText(items), undefined);
setReaderLang('es');
eq('reader first, then English', languageGroups(items).slice(0, 2).map((g) => g.code), ['es', 'en']);
eq('own texts ahead', mineFirst(items).slice(0, 2).map((i) => i.id), ['bes', 'rv1909']);
setReaderLang('en');

if (bad) { console.log(`${bad} failed`); process.exit(1); }
console.log('reader language tests passed');
