// Run: node tests/database.test.mjs
// Tests that data/ files are fetched from manifest.dataBase (the bucket copy) while the manifest and shell list stay on the page's own host.
let bad = 0;
const ok = (cond, what) => { if (!cond) { bad++; console.log('FAIL', what); } };

const asked = [];
globalThis.fetch = async (u) => { asked.push(String(u)); return { ok: true, json: async () => manifest }; };
globalThis.location = { pathname: '/repo/stage/' };
globalThis.document = { baseURI: 'https://owner.github.io/repo/' };
globalThis.localStorage = { getItem: () => null, setItem() {} };

let manifest = { dataBase: 'https://bucket.example/stage/', items: [{ id: 'kjv', type: 'bible', h: 'abc', books: ['Gen'], features: { packed: true } }] };
const { loadManifest, dataUrl } = await import('../site/js/core/data.js');
const { filesOf } = await import('../site/js/ui/offline.js');

ok(dataUrl('data/text/kjv/Gen.json.gz?v=abc') === 'data/text/kjv/Gen.json.gz?v=abc', 'before the manifest is read: relative');
await loadManifest();
ok(asked[0] === 'data/manifest.json', 'the manifest is read from next to the page');
ok(dataUrl('data/text/kjv/Gen.json.gz?v=abc') === 'https://bucket.example/stage/data/text/kjv/Gen.json.gz?v=abc', 'data files come from dataBase');
ok(dataUrl('data/manifest.json') === 'data/manifest.json' && dataUrl('data/shell.json') === 'data/shell.json', 'manifest and shell list stay on the page');
ok(dataUrl('js/main.js') === 'js/main.js', 'app files stay on the page');
ok(filesOf('kjv')[0] === 'https://bucket.example/stage/data/text/kjv/Gen.json.gz?v=abc', 'the offline download asks the bucket too');

manifest = { items: [] }; // a local build has no dataBase
await (async () => { const { loadManifest: again } = await import('../site/js/core/data.js?again'); await again(); const m = await import('../site/js/core/data.js?again'); ok(m.dataUrl('data/x.json') === 'data/x.json', 'no dataBase: everything is relative'); })();

console.log(bad ? `${bad} failed` : 'database tests passed');
process.exit(bad ? 1 : 0);
