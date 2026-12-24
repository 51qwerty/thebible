// A list of references with the verse text loaded on demand (used by concordance, cross references, search).
import { el } from '../core/dom.js';
import { getChapter, item } from '../core/data.js';
import { htmlLang } from '../core/lang.js';
import { parseOsis, fmtRef } from '../core/refs.js';
import { plain } from '../core/text.js';
import { tr } from '../core/i18n.js';

export function refList(refs, { layer, onOpen, page = 20 }) {
  const root = el('div', { class: 'reflist' });
  const list = el('ul');
  const more = el('button', { class: 'btn', type: 'button', onclick: () => add() }, tr('Show more'));
  let shown = 0;

  function row(s) {
    const r = parseOsis(s);
    const t = el('span', { class: 'rt', translate: 'no' }, '…');
    const li = el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => onOpen(r) }, fmtRef(r)), ' ', t);
    li._fill = async () => {
      const id = layer();
      t.setAttribute('lang', htmlLang(item(id)) || 'en'); // for press-and-hold, and screen readers
      const parts = [];
      for (let c = r.c; c <= (r.ec || r.c); c++) {
        const rows = await getChapter(id, r.b, c);
        const last = c < (r.ec || r.c) ? rows.length : r.ve || r.v;
        for (let v = c === r.c ? r.v : 1; v <= last; v++) if (rows[v - 1] != null) parts.push(plain(rows[v - 1]));
      }
      t.textContent = parts.join(' ') || tr('(not in this text)');
    };
    li._fill();
    return li;
  }
  function add() {
    refs.slice(shown, shown + page).forEach((s) => list.append(row(s)));
    shown = Math.min(refs.length, shown + page);
    more.hidden = shown >= refs.length;
  }
  root.refresh = () => list.querySelectorAll('li').forEach((li) => li._fill());
  root.append(list, more);
  add();
  return root;
}
