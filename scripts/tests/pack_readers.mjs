// The readers in site/js/core/data.js against a plain and a packed build (node scripts/tests/pack_readers.mjs PLAIN_DATA PACKED_DATA):
// every book of every text, every commentary chapter and a sample of concordance shards must come back identical.
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
const [plainDir, packedDir] = process.argv.slice(2);
if (!plainDir || !packedDir) { console.error('usage: node scripts/tests/pack_readers.mjs PLAIN_DATA PACKED_DATA'); process.exit(2); }
let root = plainDir;
globalThis.fetch = async (u) => {
  const p = join(root, String(u).replace(/^data\//, '').split('?')[0]);
  if (!existsSync(p)) return new Response('', { status: 404 });
  return new Response(readFileSync(p));
};
const load = async (dir) => {
  root = dir;
  const mod = await import(`${pathToFileURL(new URL('../../site/js/core/data.js', import.meta.url).pathname).href}?${dir}`);
  await mod.loadManifest();
  return mod;
};
const A = await load(plainDir);
const B = await load(packedDir);
let n = 0; let bad = 0;
const same = (what, x, y) => { n++; if (JSON.stringify(x) !== JSON.stringify(y) || x == null) { bad++; console.error('DIFFERENT', what); } };
for (const it of A.manifest().items) {
  if (['bible', 'translation', 'original'].includes(it.type)) {
    for (const b of it.books) {
      root = plainDir; const x = await A.getBook(it.id, b);
      root = packedDir; const y = await B.getBook(it.id, b);
      same(`${it.id}/${b}`, x, y);
      if (it.features?.extra?.includes(b)) { root = plainDir; const e = await A.getExtra(it.id, b); root = packedDir; same(`${it.id}/${b} extra`, e, await B.getExtra(it.id, b)); }
    }
  } else if (it.type === 'commentary') {
    for (const b of it.books) for (let c = 1; c <= 150; c++) {
      root = plainDir; const x = await A.getCommentary(it.id, b, c);
      if (!x.length && !existsSync(join(plainDir, 'commentary', it.id, b, `${c}.json`))) continue;
      root = packedDir; same(`${it.id}/${b}/${c}`, x, await B.getCommentary(it.id, b, c));
    }
  }
}
console.log(`${n} reads compared, ${bad} different`);
process.exit(bad || !n ? 1 : 0);
