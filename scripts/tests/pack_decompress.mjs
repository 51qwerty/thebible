// Cost of reading a packed shard in the browser's way (DecompressionStream, as getPacked in site/js/core/data.js does),
// and a check that it yields the same JSON as the plain file.
//   node scripts/tests/pack_decompress.mjs PACKED_DATA [PLAIN_DATA]
// Reports the largest packed shard: size, time to unpack + parse, time to parse the plain text. With PLAIN_DATA also
// compares the ten largest shards and every text/ book file with the plain build.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const [packedDir, plainDir] = process.argv.slice(2);
if (!packedDir) { console.error('usage: node pack_decompress.mjs PACKED_DATA [PLAIN_DATA]'); process.exit(2); }
const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));
const unpack = async (bytes) => new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
const all = walk(packedDir).filter((f) => f.endsWith('.json.gz') && !f.includes('/dict/') && !f.includes('/sermon/')).map((f) => [statSync(f).size, f]).sort((a, b) => b[0] - a[0]);
if (!all.length) { console.error('no packed shards found'); process.exit(1); }

let failed = 0;
const check = async (f) => {
  const text = await unpack(readFileSync(f));
  if (plainDir) {
    const plain = readFileSync(join(plainDir, f.slice(packedDir.length).replace(/\.gz$/, '')), 'utf8');
    if (text !== plain || JSON.stringify(JSON.parse(text)) !== JSON.stringify(JSON.parse(plain))) { console.error('DIFFERENT:', f); failed++; }
  }
  return text.length;
};
const [size, big] = all[0];
const t0 = performance.now();
const text = await unpack(readFileSync(big));
const t1 = performance.now();
JSON.parse(text);
const t2 = performance.now();
JSON.parse(text);
const t3 = performance.now();
console.log(`largest packed shard ${big.slice(packedDir.length)}: ${(size / 1024).toFixed(0)} KB gz, ${(text.length / 1024).toFixed(0)} KB plain; unpack ${(t1 - t0).toFixed(1)} ms, parse ${(t2 - t1).toFixed(1)} ms (plain file costs only the parse, ${(t3 - t2).toFixed(1)} ms warm)`);
if (plainDir) {
  const todo = new Set([...all.slice(0, 10).map((x) => x[1]), ...all.map((x) => x[1]).filter((f) => f.includes('/text/'))]);
  for (const f of todo) await check(f);
  console.log(`${todo.size} shards compared with the plain build, ${failed} different`);
}
process.exit(failed ? 1 : 0);
