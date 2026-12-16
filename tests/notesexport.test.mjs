// Run: node tests/notesexport.test.mjs
import { asText, asDocx, docxParts } from '../site/js/core/notesexport.js';
import { execFileSync } from 'node:child_process';

let bad = 0;
const ok = (name, cond) => { if (!cond) { bad++; console.log('FAIL', name); } };
const list = [{ ref: 'John 3:16', text: 'love <all> & "more"\u0001\nsecond line\n\nאֱלֹהִים θεός' }];
ok('text', asText(list, '2026-01-01') === `My notes (2026-01-01)\n\nJohn 3:16\n${list[0].text}\n`);
const doc = docxParts(list, '2026-01-01')['word/document.xml'];
ok('escaped', doc.includes('love &lt;all&gt; &amp; &quot;more&quot;') && !doc.includes('\u0001'));
// Python's zipfile and XML parser must accept the document
const check = `import io,sys,zipfile,xml.dom.minidom as m
z=zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())); assert z.testzip() is None
[m.parseString(z.read(n)) for n in z.namelist()]
assert 'θεός' in z.read('word/document.xml').decode()
print(len(z.namelist()))`;
ok('docx opens', execFileSync('python3', ['-I', '-c', check], { input: asDocx(list, '2026-01-01') }).toString().trim() === '5');
console.log(bad ? `${bad} failed` : 'notes export: all passed');
process.exit(bad ? 1 : 0);
