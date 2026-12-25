import assert from 'node:assert/strict';
import { volumesFor } from '../site/js/viewers/commentary.js';

const item = { volumes: [{ url: 'a', books: ['Gen'] }, { url: 'b', books: ['Isa', 'Jer'] }] };
assert.deepEqual(volumesFor(item, 'Isa').map((v) => v.url), ['b']);
assert.deepEqual(volumesFor({}, 'Gen'), []);
console.log('volumes: ok');
