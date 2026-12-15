// Run: python3 scripts/build.py --out /tmp/x/data && node tests/refs.test.mjs /tmp/x/data/manifest.json
// (with no argument, uses site/data/manifest.json if present, else a built-in sample of books)
import { readFileSync, existsSync } from 'node:fs';
import { setBooks, parseRef, parseOsis, fmtRef } from '../site/js/core/refs.js';

const mf = process.argv[2] || new URL('../site/data/manifest.json', import.meta.url).pathname;
if (!existsSync(mf)) { console.error('no manifest: pass the path of a built manifest.json'); process.exit(2); }
setBooks(JSON.parse(readFileSync(mf, 'utf8')).books);

let bad = 0;
const eq = (text, want) => {
  const got = parseRef(text);
  const g = got && JSON.stringify({ b: got.b, c: got.c, v: got.v ?? null, ve: got.ve ?? null, ec: got.ec ?? null });
  const w = want && JSON.stringify({ b: want[0], c: want[1], v: want[2] ?? null, ve: want[3] ?? null, ec: want[4] ?? null });
  if (g !== w) { bad++; console.log(`FAIL ${JSON.stringify(text)}: got ${g}, want ${w}`); }
};
eq('John 3:16', ['John', 3, 16]);
eq('John 3 16', ['John', 3, 16]);
eq('john 3.16', ['John', 3, 16]);
eq('1st Corinthians 13', ['1Cor', 13]);
eq('First John 4', ['1John', 4]);
eq('I Corinthians 13', ['1Cor', 13]);
eq('1 cor 13:4-7', ['1Cor', 13, 4, 7]);
eq('1cor13:4-7', ['1Cor', 13, 4, 7]);
eq('Revelations 3', ['Rev', 3]);
eq('Song of Songs 2', ['Song', 2]);
eq('Jude 5', ['Jude', 1, 5]);
eq('Jude 1', ['Jude', 1]);
eq('Jud 1', ['Jude', 1]);
eq('John 3:16-4:2', ['John', 3, 16, 2, 4]);
eq('Matt 5:3-7:29', ['Matt', 5, 3, 29, 7]);
eq('John 3:16-18', ['John', 3, 16, 18]);
eq('John 3:16, 18', ['John', 3, 16]);
eq('john316', null);
eq('John 99', null);
eq('', null);
eq('Nonsense 4', null);
// OSIS round trip with a range across chapters
const o = parseOsis('John.3.16-John.4.2');
if (o.ec !== 4 || o.ve !== 2) { bad++; console.log('FAIL parseOsis cross-chapter', o); }
if (fmtRef(parseRef('John 3:16-4:2')) !== 'John 3:16-4:2') { bad++; console.log('FAIL fmtRef', fmtRef(parseRef('John 3:16-4:2'))); }
console.log(bad ? `${bad} failed` : 'all passed');
process.exit(bad ? 1 : 0);
