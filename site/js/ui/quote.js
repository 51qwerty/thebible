// "Add to handout" under a commentary section, a study note or a sermon: the reader picks the paragraphs, and each goes
// into the handout word for word, with where it is from and the work's credit.
import { el, toast } from '../core/dom.js';
import { creditText } from '../core/credit.js';
import { tr } from '../core/i18n.js';

// The store needs a page to load in, and this module is also read by tests without one.
let store = null;
const loadStore = () => import('../core/store.js').then((m) => { store = m.store; });

// The words of a block as printed: list items and table rows on their own lines.
export function textOf(node) {
  if (node.nodeType === 3) return node.nodeValue;
  const tag = node.nodeName;
  if (tag === 'BR') return '\n';
  const kids = [...node.childNodes].map(textOf);
  if (tag === 'UL' || tag === 'OL' || tag === 'TABLE' || tag === 'TBODY') return kids.join('\n');
  if (tag === 'TR') return kids.join('\t');
  if (tag === 'LI') return [...node.childNodes].map((n, i) => (i && /^(UL|OL)$/.test(n.nodeName) ? `\n${kids[i]}` : kids[i])).join('');
  return kids.join('');
}

// The line that credits a work in a handout: what its pane prints, and every address back to the source.
export const workCredit = (item, links = []) => [`${item.name}. ${item.attribution || ''} ${item.license || ''}`.trim(),
  ...new Set([item.source_url, ...links].filter(Boolean)), creditText(item)].filter(Boolean).join(' ');

// `nodes` are the blocks on screen. `fresh` builds the same blocks again from the data, so that what is added is the
// work's own wording even where the browser has translated the page.
export function quoteButton({ nodes, fresh, from, credit, lang }) {
  let added = [];
  loadStore();
  const add = async (which) => {
    if (!store) await loadStore();
    const copies = fresh();
    let saved = null;
    for (const i of which) {
      const s = textOf(copies[i]).trim();
      if (!s) continue;
      saved = store.addToHandout({ k: 'q', s, from, credit, lang: lang || 'en' });
      if (!saved.saved) break;
    }
    if (saved) toast(saved.saved ? tr('Added to “{0}”. See Handouts in the Library.', saved.title) : tr('This browser would not save it'));
  };
  const close = () => { added.forEach((n) => n.remove()); added = []; open.hidden = false; };
  const button = (label, fn) => el('button', { class: 'btn', type: 'button', onclick: fn }, label);
  const pick = () => {
    if (nodes.length === 1) return add([0]);
    open.hidden = true;
    added = nodes.map((node, i) => {
      const b = el('button', { class: 'btn quotepick', type: 'button', onclick: () => add([i]) }, tr('Add this paragraph'));
      node.before(b);
      return b;
    });
    const bar = el('div', { class: 'row' }, button(tr('Add all'), () => { add(nodes.map((_, i) => i)); close(); }), button(tr('Done'), close));
    open.after(bar);
    added.push(bar);
    nodes[0].closest('details')?.setAttribute('open', '');
  };
  const open = el('button', { class: 'btn quote', type: 'button', onclick: pick }, tr('Add to handout'));
  return el('div', { class: 'quoterow' }, open);
}
