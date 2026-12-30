import assert from 'node:assert/strict';
import { address, covers, meaning, outline, places, written } from '../site/js/core/syntax.js';

assert.equal(meaning([['in', 'beginning'], [1, 6]]), 'in · beginning');
assert.equal(meaning([['and', ''], [1, 3]]), 'and');
assert.equal(meaning([['in', 'beginning'], [1, 6]], 1), 'beginning');
for (const none of [0, [], undefined]) assert.equal(meaning(none), '');

// a Hebrew word is cut between its letters, each with its points; the pieces make up the word
const word = 'בְּרֵאשִׁ֖ית';
assert.equal(written(word, [1, 6], 0), 'בְּ');
assert.equal(written(word, [1, 6], 0) + written(word, [1, 6], 1), word);
assert.equal(written(word, 0, 0), word);

assert.deepEqual(address('3.16.4', 'John'), { b: 'John', c: 3, v: 16, i: 4 });
assert.deepEqual(address('Gen.3.16.4', 'Exod'), { b: 'Gen', c: 3, v: 16, i: 4 });
assert.deepEqual(places([[1, 2, 3, 2], [1, 3, 0, 1]]), [{ c: 1, v: 2, i: 3 }, { c: 1, v: 2, i: 4 }, { c: 1, v: 3, i: 0 }]);
assert.equal(covers([[1, 2, 3, 2]], 1, 2), true);
assert.equal(covers([[1, 2, 3, 2]], 2, 2), false);

// John 3:16 as it stands in content/syntax/macula-greek
const john = ['S', ['CL', ['CL', ['CL', ['ADV', 0], ['V', 2], ['S', 3, 4], ['O', 5, 6]], ['CL', 7, ['CL', ['CL', ['O', 8, ['np', 9, ['np', 10, 11]]], ['V', 12]], ['CL', 13, ['CL', ['CL', ['S', 14, ['np', 15, ['CL', ['V', 16], ['ADV', 17, 18]]]], ['ADV', 19], ['V', 20]], 21, ['CL', ['V', 22], ['O', 23, 24]]]]]]], 1]];
const rows = outline(john).map((c) => c.rows.map((r) => [r.role, r.words]));
assert.deepEqual(rows.slice(0, 4), [
  [['ADV', [0]], ['V', [2]], ['S', [3, 4]], ['O', [5, 6]]],
  [['', [7]], ['O', [8, 9, 10, 11]], ['V', [12]]],
  [['', [13]], ['S', [14, 15]], ['ADV', [19]], ['V', [20]]],
  [['', [21]], ['V', [22]], ['O', [23, 24]]],
]);
assert.deepEqual(outline(john)[2].rows[1].inner[0].rows.map((r) => r.role), ['V', 'ADV']); // "believing in him", inside the subject

// whatever the tree, every word is shown once
const all = (list) => list.flatMap((c) => c.rows.flatMap((r) => [...r.words, ...all(r.inner)]));
assert.deepEqual(all(outline(john)).sort((a, b) => a - b), Array.from({ length: 25 }, (_, i) => i));
console.log('syntax: all passed');
