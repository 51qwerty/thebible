// Run: node tests/notes.test.mjs
// The Markdown, links and verse selection of the translators' and study notes (site/js/core/notesmd.js), on the real content/.
import { readFileSync, readdirSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { blocks, inline, target, entriesFor, heading } from '../site/js/core/notesmd.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got)); } };
const read = (path) => JSON.parse(gunzipSync(readFileSync(new URL(`../content/notes/${path}`, import.meta.url))));

eq('bold and link', inline('a **b** [v 1](../01/01.md)'), ['a ', ['b', ['b']], ' ', ['a', '../01/01.md', ['v 1']]]);
eq('italic and break', inline('*x*<br>'), [['i', ['x']], ['br']]);
eq('nested list', blocks('1. a\n    * b\n2. c'), [['list', true, [{ sub: [['list', false, [{ sub: [], kids: ['b'] }], 1]], kids: ['a'] }, { sub: [], kids: ['c'] }], 1]]);
eq('table', blocks('| a | b |\n| --- | --- |\n| 1 | 2 |'), [['table', [[['a'], ['b']], [['1'], ['2']]]]]);
eq('heading', blocks('## Title\n\ntext\nmore'), [['h', 2, ['Title']], ['p', ['text more']]]);

const from = { b: 'Gen', c: 3 };
eq('same book', target('../02/04.md', from), { ref: { b: 'Gen', c: 2, v: 4 } });
eq('same chapter', target('./07.md', from), { ref: { b: 'Gen', c: 3, v: 7 } });
eq('other book', target('../../psa/033/006.md', from), { ref: { b: 'Ps', c: 33, v: 6 } });
eq('other book, one step up', target('../1ki/02/04.md', from), { ref: { b: '1Kgs', c: 2, v: 4 } });
eq('chapter intro', target('../12/intro.md', from), { ref: { b: 'Gen', c: 12 } });
eq('book intro', target('../front/intro.md', from), { ref: { b: 'Gen', c: 1 } });
eq('academy', target('rc://*/ta/man/translate/figs-metaphor', from), { article: 'translate/figs-metaphor' });
eq('other work', target('rc://*/tw/dict/bible/kt/sin', from), null);
eq('verse', target('bible:Dan.2.1-2.49', from), { ref: { b: 'Dan', c: 2, v: 1, ve: 49 } });
eq('verses in two chapters', target('bible:Gen.1.1-2.3', from), { ref: { b: 'Gen', c: 1, v: 1 } });
eq('term', target('dict:biblica-terms/ad70', from), { dict: 'biblica-terms', word: 'ad70' });
eq('script', target('javascript:alert(1)', from), null);
eq('article to article', target('../figs-idiom/01.md', { article: 'translate/figs-metaphor' }), { article: 'translate/figs-idiom' });
eq('article across parts', target('../../checking/headings/01.md', { article: 'translate/figs-metaphor' }), { article: 'checking/headings' });

const data = { front: [], c: { 1: [{ t: 'intro' }, { v: 30, ec: 2, ve: 3 }, { v: 5 }], 2: [{ v: 1, ve: 2 }, { v: 7, also: [9] }] } };
const pick = (c, v) => entriesFor(data, c, v).map((x) => `${x.chapter}:${x.entry.v ?? '-'}`);
eq('chapter', pick(1), ['1:-', '1:5', '1:30']);
eq('runs into the next chapter', pick(2), ['1:30', '2:1', '2:7']);
eq('verse inside the run', pick(2, 3), ['1:30']);
eq('second verse of a list', pick(2, 9), ['2:7']);
eq('heading', heading(data.c[1][1], 1, 2), '1:30–2:3');

// ---- every entry of the real notes is rendered, and its links lead somewhere
const articles = read('uw-academy/articles.json.gz');
const walk = (node, seen) => {
  if (!Array.isArray(node)) return;
  if (node[0] === 'a' && typeof node[1] === 'string') { seen.push(node[1]); node[2].forEach((n) => walk(n, seen)); return; }
  node.forEach((n) => (n && !Array.isArray(n) && typeof n === 'object' ? (n.kids.forEach((k) => walk(k, seen)), n.sub.forEach((s) => walk(s, seen))) : walk(n, seen)));
};
const italics = (node, out) => {
  if (Array.isArray(node)) {
    if (node[0] === 'i' && node[1]?.length === 1 && typeof node[1][0] === 'string') out.push(node[1][0].trim());
    node.forEach((n) => italics(n, out));
  } else if (node && typeof node === 'object') Object.values(node).forEach((n) => italics(n, out));
};
let links = 0; let lost = 0; let marked = 0; let unmarkedLinks = 0;
for (const id of ['uw-notes', 'tyndale-notes']) {
  for (const file of readdirSync(new URL(`../content/notes/${id}/`, import.meta.url)).filter((f) => f.endsWith('.json.gz'))) {
    const book = read(`${id}/${file}`);
    const b = file.split('.')[0];
    for (const [c, list] of [[1, book.front], ...Object.entries(book.c)]) {
      for (const e of list) {
        const parsed = blocks(e.t || '');
        if (id === 'uw-notes') {
          const urls = [];
          parsed.forEach((n) => walk(n, urls));
          for (const u of urls) { if (u.startsWith('rc://*/tw/')) continue; links++; const t = target(u, { b, c: +c }); if (!t || (t.article && !articles[t.article])) lost++; }
        } else if (e.l) {
          const found = [];
          italics(parsed, found);
          for (const [label] of e.l) { marked++; const i = found.indexOf(label); if (i < 0) unmarkedLinks++; else found.splice(i, 1); }
        }
      }
    }
  }
}
console.log(`translation notes: ${links} links, ${lost} lead nowhere (shown as plain words); study notes: ${marked} references, ${unmarkedLinks} not found in italics`);
if (lost > links * 0.05 || unmarkedLinks > marked * 0.05) { bad++; console.log('FAIL too many links lost'); }

// ---- Biblica's texts, as the reader renders them, are the source's paragraphs word for word
const aquifer = (key) => readdirSync(new URL(`../sources/${key}/eng/json/`, import.meta.url)).filter((f) => f.endsWith('.content.json')).sort()
  .flatMap((f) => JSON.parse(readFileSync(new URL(`../sources/${key}/eng/json/${f}`, import.meta.url))));
const squash = (s) => s.replace(/\s+/g, ' ').trim();
const entity = { amp: '&', apos: "'", shy: '\u00ad', lt: '<', gt: '>', quot: '"', nbsp: '\u00a0' };
const paragraphs = (html) => html.split(/<\/?(?:p|ul|li)\b[^>]*>/).map((x) => squash(x.replace(/<[^>]*>/g, '').replace(/&(\w+);/g, (m, n) => entity[n] ?? m))).filter(Boolean);
const flat = (n) => (typeof n === 'string' ? n : (n[0] === 'a' ? n[2] : n[1]).map(flat).join(''));
const rendered = (text) => blocks(text).flatMap((b) => (b[0] === 'list' ? b[2].map((it) => it.kids) : [b[1]])).map((kids) => squash(kids.map(flat).join('')));
const stored = new Map();
for (const file of readdirSync(new URL('../content/notes/biblica-notes/', import.meta.url)).filter((f) => f.endsWith('.json.gz'))) {
  const book = read(`biblica-notes/${file}`);
  for (const e of [...book.front, ...Object.values(book.c).flat()]) stored.set(e.id, e.t);
}
let compared = 0;
for (const x of [...aquifer('biblica-notes'), ...aquifer('biblica-intros')]) {
  compared++;
  eq(`text of ${x.title}`, rendered(stored.get(x.content_id) || ''), paragraphs(x.content));
}
eq('Biblica items compared', compared, 817);

console.log(bad ? `${bad} failed` : 'notes tests passed');
process.exit(bad ? 1 : 0);
