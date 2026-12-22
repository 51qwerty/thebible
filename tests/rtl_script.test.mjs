// Run: node tests/rtl_script.test.mjs
// Every viewer that sets text direction for an item passes the item's script to isRtl, so Kurdish in Arabic script
// is right to left and Kurdish in Latin script is not. The one-argument form is allowed only for a gloss language.
import { readFileSync, readdirSync } from 'node:fs';
import { isRtl } from '../site/js/core/lang.js';

let bad = 0;
const eq = (name, got, want) => { if (JSON.stringify(got) !== JSON.stringify(want)) { bad++; console.log('FAIL', name, JSON.stringify(got), 'want', JSON.stringify(want)); } };

eq('ku Arab', isRtl('ku', 'Arab'), true);
eq('ku Latn', isRtl('ku', 'Latn'), false);
eq('ku no script', isRtl('ku'), false);
eq('zh Hant', isRtl('zh', 'Hant'), false);

const dir = new URL('../site/js/viewers/', import.meta.url);
let calls = 0;
for (const f of readdirSync(dir).filter((n) => n.endsWith('.js'))) {
  const src = readFileSync(new URL(f, dir), 'utf8');
  for (const m of src.matchAll(/\bisRtl\(([^()]*(?:\([^()]*\)[^()]*)*)\)/g)) {
    if (/^\s*import/.test(m[0])) continue;
    calls++;
    const arg = m[1].trim();
    const ok = /,\s*[\w.]+\.script\s*$/.test(arg) || /^[\w.]*gloss_lang$/.test(arg);
    if (!ok) { bad++; console.log('FAIL', f, m[0]); }
  }
}
eq('calls found', calls >= 9, true);
console.log(bad ? `${bad} failed` : `ok (${calls} calls checked)`);
process.exit(bad ? 1 : 0);
