// Run: node tests/phone.test.mjs
// The phone layout must not reach tablets or desktop windows: which screens count as a phone (site/js/core/phone.js),
// and every rule of site/css/phone.css hanging on body.is-phone.
import { readFileSync } from 'node:fs';
import { PHONE } from '../site/js/core/phone.js';

let bad = 0;
const check = (ok, what) => { if (!ok) { bad++; console.log('FAIL', what); } };

// Just enough of a media query: a list of alternatives, each a chain of pointer, max-width and max-height (16px rem).
const matches = ({ w, h, touch }) => PHONE.split(',').some((alt) => alt.split(' and ').every((part) => {
  const [, key, value] = part.trim().match(/^\((pointer|max-width|max-height):\s*([\w.]+)\)$/) || [];
  if (key === 'pointer') return value === 'coarse' && touch;
  if (key === 'max-width') return w <= parseFloat(value) * 16;
  if (key === 'max-height') return h <= parseFloat(value) * 16;
  throw new Error(`unknown part ${part}`);
}));
const screens = [
  ['iPhone upright', 390, 664, true, true], ['small phone', 320, 568, true, true], ['large phone upright', 430, 740, true, true],
  ['iPhone sideways', 750, 342, true, true], ['large phone sideways', 932, 380, true, true],
  ['iPad mini upright', 768, 1024, true, false], ['iPad 11 upright', 834, 1194, true, false], ['small tablet upright', 600, 960, true, false],
  ['iPad sideways', 1080, 810, true, false], ['narrow desktop window', 390, 664, false, false], ['short desktop window', 900, 450, false, false],
];
for (const [name, w, h, touch, phone] of screens) check(matches({ w, h, touch }) === phone, `${name} should ${phone ? '' : 'not '}be a phone`);

// Outside @media and comments, every selector is scoped to the phone, except the one that hides what only a phone shows.
const css = readFileSync(new URL('../site/css/phone.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
for (const [, list] of css.matchAll(/([^{}]+)\{[^{}]*\}/g)) {
  const selectors = list.trim().replace(/:is\([^)]*\)/g, '').split(',').map((s) => s.trim()).filter(Boolean);
  if (selectors.join() === '.phone-only,.studybar') continue;
  for (const s of selectors) check(/^body\.is-phone[\s.\[:]/.test(`${s} `), `not scoped to the phone: ${s}`);
}
console.log(bad ? `${bad} failed` : 'phone tests passed');
process.exit(bad ? 1 : 0);
