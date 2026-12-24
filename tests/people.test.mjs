// Run: node tests/people.test.mjs
import { eraYear, findPeople, sharedNames, fatherLine } from '../site/js/core/people.js';

let bad = 0;
const ok = (cond, what) => { if (!cond) { bad++; console.log('FAIL', what); } };
const fold = (s) => s.toLowerCase();

ok(JSON.stringify(eraYear('-4003')) === '[4004,true]', '4004 BC');
ok(JSON.stringify(eraYear('0')) === '[1,true]', 'year 0 is 1 BC');
ok(JSON.stringify(eraYear('30')) === '[30,false]', 'AD 30');
const rows = [
  ['Abel', 'abel', 4, '', null, '', 'M', 'Abel'],
  ['Abraham', 'abraham', 200, 'Abram', null, '', 'M', 'Abraham'],
  ['Zechariah', 'z1', 9, '', null, '', 'M', 'Zechariah'],
  ['Zechariah', 'z2', 30, '', null, '', 'M', 'Zechariah'],
];
ok(findPeople(rows, '', fold).join() === '1,3,2,0', 'most named first');
ok(findPeople(rows, 'abram', fold).join() === '1', 'other names are searched');
ok(findPeople(rows, 'ab', fold).join() === '1,0', 'names that start with the search');
ok(findPeople(rows, '', fold, new Set([0, 2])).join() === '2,0', 'only some');
ok([...sharedNames(rows)].join() === 'Zechariah', 'shared names');
const people = { 0: { f: [1], lf: [1] }, 1: { f: [2] }, 2: { f: [0] } };
const line = await fatherLine(0, async (n) => people[n]);
ok(line.map((x) => `${x.n}${x.legal ? 'L' : ''}`).join() === '1L,2', 'line of fathers stops at a loop');

if (bad) process.exit(1);
console.log('people: ok');
