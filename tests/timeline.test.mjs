// Run: node tests/timeline.test.mjs
import { tracksOf, extent, ticks, layout, inChapter, nearChapter, parseYear, findEvents, madeFrom } from '../site/js/core/timeline.js';

let bad = 0;
const ok = (cond, what) => { if (!cond) { bad++; console.log('FAIL', what); } };
const fold = (s) => s.toLowerCase();

ok(tracksOf({}).length === 4 && tracksOf({ tracks: [{ id: 'ussher' }] })[0].id === 'ussher', 'the lines come with the data');
ok(extent([{ y: -10 }, { y: 5, e: 50 }]).join() === '-30,90', 'the ends have room');

// 100 BC is -99 and AD 100 is 100: round years in both eras, and AD 1 between them.
ok(ticks(-250, 250, 1).join() === '-199,-99,1,100,200', `marks every 100 years: ${ticks(-250, 250, 1)}`);
ok(ticks(-3, 4, 100).join() === '-3,-2,-1,0,1,2,3,4', `every year, without a year 0 gap: ${ticks(-3, 4, 100)}`);
ok(ticks(500, 900, 1).join() === '500,600,700,800,900', 'after AD 1 only');
for (const ppy of [0.15, 0.6, 2.5, 10, 80]) {
  const t = ticks(-5900, 1700, ppy);
  ok(t.every((y, i) => !i || (y - t[i - 1]) * ppy >= 50), `marks do not run into each other at ${ppy}`);
}

ok(madeFrom([{ i: 'x' }, { i: 'y', r: ['x'] }, { i: 'z', r: ['y'] }], 'x').map((e) => e.i).join() === 'y', 'what was made from an entry');

const events = [
  { i: 'a', y: 0, p: 2, t: 'small' }, { i: 'b', y: 0, p: 0, t: 'great' }, { i: 'c', y: 1, p: 2, t: 'small too' },
  { i: 'd', y: 100, p: 2, t: 'far' }, { i: 'e', y: 200, e: 299, p: 1, t: 'long' },
];
const l = layout(events, { from: 0, ppy: 1, lanes: 2, width: () => 40 });
const lane = (i) => l.placed.find((p) => p.e.i === i);
ok(lane('b').lane === 0 && lane('a').lane === 1, 'the greater event is placed first');
ok(l.more.length === 1 && l.more[0].list[0].i === 'c', 'what finds no room is counted, not lost');
ok(lane('e').band && lane('e').w === 100 && !lane('d').band, 'an event with a length is as wide as its years');
ok(l.placed.length + l.more.reduce((n, m) => n + m.list.length, 0) === events.length, 'every event is there');
for (const p of l.placed) for (const q of l.placed) ok(p === q || p.lane !== q.lane || p.x + p.w <= q.x || q.x + q.w <= p.x, 'nothing overlaps');

const told = [{ v: ['Gen.2.4-Gen.4.2'] }, { v: ['Exod.3.1', 'Gen.9.9'] }, {}];
ok(inChapter(told, 'Gen', 3).length === 1 && inChapter(told, 'Gen', 9)[0] === told[1] && !inChapter(told, 'Exod', 2).length, 'events of a chapter');
ok(nearChapter(told, 'Gen', 8) === told[0] && nearChapter(told, 'Exod', 1) === told[1] && !nearChapter(told, 'John', 1), 'the nearest chapter with an event');

ok(parseYear('586 BC') === -585 && parseYear('b.c. 586') === -585 && parseYear('AD 70') === 70 && parseYear('325') === 325, 'typed years');
ok(parseYear('70 judges') === null && parseYear('Nicaea') === null && parseYear('') === null, 'not a year');
ok(parseYear('586 a. C.', [[(n) => `${n} a. C.`, true]]) === -585, 'a year in the reader’s language');
ok(findEvents([{ t: 'The Council of Nicaea' }, { t: 'Council of Trent' }], 'nicaea council', fold).length === 1, 'every word is searched for');

if (bad) process.exit(1);
console.log('timeline: ok');
