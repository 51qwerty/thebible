// A missing part of a page must not be printed as the word "null": el() and fill() leave it out, and the browser's own
// append() and replaceChildren(), which would print it, are not given one.
// Run: node tests/dom.test.mjs
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

globalThis.document = {
  createElement: () => ({ dataset: {}, children: [], setAttribute() {}, addEventListener() {},
    append(...kids) { this.children.push(...kids.map(String)); }, replaceChildren(...kids) { this.children = kids.map(String); } }),
};
const { el, fill } = await import('../site/js/core/dom.js');

const parts = ['a', null, undefined, false, ['b', null], '', 0];
assert.deepEqual(el('p', {}, ...parts).children, ['a', 'b', '', '0']);
const box = el('div', {}, 'old');
fill(box, ...parts);
assert.deepEqual(box.children, ['a', 'b', '', '0']);

// The parts of a call, from just after its "(": the source text between the commas of its own level.
function partsOf(src, start) {
  const out = [];
  const open = []; // the brackets, quotes and ${ we are inside of
  let from = start;
  for (let i = start; ; i++) {
    const c = src[i];
    const top = open.at(-1);
    if (c === undefined) throw new Error('unclosed call');
    if (top === "'" || top === '"' || top === '`') {
      if (c === '\\') i++;
      else if (c === top) open.pop();
      else if (top === '`' && src.startsWith('${', i)) { open.push('{'); i++; }
    } else if (src.startsWith('//', i)) i = src.indexOf('\n', i);
    else if ('\'"`([{'.includes(c)) open.push(c);
    else if (')]}'.includes(c)) {
      if (!open.length) { out.push(src.slice(from, i).trim()); return out; }
      open.pop();
    } else if (c === ',' && !open.length) { out.push(src.slice(from, i).trim()); from = i + 1; }
  }
}
const risky = (src) => [...src.matchAll(/\.(?:append|prepend|replaceChildren|replaceWith|before|after)\(/g)]
  .flatMap((m) => partsOf(src, m.index + m[0].length)
    .filter((p) => /:\s*(?:null|undefined|false)$|^(?:null|undefined)$/.test(p) || (/^[\w.!?]+\s*&&/.test(p) && !/:\s*''$/.test(p)))
    .map((p) => `line ${src.slice(0, m.index).split('\n').length}: ${p.slice(0, 70)}`));
assert.equal(risky("a.append(el('p', {}, x ? 'y' : null), z);").length, 0); // inside el(): left out there
assert.equal(risky("a.append(x ? el('p', {}, 'a, b') : null, z);").length, 1);
assert.equal(risky("a.replaceChildren(b, ok && el('p'));").length, 1);

assert.equal(risky("a.append(x && y ? el('p') : '');").length, 0);

const root = new URL('../site/js/', import.meta.url);
const found = readdirSync(root, { recursive: true }).filter((f) => f.endsWith('.js'))
  .flatMap((f) => risky(readFileSync(new URL(f, root), 'utf8')).map((r) => `${f} ${r}`));
assert.deepEqual(found, [], 'use fill() from core/dom.js here');
console.log('dom: ok');
