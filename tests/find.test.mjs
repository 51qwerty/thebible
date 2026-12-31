// Run: node tests/find.test.mjs
// Words typed in the top box that are not a passage, and which verses share a Berean footnote.
import { subject } from '../site/js/viewers/reader.js';
import { fits } from '../site/js/ui/find.js';
import { noteVerses } from '../site/js/ui/footnote.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got), 'want', JSON.stringify(want)); } };

eq('question words are set aside', ['What is baptism?', 'how to be saved', 'Who is Jesus?', 'what does the Bible say about divorce', 'I am worried'].map(subject),
  ['baptism', 'saved', 'jesus', 'divorce', 'worried']);
eq('a bare word is left alone', ['grief', 'How', 'prodigal son'].map(subject), ['grief', 'how', 'prodigal son']);
eq('every word must be in the title', [fits('Baptism', 'baptisms'), fits('Parables of the Prodigal Son', 'prodigal son'), fits('Sonship', 'son')], [true, true, false]);
eq('a verse takes its own footnote and its passage’s', [noteVerses('Mark', 16, 12), noteVerses('John', 8, 3), noteVerses('John', 3, 16)],
  [['16.12', '16.8'], ['8.3', '7.52'], ['3.16']]);

if (bad) process.exit(1);
console.log('find tests passed');
