// Run: node tests/library.test.mjs
import { languageGroups, englishName, langName, isRtl } from '../site/js/core/lang.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got), 'want', JSON.stringify(want)); } };

// 300 fake Bibles over many codes, including codes Intl may lack.
const codes = ['en', 'fr', 'de', 'es', 'pt', 'ru', 'zh', 'ja', 'ko', 'ar', 'fa', 'ur', 'he', 'ckb', 'syr', 'swh', 'arb', 'pes', 'prs', 'hi', 'bn', 'ta', 'sw', 'fi', 'sv', 'da', 'cs', 'pl', 'cu', 'xx'];
const items = Array.from({ length: 300 }, (_, n) => ({ id: `b${n}`, lang: `${codes[n % codes.length]}${n % 7 === 0 ? '-X' : ''}` }));
items.push({ id: 'nolang' });
const groups = languageGroups(items);
eq('every item once', groups.reduce((a, g) => a + g.items.length, 0), 301);
eq('one group per base code', groups.length, new Set([...codes, 'und']).size);
eq('English first', groups[0].code, 'en');
eq('no language last', groups.at(-1).code, 'und');
const names = groups.slice(1, -1).map((g) => englishName(g.code));
eq('A to Z by English name', names, [...names].sort((a, b) => a.localeCompare(b, 'en')));
eq('stable under shuffle', languageGroups([...items].reverse()).map((g) => g.code), groups.map((g) => g.code));
eq('sub-tags join the base language', groups[0].items.every((i) => i.lang.startsWith('en')), true);

// Names: never empty, never lower-case code when we know the language.
eq('iso 639-3 Persian named', ['pes', 'prs', 'arb', 'swh', 'sdh'].every((c) => englishName(c).length > 3), true);
eq('unknown code kept', langName('xx'), 'xx');
eq('empty is und', langName(''), langName('und'));

// Direction.
for (const c of ['he', 'ar', 'fa', 'ur', 'syr', 'ckb', 'sdh', 'pes', 'prs', 'arb']) eq(`rtl ${c}`, isRtl(c), true);
for (const c of ['en', 'zh', 'grc', 'ku', 'kmr']) eq(`ltr ${c}`, isRtl(c), false);
eq('Kurdish in Arabic script', isRtl('ku', 'Arab'), true);
eq('Kurdish in Latin script', isRtl('ku', 'Latn'), false);
eq('Syriac script', isRtl('xx', 'Syrc'), true);
eq('Urdu', isRtl('ur'), true);
eq('Urdu in Devanagari script', isRtl('ur', 'Deva'), false);

// OPEN_LANGS keeps English open in each grouped section (read from the source, since library.js needs a browser).
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../site/js/ui/library.js', import.meta.url), 'utf8');
const open = Object.fromEntries([...src.matchAll(/(\w+): \[([^\]]*)\]/g)].filter((m) => /OPEN_LANGS/.test(src.slice(m.index - 120, m.index))).map((m) => [m[1], m[2]]));
for (const k of ['bible', 'word', 'topic', 'serm']) eq(`OPEN_LANGS ${k} has en`, /'en'/.test(open[k] || ''), true);

if (bad) { console.log(`${bad} failed`); process.exit(1); }
console.log('library tests passed');
