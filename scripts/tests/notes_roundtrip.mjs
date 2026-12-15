// node scripts/tests/notes_roundtrip.mjs : store export/import and passcode-backup round trips (no browser needed).
import assert from 'node:assert/strict';
const m = new Map();
globalThis.localStorage = { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) };
globalThis.location = { pathname: '/' };
globalThis.document = { querySelector: () => null, querySelectorAll: () => [], createElement: () => ({}), body: { append() {} } };
const { store } = await import('../../site/js/core/store.js');
const { encrypt, decrypt, isEncrypted } = await import('../../site/js/viewers/crypt.js');

// an old export (no private/bookmarks/plans parts) still imports: nothing is lost
store.import(JSON.stringify({ app: 'thebible', version: 2, highlights: { 'Gen.1.1': 1 }, notes: { 'Gen.1': 'old note #creation' } }));
assert.equal(store.note('Gen.1'), 'old note #creation'); assert.equal(store.highlights()['Gen.1.1'], 1);

store.setNote('Gen.1.5', 'Mrs X is ill'); store.setPrivate('Gen.1.5', true);
const pub = store.export();
assert.ok(!pub.includes('Mrs X') && pub.includes('old note'));
const all = store.export({ all: true });
assert.ok(all.includes('Mrs X'));

// passcode backup round trip
const file = await encrypt(all, 'correct horse');
assert.ok(isEncrypted(file) && !file.includes('Mrs X'));
assert.equal(await decrypt(file, 'correct horse'), all);
await assert.rejects(decrypt(file, 'wrong'));

// import into an empty store restores the private note and its flag; importing twice duplicates nothing
m.clear();
store.import(await decrypt(file, 'correct horse'));
assert.equal(store.note('Gen.1.5'), 'Mrs X is ill'); assert.ok(store.isPrivate('Gen.1.5'));
const r = store.import(all);
assert.equal(r.combined.length, 0); assert.equal(store.note('Gen.1'), 'old note #creation');
console.log('notes round trips OK');
