// node scripts/tests/notes_roundtrip.mjs : store export/import and passcode round trips (no browser needed).
import assert from 'node:assert/strict';
const mk = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), m }; };
globalThis.location = { pathname: '/' };
globalThis.localStorage = mk();
const { store } = await import('../../site/js/core/store.js');
const KEY = 'thebible:v2';

// 1. migration: an old v2 blob (no tags/private) still reads
localStorage.setItem(KEY, JSON.stringify({ highlights: { 'Gen.1.1': 1 }, notes: { 'Gen.1': 'old note' } }));
assert.equal(store.note('Gen.1'), 'old note');
assert.deepEqual(store.allNotes(), [{ key: 'Gen.1', text: 'old note', tags: [], private: false }]);

// 2. tags, ranges, private
store.setNote('Gen.1.1-3', 'range note'); store.setTags('Gen.1.1-3', ['#Creation', 'creation', ' Life ']);
store.setNote('Gen.1.5', 'Mrs X is ill'); store.setPrivate('Gen.1.5', true);
assert.deepEqual(store.tags('Gen.1.1-3'), ['creation', 'life']);
const pub = JSON.parse(store.export(false));
assert.ok(!('Gen.1.5' in pub.notes) && 'Gen.1.1-3' in pub.notes && !JSON.stringify(pub).includes('Mrs X'));
const full = store.export(true);
assert.ok(full.includes('Mrs X'));

// 3. import round trip into a fresh store state
localStorage.setItem(KEY, JSON.stringify({ highlights: {}, notes: {} }));
store.import(full);
assert.equal(store.note('Gen.1.5'), 'Mrs X is ill'); assert.ok(store.isPrivate('Gen.1.5'));
assert.deepEqual(store.tags('Gen.1.1-3'), ['creation', 'life']); assert.equal(store.highlights()['Gen.1.1'], 1);
assert.throws(() => store.import('{"app":"other"}'));

// 4. passcode
await store.enable('hunter2'); await store.flush();
const stored = localStorage.getItem(KEY);
assert.ok(!stored.includes('Mrs X') && !stored.includes('range note') && stored.includes('"enc"'));
assert.ok(store.encrypted() && !store.locked());
store.setNote('Ps.23', 'while unlocked'); store.toggleHighlight('Ps.23.1'); await store.flush();
store.lock();
assert.ok(store.locked()); assert.equal(store.note('Ps.23'), '');
store.toggleHighlight('Ps.23.2');                       // highlights work while locked, notes untouched
store.setNote('Ps.23', 'must be ignored');
assert.throws(() => store.export());
assert.equal(await store.unlock('wrong'), false);
assert.equal(await store.unlock('hunter2'), true);
assert.equal(store.note('Ps.23'), 'while unlocked'); assert.equal(store.note('Gen.1.5'), 'Mrs X is ill');
assert.equal(store.highlights()['Ps.23.2'], 1);
// 5. turning it off restores plain storage with nothing lost
await store.disable();
const plain = JSON.parse(localStorage.getItem(KEY));
assert.ok(!plain.enc && plain.notes['Ps.23'] === 'while unlocked' && plain.private['Gen.1.5'] === 1);
console.log('notes round trips OK');
