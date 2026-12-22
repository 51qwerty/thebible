// Chapter 0: the Prologue of Sirach in Brenton (scripts/import_brenton.py). Only a book that the manifest marks with `zero`
// has a chapter 0, and only in the texts that list the book in features.zero. Run: node tests/chapter0.test.mjs
// Offline: a sample manifest and a fake fetch; nothing is read from site/data.
globalThis.location = new URL('https://example.test/');
const store = new Map();
globalThis.localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) };

const { setBooks, parseRef, parseOsis, fmtRef, step, firstChapter, validChapter } = await import('../site/js/core/refs.js');
const { chapterOf, chaptersOf } = await import('../site/js/core/text.js');
const { fromHash, toHash, load } = await import('../site/js/core/state.js');

let bad = 0;
const is = (what, got, want) => {
  if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log(`FAIL ${what}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`); }
};

setBooks([
  { id: 'Wis', name: 'Wisdom', ch: 19, t: 'AP', zero: undefined },
  { id: 'Sir', name: 'Sirach', ch: 51, t: 'AP', zero: ['brenton'] },
  { id: 'Bar', name: 'Baruch', ch: 5, t: 'AP' },
  { id: 'Matt', name: 'Matthew', ch: 28, t: 'NT' },
]);

// references
is('Sir 0:1', parseRef('Sir 0:1'), { b: 'Sir', c: 0, v: 1, ve: undefined });
is('Sirach 0', parseRef('Sirach 0'), { b: 'Sir', c: 0, v: null, ve: undefined });
is('Sirach 0:2-4', parseRef('Sirach 0:2-4'), { b: 'Sir', c: 0, v: 2, ve: 4 });
is('Sirach 1:1', parseRef('Sirach 1:1'), { b: 'Sir', c: 1, v: 1, ve: undefined });
is('Sirach 52 is not a chapter', parseRef('Sirach 52'), null);
is('Matt 0 is not a chapter', parseRef('Matt 0'), null);
is('Wis 0 is not a chapter', parseRef('Wis 0:1'), null);
is('a name without a number is chapter 1', parseRef('Sirach').c, 1);
is('osis', parseOsis('Sir.0.3'), { b: 'Sir', c: 0, v: 3, ve: undefined });
is('osis range', parseOsis('Sir.0.3-Sir.0.5'), { b: 'Sir', c: 0, v: 3, ve: 5 });
is('format', fmtRef({ b: 'Sir', c: 0, v: 1 }), 'Sirach 0:1');
is('format, whole chapter', fmtRef({ b: 'Sir', c: 0 }), 'Sirach 0');
is('first chapter of Sirach', firstChapter({ id: 'Sir', zero: ['brenton'] }), 0);
is('first chapter, pane without chapter 0', firstChapter({ id: 'Sir', zero: ['brenton'] }, () => false), 1);
is('first chapter of Wisdom', firstChapter({ id: 'Wis' }), 1);
is('valid 0', validChapter({ b: 'Sir', c: 0 }), true);
is('invalid 0', validChapter({ b: 'Wis', c: 0 }), false);
is('invalid -1', validChapter({ b: 'Sir', c: -1 }), false);

// next and previous
is('Wis 19 next', step({ b: 'Wis', c: 19 }, 1), { b: 'Sir', c: 0 });
is('Sir 0 next', step({ b: 'Sir', c: 0 }, 1), { b: 'Sir', c: 1 });
is('Sir 1 previous', step({ b: 'Sir', c: 1 }, -1), { b: 'Sir', c: 0 });
is('Sir 0 previous', step({ b: 'Sir', c: 0 }, -1), { b: 'Wis', c: 19 });
is('Sir 51 next', step({ b: 'Sir', c: 51 }, 1), { b: 'Bar', c: 1 });
is('Bar 1 previous', step({ b: 'Bar', c: 1 }, -1), { b: 'Sir', c: 51 });
// a pane whose texts have no chapter 0 steps over it
const without = (id, c) => c !== 0;
is('no chapter 0 here: Wis 19 next', step({ b: 'Wis', c: 19 }, 1, without), { b: 'Sir', c: 1 });
is('no chapter 0 here: Sir 1 previous', step({ b: 'Sir', c: 1 }, -1, without), { b: 'Wis', c: 19 });
// other books are unchanged
is('Matt 1 previous', step({ b: 'Matt', c: 1 }, -1), { b: 'Bar', c: 5 });
is('Matt 1 next', step({ b: 'Matt', c: 1 }, 1), { b: 'Matt', c: 2 });
is('Matt 28 next', step({ b: 'Matt', c: 28 }, 1), null);

// shards: a text without chapter 0 reads as before, one with it adds it in front
const sir = { b: 'Sir', c: [['a1'], ['b1', 'b2']], c0: ['p1', 'p2'] };
const bar = { b: 'Bar', c: [['x']] };
is('chapterOf 0', chapterOf(sir, 0), ['p1', 'p2']);
is('chapterOf 1', chapterOf(sir, 1), ['a1']);
is('chapterOf 2', chapterOf(sir, 2), ['b1', 'b2']);
is('chapterOf 3', chapterOf(sir, 3), undefined);
is('chapterOf 0 where there is none', chapterOf(bar, 0), undefined);
is('chapterOf null shard', chapterOf(null, 0), undefined);
is('chaptersOf with chapter 0', chaptersOf(sir).map(([n]) => n), [0, 1, 2]);
is('chaptersOf without', chaptersOf(bar).map(([n]) => n), [1]);

// the address and the saved state keep chapter 0
is('hash chapter 0', fromHash('#Sir.0.1').passage, { b: 'Sir', c: 0, v: 1, ve: undefined });
is('hash chapter 0 whole', fromHash('#Sir.0').passage.c, 0);
is('hash without chapter', fromHash('#Sir').passage.c, 1);
is('hash with nonsense', fromHash('#Sir.x.2').passage.c, 1);
is('hash round trip', toHash({ panes: [] }, { b: 'Sir', c: 0, v: 2 }), '#Sir.0.2');
store.set('thebible:ws:v2', JSON.stringify({ place: { b: 'Sir', c: 0 }, recent: [{ b: 'Sir', c: 0, v: 1 }, { b: 'Sir', c: -3 }] }));
is('saved place and recent', [load().place?.c, load().recent.length], [0, 1]);

// data.js: getChapter and hasZero, through a fake fetch
const files = { 'data/text/brenton/Sir.json?v=h1': sir, 'data/text/kjv/Matt.json?v=h2': { b: 'Matt', c: [['m1']] } };
const data = await import('../site/js/core/data.js');
const manifest = {
  books: [], items: [
    { id: 'brenton', type: 'bible', h: 'h1', books: ['Sir'], features: { zero: ['Sir'] } },
    { id: 'kjv', type: 'bible', h: 'h2', books: ['Matt'], features: {} },
  ],
};
globalThis.fetch = async (url) => (url === 'data/manifest.json' ? { ok: true, json: async () => manifest } : url in files ? { ok: true, json: async () => files[url] } : { ok: false, status: 404 });
await data.loadManifest();
is('hasZero brenton Sir', data.hasZero('brenton', 'Sir'), true);
is('hasZero kjv Matt', data.hasZero('kjv', 'Matt'), false);
is('hasZero unknown text', data.hasZero('nope', 'Sir'), false);
is('getChapter 0', await data.getChapter('brenton', 'Sir', 0), ['p1', 'p2']);
is('getChapter 2', await data.getChapter('brenton', 'Sir', 2), ['b1', 'b2']);
is('getChapter 0 of a text without one', await data.getChapter('kjv', 'Matt', 0), []);
is('getChapter 1', await data.getChapter('kjv', 'Matt', 1), ['m1']);

console.log(bad ? `${bad} failed` : 'all passed');
process.exit(bad ? 1 : 0);
