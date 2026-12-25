import assert from 'node:assert/strict';
import { textOf, workCredit } from '../site/js/ui/quote.js';

const t = (s) => ({ nodeType: 3, nodeName: '#text', nodeValue: s, childNodes: [] });
const n = (nodeName, ...childNodes) => ({ nodeType: 1, nodeName, childNodes });

assert.equal(textOf(n('P', t('For '), n('EM', t('God')), t(' so\nloved'), n('BR'), t('the world'))), 'For God so\nloved\nthe world');
assert.equal(textOf(n('UL', n('LI', t('one'), n('UL', n('LI', t('inner')))), n('LI', t('two')))), 'one\ninner\ntwo');
assert.equal(textOf(n('TABLE', n('TR', n('TD', t('a')), n('TD', t('b'))), n('TR', n('TD', t('c'))))), 'a\tb\nc');

const credit = workCredit({ name: 'Henry', attribution: 'Matthew Henry.', license: 'Public domain', source_url: 'https://example.org/a' }, ['https://example.org/v1', undefined, 'https://example.org/a']);
assert.equal(credit, 'Henry. Matthew Henry. Public domain https://example.org/a https://example.org/v1');
console.log('quote: ok');
