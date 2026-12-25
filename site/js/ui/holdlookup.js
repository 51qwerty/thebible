// Press and hold a word in any text to see what it means. A plain tap keeps doing what it did.
import { el } from '../core/dom.js';
import { define, wordsIn } from '../core/wordlookup.js';
import { getStrongs } from '../core/data.js';
import * as bus from '../core/bus.js';
import { runs, clipRuns, runNodes } from '../core/richtext.js';
import { isPhone } from '../core/phone.js';
import { openPop } from './wordpop.js';
import { tr, trx, textAttrs, uiRtl } from '../core/i18n.js';

const HOLD = 500; // ms
const SLOP = 10; // px the finger may drift
// Controls keep their own press; a tagged word in a Bible is a word, though it can be tapped.
const CONTROLS = 'a, button, input, textarea, select, label, summary, .num, .wordpop, .menu, [contenteditable="true"]';

const clip = (s, n = 600) => (s.length <= n ? s : `${s.slice(0, n).replace(/\s+\S*$/, '')}…`);

// Dictionary entries, each dictionary named once above its own.
export function entryNodes(entries, limit = 600, goto = null) {
  const out = [];
  let source = null;
  for (const e of entries.slice(0, 6)) {
    if (e.source !== source) { source = e.source; out.push(el('p', { class: 'wp-src muted' }, source)); }
    out.push(el('p', { class: 'wp-def', dir: uiRtl() ? 'auto' : null }, el('strong', { translate: 'no' }, e.head), e.pos ? el('em', {}, ` ${e.pos}`) : null, ' ',
      // a word list's senses (with a part of speech) are plain text; a printed dictionary marks emphasis and references
      ...(e.pos ? [clip(e.text, limit)] : runNodes(clipRuns(runs(e.text), limit), goto))));
  }
  return out;
}

// The word under a point, with the words that follow it, or null.
function wordAt(x, y) {
  const pos = document.caretPositionFromPoint?.(x, y);
  const range = pos ? null : document.caretRangeFromPoint?.(x, y);
  const node = pos?.offsetNode ?? range?.startContainer;
  const offset = pos?.offset ?? range?.startOffset;
  if (!node || node.nodeType !== 3) return null;
  const host = node.parentElement;
  const lang = host.closest('[lang]')?.getAttribute('lang') || 'en';
  const all = wordsIn(node.textContent, lang);
  // Where words aren't set apart (Chinese, Japanese), the offset can be the end of one word and the start of the next:
  // take the one whose box holds the point. The nearest character to a press in a margin is not a press on a word.
  const r = document.createRange();
  let rect = null;
  const i = all.findIndex((w) => {
    if (offset < w.at || offset > w.at + w.word.length) return false;
    r.setStart(node, w.at);
    r.setEnd(node, w.at + w.word.length);
    rect = r.getBoundingClientRect();
    return x >= rect.left - 4 && x <= rect.right + 4 && y >= rect.top - 4 && y <= rect.bottom + 4;
  });
  if (i < 0) return null;
  return { word: all[i].word, next: all.slice(i + 1, i + 3).map((w) => w.word), lang, host, rect };
}

let seq = 0;
export async function showDefinition({ word, next = [], lang, host, rect }) {
  const my = ++seq;
  // Phone: a word of a verse opens in the study area, on its definition, with the Hebrew or Greek one tap away.
  const verse = isPhone() && host.closest('.verse');
  if (verse) {
    const w = host.closest('.w, .cell');
    document.querySelectorAll('.sel').forEach((s) => s.classList.remove('sel'));
    w?.classList.add('sel');
    bus.emit('word', { text: word, next, lang, ref: verse.dataset.ref, layer: w?.dataset.l, strongs: w?.dataset.s ? w.dataset.s.split(' ') : null, view: 'english' });
    return;
  }
  const body = openPop(word, host, rect);
  body.append(el('p', { class: 'muted' }, tr('Looking up…')));
  const tagged = host.closest('.w, .cell'); // a Bible word linked to its Hebrew or Greek
  const sid = tagged?.dataset.s?.split(' ')[0];
  let found = null;
  let original = null;
  try {
    [found, original] = await Promise.all([
      /^(grc)/.test(lang) ? { entries: [], covered: !!sid } : define(word, lang, next),
      sid ? getStrongs(sid) : null,
    ]);
  } catch { /* said below */ }
  if (my !== seq || !body.isConnected) return;
  const parts = [];
  if (original) {
    parts.push(el('p', { class: 'muted' }, ...trx('Original word: {0}', el('span', { translate: 'no' }, [original.lemma, original.xlit && `(${original.xlit})`].filter(Boolean).join(' ')))));
    if (original.def) parts.push(el('p', textAttrs(), clip(original.def, 220)));
  }
  if (!found) parts.push(el('p', { class: 'muted' }, tr('The dictionary could not be loaded. Check your connection and try again.')));
  else {
    if (found.root) parts.push(el('p', { class: 'muted' }, tr('A form of “{0}”.', found.root)));
    parts.push(...entryNodes(found.entries));
    if (!found.entries.length && !original) {
      parts.push(el('p', { class: 'muted' }, found.covered ? tr('No dictionary entry for this word.') : tr('There is no dictionary for this language yet.')));
    }
  }
  body.replaceChildren(...parts);
}

export function initHoldLookup(enabled) {
  let timer = null;
  let start = null;
  let held = false; // the click that ends a hold must not also do what a tap does
  const cancel = () => { clearTimeout(timer); timer = null; };
  document.addEventListener('pointerdown', (e) => {
    held = false;
    cancel();
    if (!enabled() || !e.isPrimary || e.button !== 0) return;
    const control = e.target.closest?.(CONTROLS);
    if (control && !control.matches('.w, .cell')) return;
    start = { x: e.clientX, y: e.clientY };
    timer = setTimeout(() => {
      const at = wordAt(start.x, start.y);
      if (!at) return;
      held = true;
      window.getSelection?.()?.removeAllRanges(); // a phone selects the word on a long press
      showDefinition(at);
    }, HOLD);
  }, true);
  document.addEventListener('pointermove', (e) => { if (timer && Math.hypot(e.clientX - start.x, e.clientY - start.y) > SLOP) cancel(); }, true);
  for (const type of ['pointerup', 'pointercancel', 'scroll']) window.addEventListener(type, cancel, true);
  window.addEventListener('click', (e) => { if (held) { held = false; e.stopPropagation(); e.preventDefault(); } }, true);
  // The long-press menu of a touch screen would cover the definition; a mouse's right click is left alone.
  let touch = false;
  document.addEventListener('pointerdown', (e) => { touch = e.pointerType === 'touch'; }, true);
  document.addEventListener('contextmenu', (e) => { if (touch && (held || timer) && wordAt(e.clientX, e.clientY)) e.preventDefault(); }, true);
  // Keyboard: select a word, then Alt+L.
  document.addEventListener('keydown', (e) => {
    held = false; // a touch screen sends no click after a hold: the next Enter must not be swallowed
    if (!enabled() || !e.altKey || e.code !== 'KeyL') return;
    const sel = window.getSelection?.();
    const node = sel?.anchorNode;
    const word = String(sel || '').trim();
    if (!node || !word) return;
    const host = node.nodeType === 3 ? node.parentElement : node;
    e.preventDefault();
    showDefinition({ word, lang: host.closest('[lang]')?.getAttribute('lang') || 'en', host, rect: sel.getRangeAt(0).getBoundingClientRect() });
  });
}
