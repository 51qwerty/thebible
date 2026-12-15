import { copy } from './core/dom.js';

const $ = (s) => document.querySelector(s);
const TYPES = {
  bible: ['Bible version (English)', 'text.json', 'Verse text as JSON (the format in your old convertedJson folder works as is). Optional redletter.json marks the words of Jesus.'],
  translation: ['Translation (another language)', 'text.json', 'Same format as a Bible version.'],
  original: ['Original-language text (Hebrew or Greek)', 'text.json', 'Word-tagged text. Convert an OSIS XML or Nestle-style CSV file with the command line below.'],
  lexicon: ['Lexicon or dictionary', 'dictionary.json (or hebrew.json and greek.js for Strong\'s)', 'Add "kind":"dictionary" or "kind":"strongs" to the meta.json.'],
  crossrefs: ['Cross references', 'xrefs.json', 'A JSON object such as {"Gen.1.1":["John.1.1","Heb.11.3"]}.'],
  commentary: ['Commentary', 'commentary.json', 'A JSON object: book id, then chapter, then a list of {"vs":1,"ve":3,"text":"..."} entries.'],
  map: ['Map and places', 'places.json (+ optional basemap image)', 'A list of places with id, name, lat, lon and optional verse refs.'],
  manuscript: ['Manuscript or edition notes', 'images.json (optional)', 'A list of {"label","url","ref"} images, or just the description.'],
};
const FIELDS = ['id', 'name', 'short', 'lang', 'license', 'source', 'description', 'order', 'bounds'];
const typeSel = $('#type');
Object.entries(TYPES).forEach(([k, v]) => typeSel.append(new Option(v[0], k)));
let fileName = '';

function meta() {
  const type = typeSel.value;
  const m = { id: $('#id').value.trim(), type, name: $('#name').value.trim() };
  for (const f of FIELDS.slice(2)) {
    const v = $(`#${f}`).value.trim();
    if (!v) continue;
    if (f === 'order') m.order = parseInt(v, 10) || undefined;
    else if (f === 'bounds') m.bounds = v.split(',').map(Number);
    else m[f] = v;
  }
  if (type === 'lexicon') m.kind = /strong/i.test(`${m.id}${m.name}`) ? 'strongs' : 'dictionary';
  return m;
}

function render() {
  const type = typeSel.value;
  const m = meta();
  $('#help').textContent = `${TYPES[type][2]} Expected data file: ${TYPES[type][1]}.`;
  $('#map-extra').hidden = type !== 'map';
  $('#meta').textContent = JSON.stringify(m, null, 2);
  const dir = `content/${type}/${m.id || '<id>'}`;
  $('#steps').replaceChildren(...[
    `Save meta.json and your data file into the folder ${dir}/ in the repository (on GitHub: Add file, then Upload files).`,
    `The id in meta.json must match the folder name (${m.id || '<id>'}).`,
    'Commit. The site rebuilds in a minute or two, and the item appears in the Library.',
  ].map((t) => Object.assign(document.createElement('li'), { textContent: t })));
  // Everything is single-quoted: a file name or field must never run as a command when the line is pasted.
  const q = (s) => `'${String(s).replace(/[\x00-\x1f\x7f]/g, ' ').replace(/'/g, "'\\''")}'`;
  const flags = [`--id ${q(m.id || '<id>')}`, `--name ${q(m.name || '<name>')}`, m.short && `--short ${q(m.short)}`, m.lang && `--lang ${q(m.lang)}`,
    m.license && `--license ${q(m.license)}`, `--file ${q(fileName || '<path-to-data-file>')}`].filter(Boolean).join(' ');
  $('#cli').textContent = `python3 scripts/admin.py add ${type} ${flags}`;
}

function verdict(ok, text) {
  const out = $('#check');
  out.className = ok ? 'ok' : 'bad';
  out.textContent = text;
}

$('#file').addEventListener('change', async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  fileName = f.name;
  render();
  if (!/\.json$/i.test(f.name)) { verdict(true, `${f.name}: not JSON, so it needs converting. Use the command line below (supported: OSIS .xml, Nestle-style .csv, OpenBible .txt).`); return; }
  try {
    const d = JSON.parse(await f.text());
    const t = typeSel.value;
    if (['bible', 'translation', 'original'].includes(t)) {
      if (!Array.isArray(d.books)) throw new Error('expected a "books" list');
      const verses = d.books.reduce((n, b) => n + b.chapters.reduce((m, c) => m + (c.content ? c.content.filter((x) => x.type === 'verse').length : (c.verses || []).length), 0), 0);
      verdict(verses > 0, `${d.books.length} books, ${verses.toLocaleString()} verses${d.format === 'tagged-1' ? ', word-tagged' : ''}.`);
    } else if (t === 'crossrefs') {
      const n = Object.keys(d).filter((k) => /^\w+\.\d+\.\d+$/.test(k)).length;
      verdict(n > 0, `${n} verses with cross references.`);
    } else if (t === 'map') {
      const bad = (d.places || []).filter((p) => !['id', 'name', 'lat', 'lon'].every((k) => k in p));
      verdict(!!d.places?.length && !bad.length, bad.length ? `${bad.length} places are missing id, name, lat or lon.` : `${d.places.length} places.`);
    } else {
      verdict(true, 'Valid JSON.');
    }
  } catch (err) { verdict(false, `Problem: ${err.message}`); }
});
$('#dl').onclick = () => {
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([$('#meta').textContent], { type: 'application/json' })), download: 'meta.json' });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$('#cp').onclick = () => copy($('#meta').textContent, 'meta.json copied');
typeSel.addEventListener('change', render);
FIELDS.forEach((f) => $(`#${f}`).addEventListener('input', render));
render();
