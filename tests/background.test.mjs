// The background reader puts every word of every text on the page, and offers chapters to jump to.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

class Node {
  constructor() { this.kids = []; this.dataset = {}; }
  append(...k) { this.kids.push(...k); }
  prepend(...k) { this.kids.unshift(...k); }
  setAttribute() {}
  addEventListener() {}
  get textContent() { return this.kids.map((k) => (typeof k === 'string' ? k : k.textContent)).join(''); }
  querySelector(tag) {
    for (const k of this.kids) if (typeof k !== 'string') { const f = k.tag === tag ? k : k.querySelector(tag); if (f) return f; }
    return null;
  }
}
globalThis.document = { createElement: (tag) => Object.assign(new Node(), { tag }) };
const { render, hasChapters } = await import('../site/js/viewers/background.js');

const words = (nodes) => nodes.map((n) => (typeof n === 'string' ? n : n[0] !== 'm' && Array.isArray(n.at(-1)) ? words(n.at(-1)) : '')).join('');
// every character of `want`, in order, among those shown (the reader adds marks, numbers and chapter headings)
const inOrder = (want, shown) => { let i = 0; for (const c of shown) if (c === want[i]) i++; return i === want.length; };

let files = 0;
for (const id of ['josephus', 'apostolic-fathers']) {
  const dir = new URL(`../content/background/${id}/`, import.meta.url);
  for (const name of readdirSync(dir).filter((f) => f !== 'meta.json')) {
    const d = JSON.parse(readFileSync(new URL(name, dir), 'utf8'));
    for (const book of d.books) {
      const state = { chapters: [], chapter: '', byChapter: hasChapters(book.nodes) };
      const page = document.createElement('div');
      page.append(...render(book.nodes, state));
      assert.ok(inOrder(words(book.nodes).replace(/\s/g, ''), page.textContent.replace(/\s/g, '')), `${name} ${book.n}`);
      assert.ok(state.chapters.length, `${name} ${book.n}: nothing to jump to`);
    }
    files++;
  }
}
assert.equal(files, 26);
console.log('background reader: ok');
