// Run: node tests/wordlookup.test.mjs
import { candidates, wordsIn, fromFirstSense } from '../site/js/core/wordlookup.js';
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
// Arabic (LANG-03): vowel marks, alef wasla and tatweel fold away; hamza on alef folds to a plain alef. scripts/lang_rules.py does the same.
eq('arabic Allah, vowelled', fold('\u0671\u0644\u0644\u064e\u0651\u0647\u064f', 'ar'), '\u0627\u0644\u0644\u0647');
eq('arabic Allah, marks in the other order', fold('\u0671\u0644\u0644\u0651\u064e\u0647\u064f', 'ar'), fold('\u0627\u0644\u0644\u0647', 'ar'));
eq('arabic alef with hamza', fold('\u0623\u064e\u0628\u0652', 'ar'), '\u0627\u0628');
eq('arabic tatweel', fold('\u0627\u0644\u0644\u0640\u0647', 'ar'), '\u0627\u0644\u0644\u0647');
eq('hindi keeps its vowels', fold('दिन', 'hi'), 'दिन'); // scripts/lang_rules.py does the same (tests/test_wiktionary.py)
eq('tamil keeps its vowels', fold('ரோம', 'ta'), 'ரோம');
// The languages added with their Wiktionary lists; scripts/lang_rules.py does the same (tests/test_wiktionary.py).
eq('finnish keeps its own letters', fold('Ää', 'fi'), 'ää');
eq('croatian drops pitch, keeps ć', fold('ȁć', 'hr'), 'ać');
eq('yoruba keeps its marks', fold('Ọ́rọ̀', 'yo'), 'ọ́rọ̀');
eq('lithuanian drops stress', fold('ė́', 'lt'), 'ė');
eq('persian joiner', fold('\u0645\u06cc\u200c\u0634', 'fa'), '\u0645\u06cc\u0634');
eq('chinese joins the next characters', candidates('耶', 'zh', ['穌']), ['耶穌', '耶']);
eq('webster popup starts at the definition', fromFirstSense('Ab, n.\nEtym: [L.]\nDefn: A month.'), 'Defn: A month.');
eq('an entry without one is shown from the top', fromFirstSense('Ab, n.'), 'Ab, n.');
console.log(bad ? `${bad} failed` : 'word lookup: all passed');
process.exit(bad ? 1 : 0);
