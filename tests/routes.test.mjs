// Run: node tests/routes.test.mjs [path/to/built/data/map/starter/journeys.json]
// Tests the passage lookup for journey segments (site/js/core/routes.js) on a small fixed example, and, when given a
// built journeys.json, on the real Matthew data.
import { readFileSync } from 'node:fs';
import { parseRun, overlaps, where, segmentsIn, eventsIn, mentionOrder } from '../site/js/core/routes.js';

const order = Object.fromEntries(['Gen', 'Exod', 'Matt', 'Mark', 'Luke', 'John', 'Acts', 'Rom'].map((b, i) => [b, i]));
let bad = 0;
const ok = (cond, what) => { if (!cond) { bad++; console.log('FAIL', what); } };

ok(JSON.stringify(parseRun('Matt.4.12-Matt.4.13', order)) === '[[2,4,12],[2,4,13]]', 'parse range');
ok(JSON.stringify(parseRun('Acts.9.1', order)) === '[[6,9,1],[6,9,1]]', 'parse single verse');
ok(parseRun('Zzz.1.1', order) === null, 'unknown book');
ok(overlaps(['Matt.4.12-Matt.4.13'], { b: 'Matt', c: 4 }, order), 'chapter contains run');
ok(!overlaps(['Matt.4.12-Matt.4.13'], { b: 'Matt', c: 5 }, order), 'next chapter does not');
ok(overlaps(['Matt.4.25-Matt.5.2'], { b: 'Matt', c: 5 }, order), 'run crossing a chapter boundary');
ok(overlaps(['Mark.1.14'], { b: 'Mark' }, order) && !overlaps(['Mark.1.14'], { b: 'Matt' }, order), 'book scope');
ok(where(['Matt.4.12'], { b: 'Matt', c: 5 }, order) === 'near' && where(['Matt.4.12'], { b: 'Matt', c: 6 }, order) === null, 'near is one chapter');
ok(where(['Matt.4.12'], { b: 'Matt', c: 4 }, order) === 'in', 'in');
ok(where(['Matt.4.12'], { b: 'Matt' }, order) === 'in', 'book: in');

const route = { segs: [
  { ev: 1, from: 'a', to: 'b', r: ['Matt.2.22-Matt.2.23', 'Luke.2.39'] },
  { ev: 2, from: 'b', to: 'c', r: ['Matt.4.12', 'Mark.1.14'] },
  { ev: 3, from: 'c', to: 'd', r: ['Matt.8.5'] },
  { ev: 4, from: 'd', to: 'e', r: ['John.2.1'] }] };
const ids = (xs) => xs.map((x) => `${x.seg.ev}${x.near ? 'n' : ''}`).join(',');
ok(ids(segmentsIn(route, { b: 'Matt' }, order)) === '1,2,3', 'Matthew: its segments, in route order');
ok(ids(segmentsIn(route, { b: 'Matt', c: 4 }, order)) === '2', 'Matthew 4');
ok(ids(segmentsIn(route, { b: 'Matt', c: 3 }, order)) === '1n,2n', 'Matthew 3: chapters 2 and 4 are near');
ok(ids(segmentsIn(route, { b: 'Mark' }, order)) === '2', 'Mark shares the event of Matt 4:12');
ok(ids(segmentsIn(route, { b: 'Rom' }, order)) === '', 'nothing in Romans');
ok(eventsIn([{ r: ['Matt.4.12'] }, { r: ['John.1.1'] }], { b: 'Matt', c: 4 }, order).length === 1, 'eventsIn');

const places = [{ id: 'x', refs: ['Matt.8.5', 'Matt.2.1'] }, { id: 'y', refs: ['Matt.2.23'] }, { id: 'z', refs: ['Mark.1.9'] }, { id: 'w', refs: ['Matt.4.12', 'Matt.2.23'] }];
ok(mentionOrder(places, { b: 'Matt' }, order).map((p) => p.id).join('') === 'xyw', 'mention order by first verse (x at 2.1, y and w at 2.23, in list order)');
ok(mentionOrder(places, { b: 'Matt', c: 4 }, order).map((p) => p.id).join('') === 'w', 'chapter only');

if (process.argv[2]) {
  const j = JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const real = Object.fromEntries(['Gen', 'Exod', 'Matt', 'Mark', 'Luke', 'John', 'Acts'].map((b, i) => [b, i]));
  const jesus = j.routes.find((r) => r.id === 'jesus');
  const m = segmentsIn(jesus, { b: 'Matt' }, real);
  ok(m.length > 10, `Jesus in Matthew has segments (${m.length})`);
  ok(m.every((x) => x.seg.r.some((r) => r.startsWith('Matt.'))), 'every Matthew segment cites Matthew');
  const c4 = segmentsIn(jesus, { b: 'Matt', c: 4 }, real).filter((x) => !x.near);
  ok(c4.some((x) => x.seg.r.includes('Matt.4.12')), 'Matthew 4:12 (Jesus leaves for Galilee) is in chapter 4');
  const paul = j.routes.find((r) => r.id === 'paul1');
  ok(segmentsIn(paul, { b: 'Acts', c: 14 }, real).length > 0, 'Paul first journey has segments in Acts 14');
  console.log(`real data: Jesus in Matthew ${m.length} segments; Matt 4 ${c4.length}`);
}
console.log(bad ? `${bad} FAILED` : 'routes.test.mjs: all passed');
process.exit(bad ? 1 : 0);
