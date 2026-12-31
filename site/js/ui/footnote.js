// The Berean Standard Bible's footnote on a verse, opened from the verse menu whichever Bible is being read. The words
// are the source file's, read with the BSB's other footnotes (scripts/textnotes.py).
import { el } from '../core/dom.js';
import { item, getExtra } from '../core/data.js';
import { fmtRef } from '../core/refs.js';
import { tr, textAttrs } from '../core/i18n.js';

const BSB = 'bsb';
// Passages whose manuscripts differ, where the BSB prints one note for the whole passage on a neighbouring verse:
// [book, from chapter*1000+verse, to, the "chapter.verse" that carries the note].
const PASSAGES = [
  ['Mark', 16009, 16020, '16.8'],
  ['John', 5003, 5004, '5.3'],
  ['John', 7053, 8011, '7.52'],
  ['1John', 5007, 5008, '5.7'],
];

// The verses whose footnotes belong to b c:v.
export function noteVerses(b, c, v) {
  const n = c * 1000 + v;
  const at = PASSAGES.filter(([book, from, to]) => book === b && n >= from && n <= to).map((x) => x[3]);
  return [...new Set([`${c}.${v}`, ...at])];
}

// [["c.v", [note, ...]], ...] for the verse, or null.
export async function footnoteFor(b, c, v) {
  if (!item(BSB)) return null;
  const notes = (await getExtra(BSB, b))?.f;
  const found = noteVerses(b, c, v).filter((k) => notes?.[k]).map((k) => [k, notes[k]]);
  return found.length ? found : null;
}

export function showFootnote(b, found) {
  const it = item(BSB);
  const d = el('dialog', { class: 'footnote' },
    el('h3', {}, tr('Footnote from the Berean Standard Bible')),
    ...found.flatMap(([at, notes]) => {
      const [c, v] = at.split('.').map(Number);
      return [el('h4', {}, fmtRef({ b, c, v })), ...notes.map((t) => el('p', { translate: 'no', lang: 'en', dir: 'ltr' }, t))];
    }),
    el('p', { class: 'muted', ...textAttrs() }, `${it.name}. ${it.license || ''} `,
      it.source_url ? el('a', { href: it.source_url, target: '_blank', rel: 'noopener noreferrer' }, tr('source')) : null),
    el('button', { class: 'btn', type: 'button', onclick: () => d.close() }, tr('Close')));
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
}
