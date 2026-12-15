import { el, norm } from '../core/dom.js';
import { getCommentary } from '../core/data.js';
import { bookOf } from '../core/refs.js';
import * as bus from '../core/bus.js';
import { rich, unmarked } from './markup.js';

// *words* in a commentary are emphasis (which may hold references); {Gen.1.1|Gen 1:1} is a reference.
const inline = (ctx, text) => text.split(/\*([^*]+)\*/).flatMap((s, i) => (i % 2 ? [el('em', {}, ...rich(ctx, s))] : rich(ctx, s)));
const paragraphs = (ctx, text) => text.split(/\n\n+/).map((t) => el('p', {}, ...inline(ctx, t)));
const verses = (e) => (e.vs ? `Verse${e.ve && e.ve !== e.vs ? `s ${e.vs}–${e.ve}` : ` ${e.vs}`}` : '');

// Where a long section reaches verse v: the first paragraph that cites it ("Joh 3:16", "Joh 3:5-8"). The book's
// abbreviation is whichever one the section cites most within its own verses. -1 if there is nothing to jump to.
export function paragraphFor(entry, c, v) {
  if (!entry.vs || v <= entry.vs) return -1;
  const cite = new RegExp(`\\b((?:[1-3] ?)?[A-Z][a-z]{1,4}) ${c}:(\\d+)(?:-(\\d+))?`, 'g');
  const paras = entry.text.split(/\n\n+/).map((t) => [...t.matchAll(cite)].map((m) => ({ book: m[1], a: +m[2], z: +(m[3] || m[2]) })));
  const count = {};
  for (const m of paras.flat()) if (m.a >= entry.vs && m.a <= (entry.ve || entry.vs)) count[m.book] = (count[m.book] || 0) + 1;
  const own = Object.keys(count).sort((x, y) => count[y] - count[x])[0];
  return paras.findIndex((list) => list.some((m) => m.book === own && m.a <= v && v <= m.z));
}

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    let q = '';
    const filter = el('input', { type: 'search', placeholder: 'Filter this chapter', 'aria-label': 'Filter commentary', oninput: (e) => { q = norm(e.target.value.trim()); draw(); } });
    bar.append(el('div', { class: 'searchbar' }, filter));
    const out = el('div', { class: 'ws' });
    host.append(out);
    let seq = 0;
    let shown = ''; // what is on screen, so that an unchanged passage keeps the reader's place
    let at = null; // the verse chosen from a verse's menu, until the passage changes

    // Something a reader should know before relying on the work: printed in the pane, where a phone shows it too.
    const caveat = () => (item.caveat ? el('p', { class: 'basis' }, item.caveat) : '');

    function article(e) {
      const title = [verses(e), e.title].filter(Boolean).join(' · ') || 'This chapter';
      // Prefaces and book introductions are long: folded away until asked for.
      return e.kind
        ? el('details', { class: 'entry' }, el('summary', {}, e.title), ...paragraphs(ctx, e.text))
        : el('article', { class: 'entry' }, el('h3', {}, title), ...paragraphs(ctx, e.text));
    }

    async function draw() {
      const my = ++seq;
      const p = at || ctx.passage();
      const all = await getCommentary(item.id, p.b, p.c);
      if (my !== seq) return;
      const want = `${p.b}.${p.c}.${p.v || ''}.${p.ve || ''}.${q}`;
      if (want === shown) return;
      // With a verse chosen, show the comment that covers it; the chapter overview and front matter step aside.
      const entries = all.filter((e) => (!p.v || (e.vs && e.vs <= (p.ve || p.v) && (e.ve || e.vs) >= p.v))
        && (!q || norm(`${e.title || ''} ${unmarked(e.text)}`).includes(q)));
      const rest = p.v && entries.length < all.length;
      const nodes = entries.map(article);
      let target = null;
      entries.forEach((e, i) => {
        if (!p.v || e.kind || !e.ve || e.ve === e.vs) return;
        const n = paragraphFor(e, p.c, p.v);
        const para = n < 0 ? null : nodes[i].children[n + 1]; // after the heading
        if (para) { para.classList.add('at-verse'); target ??= para; }
        nodes[i].children[0].after(el('p', { class: 'muted' }, `Verse ${p.v} is within this section on verses ${e.vs}–${e.ve}.${para ? ' Shown from where it is first cited.' : ''}`));
      });
      out.replaceChildren(
        el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}${p.v ? `:${p.v}` : ''}`),
        caveat(),
        ...(entries.length ? nodes : [el('p', { class: 'muted' }, q ? 'Nothing in this chapter matches.' : 'No commentary for this passage in this work.')]),
        rest ? el('button', { class: 'btn', type: 'button', onclick: () => { shown = ''; drawChapter(all, p); } }, 'Show the whole chapter') : '',
        el('p', { class: 'muted' }, `${item.name}. ${item.attribution || ''} ${item.license || ''}`, item.source_url ? [' · ', el('a', { href: item.source_url, target: '_blank', rel: 'noopener' }, 'source')] : ''),
      );
      shown = want;
      host.scrollTop = 0;
      // after the pane itself has been brought into view
      if (target) {
        setTimeout(() => {
          if (my !== seq) return;
          // A pane with its own scrollbar moves alone; on a phone the pane is full height and the page moves.
          if (host.scrollHeight > host.clientHeight + 1) host.scrollTop += target.getBoundingClientRect().top - host.getBoundingClientRect().top;
          else target.scrollIntoView({ block: 'start', behavior: 'smooth' });
        }, 350);
      }
    }
    function drawChapter(all, p) {
      out.replaceChildren(el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`), caveat(), ...all.map(article));
      shown = `${p.b}.${p.c}.${p.v || ''}.${p.ve || ''}.${q}`; // stays until the passage changes
      host.scrollTop = 0;
    }
    const un = bus.on('commentaryAt', (r) => {
      if (r.id !== item.id) return;
      at = { b: r.b, c: r.c, v: r.v };
      shown = '';
      draw();
    });
    draw();
    return { refresh: () => { at = null; draw(); }, destroy: un };
  },
};
