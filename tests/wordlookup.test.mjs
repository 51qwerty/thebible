// Run: node tests/wordlookup.test.mjs
import { candidates, wordsIn } from '../site/js/core/wordlookup.js';
import { fold } from '../site/js/core/fold.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got)); } };
eq('english possessive', candidates("Lord’s", 'en'), ['Lord’s', 'Lord']);
eq('hyphen', candidates('well-beloved', 'en'), ['well-beloved', 'well', 'beloved']);
eq('french elision', candidates("l’homme", 'fr'), ['l’homme', 'homme']);
eq('vietnamese syllables', candidates('Đức', 'vi', ['Chúa', 'Trời']), ['Đức Chúa Trời', 'Đức Chúa', 'Đức']);
eq('korean particle', candidates('하나님이', 'ko'), ['하나님이', '하나님', '하나', '하', ]);
eq('segmenting', wordsIn('In the beginning, God—created.', 'en').map((w) => w.word), ['In', 'the', 'beginning', 'God', 'created']);
eq('positions', wordsIn('a bc', 'en').map((w) => w.at), [0, 2]);
// Greek (LOOK-01): accents, breathings, capitals and the three sigmas fold to one key; scripts/lang_rules.py does the same.
eq('greek accents', fold('λόγος', 'grc'), 'λογοσ');
eq('greek final sigma', fold('λόγος', 'grc'), fold('λόγοσ', 'grc'));
eq('greek lunate sigma', fold('πᾶσιϲ', 'grc'), 'πασισ');
eq('greek capital with breathing', fold('Ἀθηναίων', 'grc'), 'αθηναιων');
eq('greek capital sigma at the end', fold('ΛΌΓΟΣ', 'grc'), 'λογοσ');
eq('greek elision', fold('ἀλλʼ', 'grc'), 'αλλ');
eq('other languages keep their sigma', fold('ς', 'en'), 'ς');
console.log(bad ? `${bad} failed` : 'word lookup: all passed');
process.exit(bad ? 1 : 0);
