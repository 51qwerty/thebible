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
const r = matcher('god | earth', true).ranges(v);
if (r.length !== 2) { bad++; console.log('FAIL ranges', r); }
console.log(bad ? `${bad} failed` : 'all passed');
process.exit(bad ? 1 : 0);
