// The marks the importer writes in a book's text: references, small pictures, raised and lowered letters.
// Run: node tests/bookmarks.test.mjs
import assert from 'node:assert/strict';

globalThis.document = {
  createElement: (tag) => ({ tag, attrs: {}, children: [], dataset: {}, style: {}, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener() {},
    append(...kids) { this.children.push(...kids); } }),
};
const { bookText } = await import('../site/js/viewers/markup.js');

const show = (n) => (typeof n === 'string' ? n : `<${n.tag}>${n.tag === 'img' ? n.attrs.src : n.children.map(show).join('')}</${n.tag}>`);
const out = (text) => bookText({ goto() {} }, text).map(show).join('');
const png = 'data:image/png;base64,iVBORw0KGgo+/A=';

assert.equal(out('plain {words} and *stars*'), 'plain {words} and *stars*');
assert.equal(out('see {Ps.46.5|Ps. xlvi. 5}.'), 'see <button>Ps. xlvi. 5</button>.');
assert.equal(out('B{^|ab} and H{_|2}'), 'B<sup>ab</sup> and H<sub>2</sub>');
assert.equal(out(`the {img|${png}} sign`), `the <img>${png}</img> sign`);
assert.equal(out(`x{^|a {img|${png}}} y`), `x<sup>a <img>${png}</img></sup> y`);
assert.equal(out('{img|https://example.org/a.png}'), '{img|https://example.org/a.png}'); // only a picture held in the page
console.log('ok');
