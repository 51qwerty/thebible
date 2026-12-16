import { matcher } from '../site/js/core/text.js';
let bad = 0;
const ok = (q, t, want, whole = true) => { if (matcher(q, whole).test(t) !== want) { bad++; console.log(`FAIL ${q} / ${t}`); } };
const v = 'In the beginning God created the heaven and the earth.';
ok('god earth', v, true);
ok('xyz | earth', v, true);
ok('xyz OR abc', v, false);
ok('"in the beginning"', v, true);
ok('beginning | zzz', v, true);
const r = matcher('god | earth', true).ranges(v);
if (r.length !== 2) { bad++; console.log('FAIL ranges', r); }
console.log(bad ? `${bad} failed` : 'all passed');
process.exit(bad ? 1 : 0);
