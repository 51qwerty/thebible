// Choose a book, then a chapter. Books are grouped by testament, each with a sentence about it.
import { el } from '../core/dom.js';
import { books, fmtRef } from '../core/refs.js';
import { ABOUT, CHAPTERS, APOCRYPHA_NOTE } from './books.js';
import { tr, trn, msg } from '../core/i18n.js';

const GROUPS = [['OT', msg('Old Testament')], ['NT', msg('New Testament')], ['AP', msg('Apocrypha')]];
// Chapter 0 only where a text has one (Sirach: the Prologue in Brenton).
const chaptersOf = (b) => CHAPTERS[b.id] || Array.from({ length: b.ch + (b.zero?.length ? 1 : 0) }, (_, i) => i + (b.zero?.length ? 0 : 1));

export function picker({ passage, recent, onPick }) {
  function book(b) {
    const current = b.id === passage.b;
    const list = chaptersOf(b);
    const grid = el('div', { class: 'chapters', role: 'group', 'aria-label': tr('Chapters of {0}', b.name), hidden: true });
    const btn = el('button', {
      class: 'book', type: 'button', dataset: { book: b.id }, 'aria-expanded': list.length > 1 ? false : null, 'aria-current': current ? 'true' : null,
      onclick: () => (list.length > 1 ? toggle(grid.hidden) : onPick({ b: b.id, c: list[0], v: null })),
    }, el('strong', {}, b.name), el('span', { class: 'muted' }, tr(ABOUT[b.id] || '')));
    function toggle(open) {
      if (open && !grid.children.length) {
        grid.append(...list.map((c) => el('button', {
          class: 'btn', type: 'button', 'aria-label': tr('{0} chapter {1}', b.name, c), 'aria-current': current && c === passage.c ? 'true' : null,
          onclick: () => onPick({ b: b.id, c, v: null }),
        }, c)));
      }
      grid.hidden = !open;
      btn.setAttribute('aria-expanded', String(open));
    }
    if (current && list.length > 1) toggle(true);
    return el('li', {}, btn, grid);
  }
  const here = books().find((b) => b.id === passage.b)?.t;
  return el('div', { class: 'picker' },
    recent.length ? el('div', { class: 'recent' }, el('h3', {}, tr('Recent passages')),
      el('div', { class: 'row' }, ...recent.map((r) => el('button', { class: 'btn', type: 'button', onclick: () => onPick({ ...r }, true) }, fmtRef(r))))) : null,
    ...GROUPS.map(([t, label]) => {
      const its = books().filter((b) => b.t === t);
      return its.length ? el('details', { class: 'testament', open: t === here },
        el('summary', {}, trn(its.length, '{0} ({1} book)', '{0} ({1} books)', tr(label), its.length)),
        t === 'AP' ? el('p', { class: 'muted' }, tr(APOCRYPHA_NOTE)) : null,
        el('ul', {}, ...its.map(book))) : null;
    }));
}
