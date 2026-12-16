// Run: node tests/env.test.mjs
// Stage detection and the link to the other copy (site/js/core/env.js).
let bad = 0;
let n = 0;
async function at(href, stage, other) {
  globalThis.location = new URL(href);
  const m = await import(`../site/js/core/env.js?${n++}`);
  const got = [m.IS_STAGE, m.otherCopy()];
  if (got[0] !== stage || got[1] !== other) { bad++; console.log('FAIL', href, got); }
}
await at('https://thebible-stage.name.workers.dev/', true, 'https://thebible.name.workers.dev/');
await at('https://thebible.name.workers.dev/', false, 'https://thebible-stage.name.workers.dev/');
await at('https://owner.github.io/repo/stage/', true, null);
await at('https://example.org/', false, null);
await at('http://localhost:8000/', false, null);
console.log(bad ? `${bad} failed` : 'env tests passed');
process.exit(bad ? 1 : 0);
