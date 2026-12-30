// Run: node tests/phrases.test.mjs
// The note on the phrase a word belongs to (site/js/core/phrases.js), on the real content/.
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { quoted, phrasesAt, rank, articleOf } from '../site/js/core/phrases.js';
import { entriesFor } from '../site/js/core/notesmd.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got), 'wanted', JSON.stringify(want)); } };
const file = (path) => readFileSync(new URL(`../content/${path}`, import.meta.url));
const notes = (b) => JSON.parse(gunzipSync(file(`notes/uw-notes/${b}.json.gz`)));
const words = (text, b, c, v) => text.books.find((x) => x.osisID === b).chapters.find((x) => x.n === c).verses.find((x) => x.n === v).w;
const list = (s) => s && [...s];
const T = (s) => s.split(' ').map((w) => [w]);

eq('whole Greek words only', list(quoted(T('ὁ λόγος ὁ'), { q: 'ὁ', o: 2 })), [2]);
eq('accents and stops do not matter', list(quoted(T('Οὕτως γὰρ ἠγάπησεν'), { q: 'οὕτως, γάρ' })), [0, 1]);
eq('a quotation in two parts', list(quoted(T('α β γ δ'), { q: 'α & γ' })), [0, 2]);
eq('a Hebrew word without its prefix', list(quoted(T('בְּרֵאשִׁ֖ית בָּרָ֣א'), { q: 'רֵאשִׁ֖ית' })), [0]);
eq('an English quotation is not placed', quoted(T('α β'), { q: 'the heavens' }), null);
eq('words that are not there', quoted(T('α β'), { q: 'γ' }), null);
eq('a second one that is not there', quoted(T('α β α'), { q: 'α', o: 3 }), null);

const john = words(JSON.parse(file('original/nestle1904/text.json')), 'John', 3, 16);
const at = john.findIndex((t) => t[0].normalize('NFC').startsWith('κόσμον'.normalize('NFC')));
const [best] = phrasesAt(entriesFor(notes('John'), 3, 16), john, new Set([at]));
eq('John 3:16 κόσμον', articleOf(best.entry), 'translate/figs-metonymy');
eq('John 3:16 κόσμον, its words', [...best.words].map((i) => john[i][0].normalize('NFC')), ['τὸν', 'κόσμον,'].map((s) => s.normalize('NFC')));
eq('a translator\'s matter is left to the notes pane', rank({ sr: 'rc://*/ta/man/translate/figs-activepassive' }), 0);

// Most notes of a book can be placed in the site's own text.
for (const [b, id, least] of [['John', 'original/nestle1904/text.json', 0.93], ['Ruth', 'original/wlc/text.generated.json', 0.9]]) {
  const text = JSON.parse(file(id)).books.find((x) => x.osisID === b);
  let all = 0; let placed = 0;
  for (const c of text.chapters) {
    for (const v of c.verses) {
      for (const { entry } of entriesFor(notes(b), c.n, v.n)) {
        if (!rank(entry) || !/[\p{sc=Greek}\p{sc=Hebrew}]/u.test(entry.q || '')) continue;
        all++;
        if (quoted(v.w, entry)) placed++;
      }
    }
  }
  if (!(all > 50 && placed / all >= least)) { bad++; console.log('FAIL', b, placed, all); }
  console.log(`${b}: ${placed} of ${all} notes placed`);
}
console.log(bad ? `${bad} failed` : 'phrases: all passed');
process.exit(bad ? 1 : 0);
