import { contextGlosses, verseMatches, usageHeads } from '../site/js/core/align.js';
import { runs, clipRuns } from '../site/js/core/richtext.js';
let bad = 0;
const eq = (what, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log(`FAIL ${what}: ${JSON.stringify(got)} (wanted ${JSON.stringify(want)})`); } };

const glosses = {
  H853: ['(object marker)', '', [], []],
  H1121: ['son', '', ['age', 'child', 'of', 'son'], ['young']],
  G846: ['them', '', ['her', 'it', 'one', 'the', 'other'], []],
  G3056: ['word', '', ['account', 'cause', 'matter', 'mouth', 'preaching', 'reason', 'saying', 'speech', 'thing', 'tidings', 'word', 'work'], []],
};
const gl = (t, text) => contextGlosses(t, glosses, text).map((g) => g.g);
eq('object marker', gl([['את', '', 'H853', 'HTo']], 'In the beginning'), ['(object marker)']);
eq('noun not glossed by "of"', gl([['בני', '', 'H1121', 'HNcmpc']], 'the name of the land'), ['son']);
eq('pronoun not glossed by an article', gl([['αὐτόν', '', 'G846', 'P-ASM']], 'Then the devil left him'), ['them']);
eq('late rendering found', verseMatches('Word', [['λόγος', '', 'G3056', 'N-NSM']], glosses, {}), ['G3056']);
eq('X marks an idiom', usageHeads('account, X concerning, doctrine')[0], ['account', 'doctrine']);
eq('a note is not a rendering', usageHeads('[as such unrepresented in English].'), [[], []]);

eq('marks', runs('a *b* {John.3.1|John 3:1}.'), [{ s: 'a ' }, { s: 'b', em: true }, { s: ' ' }, { s: 'John 3:1', ref: 'John.3.1' }, { s: '.' }]);
eq('clip never cuts a mark', clipRuns(runs('see {John.3.1|John 3:1} now'), 9).map((r) => r.s).join(''), 'see John…');

console.log(bad ? `${bad} failed` : 'word matching: all passed');
process.exit(bad ? 1 : 0);
