import { matcher } from '../site/js/core/text.js';
let bad = 0;
const ok = (q, t, want, whole = true) => { if (matcher(q, whole).test(t) !== want) { bad++; console.log(`FAIL ${q} / ${t}`); } };
const v = 'In the beginning God created the heaven and the earth.';
ok('god earth', v, true);
ok('xyz | earth', v, true);
ok('xyz OR abc', v, false);
ok('"in the beginning"', v, true);
ok('beginning | zzz', v, true);
// Arabic (LANG-03): Allah typed plain, or as written in the vowelled Van Dyck text (alef wasla, shadda and fatha in either order)
const allah = ['\u0627\u0644\u0644\u0647', '\u0671\u0644\u0644\u064e\u0651\u0647\u064f', '\u0671\u0644\u0644\u0651\u064e\u0647\u064f', '\u0627\u0644\u0644\u0651\u0670\u0647', 'ال\u0640لـه'];
for (const q of allah) for (const t of allah) ok(q, `\u0641\u064a \u0627\u0644\u0628\u062f\u0621 ${t} \u062e\u0644\u0642`, true, false);
// Modern Greek (LANG-05): the text has single accents; a search typed with old accents, or none, finds it, and either form of sigma
const john = 'Διότι τόσον ηγάπησεν ο Θεός τον κόσμον';
for (const q of ['Θεός', 'Θεὸς', 'θεος', 'ΘΕΟΣ', 'ἠγάπησεν', 'κόσμον', 'κοσμον']) ok(q, john, true, false);
ok('λόγος', john, false, false);
// Indian scripts (LANG-06): vowels are marks and must match; the nukta and joiners need not; words are not cut at a mark
for (const [q, t, want] of [['दिन', 'दान', false], ['दिन', 'उस दिन हुआ', true], ['राम', 'रोमी', false], ['ரோம', 'ராம', false], ['দিন', 'দান', false],
  ['ਦਿਨ', 'ਦਾਨ', false], ['દિન', 'દાન', false], ['ದಿನ', 'ದಾನ', false], ['రామ', 'రోమ', false], ['ज़मीन', 'जमीन पर', true], ['जमीन', 'ज़मीन', true],
  ['दि', 'दिन', false], ['परमेश्वर', 'परमेश्वर ने', true], ['"आदि में"', 'आदि में परमेश्वर', true], ['ক্ষ', 'ক্\u200dষ', true]]) ok(q, t, want);
ok('दि', 'दिन', true, false);
const hi = 'उस दिन, हुआ';
if (JSON.stringify(matcher('दिन', true).ranges(hi)) !== '[[3,6]]') { bad++; console.log('FAIL hindi ranges', matcher('दिन', true).ranges(hi)); }
const r = matcher('god | earth', true).ranges(v);
if (r.length !== 2) { bad++; console.log('FAIL ranges', r); }
console.log(bad ? `${bad} failed` : 'all passed');
process.exit(bad ? 1 : 0);
