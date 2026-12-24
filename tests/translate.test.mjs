// Browser page translation must leave Hebrew and Greek alone: el() marks them translate="no".
import assert from 'node:assert/strict';

globalThis.document = {
  createElement: () => {
    const attrs = {};
    return { attrs, dataset: {}, setAttribute: (k, v) => { attrs[k] = v; }, addEventListener() {}, append() {} };
  },
};
const { el } = await import('../site/js/core/dom.js');
const of = (a) => el('p', a).attrs.translate;

for (const lang of ['he', 'hbo', 'grc', 'grc-Grek']) assert.equal(of({ lang }), 'no', lang);
for (const lang of ['en', 'es', 'el', 'heb-x', undefined]) assert.equal(of({ lang }), undefined, String(lang));
assert.equal(of({ translate: 'no' }), 'no'); // Scripture in another language
assert.equal(of({ lang: 'he', translate: 'yes' }), 'yes'); // an explicit choice wins
console.log('translate: ok');
