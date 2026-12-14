import { el, norm } from '../core/dom.js';
import { getCommentary } from '../core/data.js';
import { bookOf } from '../core/refs.js';

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    let q = '';
    const filter = el('input', { type: 'search', placeholder: 'Filter these notes', 'aria-label': 'Filter commentary', oninput: (e) => { q = norm(e.target.value); draw(); } });
    bar.append(el('div', { class: 'searchbar' }, filter));
    const out = el('div', { class: 'ws' });
    host.append(out);
    let seq = 0;
    async function draw() {
      const my = ++seq;
      const p = ctx.passage();
      const entries = ((await getCommentary(ctx.item.id, p.b))[p.c] || [])
        .filter((e) => (!p.v || (e.vs <= (p.ve || p.v) && (e.ve || e.vs) >= p.v)) && (!q || norm(`${e.title || ''} ${e.text}`).includes(q)));
      if (my !== seq) return;
      const head = el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}${p.v ? `:${p.v}` : ''}`);
      out.replaceChildren(head, ...(entries.length ? entries.map((e) => el('article', { class: 'entry' },
        el('h3', {}, e.title || `Verse${e.ve && e.ve !== e.vs ? `s ${e.vs}–${e.ve}` : ` ${e.vs}`}`),
        ...e.text.split(/\n\n+/).map((t) => el('p', {}, t)))) : [el('p', { class: 'muted' }, 'No commentary for this passage in this work.')]));
    }
    draw();
    return { refresh: draw, destroy() {} };
  },
};
