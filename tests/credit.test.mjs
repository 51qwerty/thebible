// Run: node tests/credit.test.mjs
import { creditParts, creditNodes, creditLine, creditText } from '../site/js/core/credit.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got)); } };
const mk = (tag, a, ...kids) => ({ tag, ...a, kids });

// Items without via: exactly what the viewer printed before.
const old = { attribution: 'Old credit.', license: 'Public domain', source_url: 'https://example.org/x' };
eq('no via: parts', creditParts(old), []);
eq('no via: nodes are only the base', creditNodes(old, 'Old credit. Public domain', mk), ['Old credit. Public domain']);
eq('no via: line', creditLine(old, mk), null);
eq('no via: text is the base', creditText(old, 'Old credit.'), 'Old credit.');
eq('no item', creditParts(undefined), []);

// open.bible: names the publisher and open.bible, both linked.
const ob = { via: 'open.bible', via_url: 'https://open.bible/bibles/x/', publisher: 'Biblica', publisher_url: 'https://www.biblica.com/' };
const nodes = creditNodes(ob, 'Base.', mk);
eq('ob: base first', nodes[0], 'Base.');
eq('ob: both links present', nodes.filter((n) => n && n.tag === 'a').map((n) => [n.href, n.kids[0]]),
  [['https://www.biblica.com/', 'Biblica'], ['https://open.bible/bibles/x/', 'open.bible']]);
eq('ob: text names both with addresses', creditText(ob, 'Base.'),
  'Base. Original publisher: Biblica (https://www.biblica.com/). Obtained through open.bible (https://open.bible/bibles/x/).');
eq('ob: line has two links', creditLine(ob, mk).filter((n) => n && n.tag === 'a').length, 2);

// CCEL: a link back to the work page.
const cc = { via: 'Christian Classics Ethereal Library', via_url: 'https://ccel.org/ccel/easton/bibledict' };
eq('ccel link', creditNodes(cc, 'B', mk).filter((n) => n && n.tag === 'a').map((n) => n.href), ['https://ccel.org/ccel/easton/bibledict']);
eq('ccel rel', creditNodes(cc, 'B', mk).find((n) => n && n.tag === 'a').rel, 'noopener noreferrer');

// Only web addresses become links (no javascript: URLs); the name is still shown.
eq('unsafe url is not a link', creditNodes({ via: 'X', via_url: 'javascript:alert(1)' }, 'B', mk), ['B', ' · ', 'Obtained through ', 'X']);

console.log(bad ? `${bad} failed` : 'credit: all passed');
process.exit(bad ? 1 : 0);
