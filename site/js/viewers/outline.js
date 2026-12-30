// How each sentence of the Hebrew or Greek is built: its clauses, one part to a line, from published sentence trees.
import { el } from '../core/dom.js';
import { getChapter, getSyntax, item as itemOf } from '../core/data.js';
import { bookOf } from '../core/refs.js';
import { covers, meaning, outline, places, written } from '../core/syntax.js';
import * as bus from '../core/bus.js';
import { tr, msgs, textAttrs } from '../core/i18n.js';

const ROLE = msgs({ S: 'Subject', V: 'Verb', VC: 'Linking verb', O: 'Object', O2: 'Second object', IO: 'Indirect object', P: 'Predicate', PP: 'Prepositional phrase', ADV: 'Adverbial' });

export default {
  mount(ctx) {
    const { host, item } = ctx;
    const out = el('div', { class: 'ws outline' });
    host.append(out);
    let seq = 0;
    let at = null; // the verse chosen from a word or a verse's menu, until the passage changes
    const text = itemOf(item.text);

    async function draw() {
      const my = ++seq;
      const p = at || ctx.passage();
      const title = el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}${p.v ? `:${p.v}` : ''}`);
      const note = el('p', { class: 'muted' }, tr('Each box is a clause, with its parts in the order of the text. A clause inside another part is set in.'));
      const credit = el('p', { class: 'muted', ...textAttrs() }, `${item.attribution || ''} ${item.license || ''}`, item.source_url ? [' · ', el('a', { href: item.source_url, target: '_blank', rel: 'noopener' }, tr('source'))] : '');
      if (!item.books?.includes(p.b) || !p.c) { out.replaceChildren(title, el('p', { class: 'muted' }, tr('{0} does not cover this book.', item.name)), credit); return; }
      let data;
      const chapters = new Map(); // chapter -> { verses of the text, their word data }
      try {
        data = await getSyntax(item.id, p.b, p.c);
        await Promise.all([...new Set([p.c, ...data.s.flatMap(([slices]) => slices.map((s) => s[0]))])].map(async (c) => {
          const [verses, d] = await Promise.all([getChapter(text.id, p.b, c), getSyntax(item.id, p.b, c)]);
          chapters.set(c, { verses, w: d.w });
        }));
      } catch {
        if (my === seq) out.replaceChildren(title, el('p', { class: 'muted' }, tr('This page could not be loaded.')));
        return;
      }
      if (my !== seq) return;
      const he = text.lang === 'he';

      function sentence([slices, tree]) {
        const words = places(slices);
        const word = (leaf) => {
          const [k, part] = Array.isArray(leaf) ? leaf : [leaf, null];
          const { c, v, i } = words[k];
          const token = chapters.get(c).verses[v - 1][i];
          const d = chapters.get(c).w[v - 1][i];
          return el('span', { class: `ow${d === 0 ? ' other' : ''}`, title: d === 0 ? tr('The outline was made for another reading of this word.') : null },
            el('span', { class: 'orig', translate: 'no', lang: text.lang, dir: he ? 'rtl' : 'ltr' }, part === null || !d ? token[0] : written(token[0], d[1], part)),
            el('span', { class: 'gl', ...textAttrs() }, meaning(d, part)));
        };
        const clauses = (list) => list.map(({ rows }) => el('div', { class: 'clause' }, ...rows.map((r) => el('div', { class: 'part' },
          el('span', { class: 'role' }, r.role ? tr(ROLE[r.role]) : ''),
          el('div', {}, r.words.length ? el('div', { class: 'words', dir: he ? 'rtl' : 'ltr' }, ...r.words.map(word)) : '', ...clauses(r.inner))))));
        const [first, last] = [slices[0], slices.at(-1)];
        const name = first[0] === last[0] ? `${first[0]}:${first[1]}${last[1] === first[1] ? '' : `–${last[1]}`}` : `${first[0]}:${first[1]}–${last[0]}:${last[1]}`;
        return el('article', { class: 'entry' }, el('h3', {}, name), ...clauses(outline(tree)));
      }

      const shown = p.v ? data.s.filter(([slices]) => covers(slices, p.c, p.v)) : data.s;
      out.replaceChildren(title, note,
        ...(shown.length ? shown.map(sentence) : [el('p', { class: 'muted' }, tr('There is no sentence outline for this verse.'))]),
        p.v ? el('button', { class: 'btn', type: 'button', onclick: () => { at = { b: p.b, c: p.c }; draw(); } }, tr('Show the whole chapter')) : '', credit);
      host.scrollTop = 0;
    }

    const un = bus.on('outlineAt', (x) => { if (x.id === item.id) { at = { b: x.b, c: x.c, v: x.v }; draw(); } });
    draw();
    let last = JSON.stringify(ctx.passage());
    return {
      refresh: () => { const now = JSON.stringify(ctx.passage()); if (now !== last) { last = now; at = null; draw(); } },
      destroy: un,
    };
  },
};
