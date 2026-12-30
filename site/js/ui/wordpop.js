// A small popup at a tapped word: a short plain meaning first, "Study the Hebrew or Greek" as the second step.
import { el } from '../core/dom.js';
import { getStrongs } from '../core/data.js';
import { baseLang } from '../core/lang.js';
import { define } from '../core/wordlookup.js';
import { matchInVerse, MATCHED_NOTE } from '../core/versematch.js';
import { entryNodes } from './holdlookup.js';
import { phraseSlot, oldWordSlot } from './phrasenotes.js';
import { linkSlot } from './wordlinks.js';
import { tr, trx, textAttrs } from '../core/i18n.js';

let tapped = null; // the word element that was just tapped (bible.js emits 'word' during the same click)
document.addEventListener('click', (e) => { tapped = e.target.closest?.('.w, .cell') || null; }, true);

let pop = null;
let seq = 0;
const short = (s, n = 220) => (s.length <= n ? s : `${s.slice(0, n).replace(/\s+\S*$/, '')}…`);

export function closeWordPop() { seq++; pop?.remove(); pop = null; }
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeWordPop(); });
document.addEventListener('click', (e) => { if (pop && !e.target.closest('.wordpop, .w, .cell')) closeWordPop(); });
// On a wide screen the popup sits beside its word, so it closes when that word moves. Other scrolling (another panel, or
// the reading pane loading more text above without moving what is on screen) leaves it open.
let opened = null; // { word, top, left } where the word was when the popup opened
window.addEventListener('scroll', () => {
  if (!pop || !opened || window.matchMedia('(max-width: 56rem)').matches) return;
  const r = opened.word.isConnected && opened.word.getBoundingClientRect();
  if (!r || Math.abs(r.top - opened.top) > 24 || Math.abs(r.left - opened.left) > 24) closeWordPop();
}, true);

// The same popup with any content: beside `rect`, closing as the other does. Returns the element to fill.
export function openPop(label, host, rect) {
  closeWordPop();
  opened = { word: host, top: host.getBoundingClientRect().top, left: host.getBoundingClientRect().left };
  const body = el('div', { class: 'wp-body' });
  const box = el('div', { class: 'wordpop holdpop', role: 'dialog', 'aria-label': tr('Meaning of {0}', label) },
    el('div', { class: 'wp-head' }, el('strong', { translate: 'no' }, label), el('button', { class: 'ib', type: 'button', 'aria-label': tr('Close'), onclick: closeWordPop }, '×')), body);
  pop = box;
  document.body.append(box);
  // placed once, below the word if there is the room a full popup needs, else above it
  if (!window.matchMedia('(max-width: 56rem)').matches) {
    const below = rect.bottom + 8 + 320 < window.innerHeight || rect.top < window.innerHeight / 2;
    box.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - box.offsetWidth - 8))}px`;
    if (below) box.style.top = `${rect.bottom + 8}px`; else box.style.bottom = `${window.innerHeight - rect.top + 8}px`;
  }
  return body;
}

// A word of a text without word tags (the King James here): the verse's own Hebrew or Greek words that the lexicon
// connects with it, said to be a hint; failing that, what the dictionary of the text's language says.
async function untagged(w) {
  try {
    const lang = baseLang(w.lang || 'en');
    if (lang === 'en') {
      const { ids } = await matchInVerse(w.text, w.ref);
      const found = (await Promise.all(ids.slice(0, 3).map(getStrongs))).filter(Boolean);
      if (found.length) {
        return [...found.flatMap((e) => [
          el('p', { class: 'muted' }, ...trx('Original word: {0}', el('span', { translate: 'no' }, [e.lemma, e.xlit && `(${e.xlit})`].filter(Boolean).join(' ')))),
          e.def ? el('p', textAttrs(), short(e.def, found.length > 1 ? 110 : 220)) : null,
        ].filter(Boolean)), el('p', { class: 'basis' }, tr(MATCHED_NOTE))];
      }
    }
    const { entries } = await define(w.text, lang);
    return entryNodes(entries.slice(0, 1), 300);
  } catch { return []; } // said as "nothing stored", with the study view still to try
}

// go: { open(item id), goto(reference) }, for the links of a phrase's note; without it no notes are shown.
export async function showWordPop(w, study, go = null) {
  closeWordPop();
  const my = seq;
  const anchor = tapped;
  const at = anchor?.getBoundingClientRect();
  opened = at ? { word: anchor, top: at.top, left: at.left } : null;
  const box = el('div', { class: 'wordpop', role: 'dialog', 'aria-label': tr('Meaning of {0}', w.text) });
  pop = box;
  const body = el('div', { class: 'wp-body' }, el('p', { class: 'muted' }, tr('Looking up…')));
  box.append(el('div', { class: 'wp-head' }, el('strong', { translate: 'no' }, w.text),
    el('button', { class: 'ib', type: 'button', 'aria-label': tr('Close'), onclick: closeWordPop }, '×')), body,
    el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: () => { closeWordPop(); study(); } }, tr('Study the Hebrew or Greek'))));
  document.body.append(box);
  place(box, anchor);

  let e = null;
  try { if (w.strongs?.length) e = await getStrongs(w.strongs[0]); } catch { /* shown without it */ }
  if (my !== seq) return;
  const parts = [];
  if (w.gloss) parts.push(el('p', {}, el('strong', {}, tr('Here it means: ')), w.gloss));
  if (e) {
    const orig = [e.lemma, e.xlit && `(${e.xlit})`].filter(Boolean).join(' ');
    if (orig) parts.push(el('p', { class: 'muted' }, ...trx('Original word: {0}', el('span', { translate: 'no' }, orig))));
    if (e.def) parts.push(el('p', textAttrs(), short(e.def)));
  }
  if (!w.strongs?.length) parts.push(...await untagged(w));
  if (my !== seq) return;
  if (!parts.length) parts.push(el('p', { class: 'muted' }, tr('No quick meaning is stored for this word. The study view can still look for it.')));
  const leave = go && { open: (id) => { closeWordPop(); go.open(id); }, goto: (r) => { closeWordPop(); go.goto(r); }, small: true, moved: () => moved() };
  const moved = () => { if (my === seq) place(box, anchor); };
  const here = w.gloss ? parts.splice(0, 1) : []; // what it means in this verse comes first
  body.replaceChildren(...here, ...(leave ? [oldWordSlot(w, leave, moved), linkSlot(w, leave, moved), phraseSlot(w, leave, moved)] : []), ...parts);
  place(box, anchor);
}

function place(box, anchor) {
  if (window.matchMedia('(max-width: 56rem)').matches || !anchor?.isConnected) return; // on a phone it sits at the bottom (CSS)
  const r = anchor.getBoundingClientRect();
  const w = box.offsetWidth;
  const below = r.bottom + 8 + box.offsetHeight < window.innerHeight;
  box.style.left = `${Math.max(8, Math.min(r.left, window.innerWidth - w - 8))}px`;
  box.style.top = `${Math.max(8, below ? r.bottom + 8 : r.top - box.offsetHeight - 8)}px`;
}
