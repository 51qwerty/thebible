// The site's own wording in other languages: core/i18n.js, the files in site/i18n and passages typed in each language.
// Run: node tests/i18n.test.mjs [path of a built manifest.json]
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { LANGUAGES, tr, trn, trx, num, textAttrs, textDir, uiFile, uiRtl, useStrings } from '../site/js/core/i18n.js';
import { setBooks, setBookNames, parseRef, fmtRef } from '../site/js/core/refs.js';

// English: the text itself, without the note for translators.
assert.equal(tr('Verse {0}', 3), 'Verse 3');
assert.equal(tr('Word##the Microsoft program'), 'Word');
assert.equal(trn(1, '{0} verse', '{0} verses', 1), '1 verse');
assert.equal(trn(2, '{0} verse', '{0} verses', 2), '2 verses');
const link = { a: 1 };
assert.deepEqual(trx('Published at {0}.', link), ['Published at ', link, '.']);
assert.deepEqual(trx('In {0} now', 'John'), ['In John now']);
assert.equal(num(12345), '12,345');
assert.deepEqual(textAttrs(), {});
assert.equal(textDir(false), null);

// Another language, with English for what is missing.
useStrings('ar', { strings: { Close: 'إغلاق', '{0} verses': { one: 'آية', two: 'آيتان', few: '{0} آيات', other: '{0} آية' }, 'In {0}': 'في {0}' } });
assert.equal(tr(' Close '), ' إغلاق ');
assert.equal(tr('Not translated {0}', 1), 'Not translated 1');
assert.equal(tr('constructor'), 'constructor');
assert.equal(trn(2, '{0} verse', '{0} verses', 2), 'آيتان');
assert.equal(trn(5, '{0} verse', '{0} verses', 5), '5 آيات');
assert.equal(trn(0, '{0} verse', '{0} verses', 0), '0 آية'); // no "zero" form: the "other" form
assert.equal(tr('In {0}', 'King James (1611)'), 'في \u2068King James (1611)\u2069');
assert.equal(tr('In {0}', 'يوحنا'), 'في يوحنا');
assert.ok(uiRtl());
assert.deepEqual(textAttrs(), { lang: 'en', dir: 'ltr' });
assert.equal(textDir(false), 'ltr');
for (const [code, file] of [['es', 'es'], ['es-MX', 'es'], ['zh', 'zh-Hans'], ['zh-TW', 'zh-Hant'], ['zh-Hant-HK', 'zh-Hant'], ['zh-CN', 'zh-Hans'], ['en', null], ['de', null], ['', null]])
  assert.equal(uiFile(code), file, code);

// Every language: its file is there, and each book name and abbreviation finds its own book.
const dir = new URL('../site/i18n/', import.meta.url);
assert.deepEqual(readdirSync(dir).map((f) => f.replace('.json', '')).sort(), [...LANGUAGES].sort());
const manifest = JSON.parse(readFileSync(process.argv[2] || new URL('../site/data/manifest.json', import.meta.url), 'utf8'));
// The manifest in git still has a book "Ez", which a build no longer makes.
const books = manifest.books.filter((b) => b.id !== 'Ez');
const bad = [];
for (const code of LANGUAGES) {
  const data = JSON.parse(readFileSync(new URL(`${code}.json`, dir), 'utf8'));
  setBooks(structuredClone(books));
  setBookNames(data.books, data.abbr);
  for (const b of books) {
    if (b.id === 'Ps151') continue; // "Psalm 151 1:2" cannot be typed in English either
    if (!data.books[b.id]) { bad.push(`${code}: no name for ${b.id}`); continue; }
    for (const name of [data.books[b.id], ...(data.abbr[b.id] || [])]) {
      const got = parseRef(`${name} 1:2`);
      if (got?.b !== b.id || got.c !== 1 || got.v !== 2) bad.push(`${code}: ${name} 1:2 (${b.id}) gives ${JSON.stringify(got)}`);
    }
    const shown = fmtRef({ b: b.id, c: 1, v: 2 });
    if (parseRef(shown)?.b !== b.id) bad.push(`${code}: ${shown} does not lead back to ${b.id}`);
  }
  // The English names keep working.
  for (const [text, id] of [['John 3:16', 'John'], ['1 Cor 13', '1Cor'], ['Genesis 1', 'Gen']]) if (parseRef(text)?.b !== id) bad.push(`${code}: ${text}`);
}
const typed = (code, text, want) => {
  const data = JSON.parse(readFileSync(new URL(`${code}.json`, dir), 'utf8'));
  setBooks(structuredClone(books));
  setBookNames(data.books, data.abbr);
  const g = parseRef(text);
  if (JSON.stringify([g?.b, g?.c, g?.v ?? null]) !== JSON.stringify(want)) bad.push(`${code}: ${text} gives ${JSON.stringify(g)}`);
};
typed('es', 'Juan 3,16', ['John', 3, 16]);
typed('es', 'genesis 1', ['Gen', 1, null]);
typed('fr', 'Esaie 53.5', ['Isa', 53, 5]);
typed('ar', 'يوحنا ٣:١٦', ['John', 3, 16]);
typed('zh-Hans', '约翰福音3章16节', ['John', 3, 16]);
typed('zh-Hans', '约3:16', ['John', 3, 16]);
typed('zh-Hant', '約翰福音 3：16', ['John', 3, 16]);
assert.deepEqual(bad, []);
console.log('i18n: ok');
