import { el, norm } from '../core/dom.js';
import { getCommentary } from '../core/data.js';
import { bookOf } from '../core/refs.js';

// *words* in a commentary are emphasis.
const inline = (text) => text.split(/\*([^*]+)\*/).map((s, i) => (i % 2 ? el('em', {}, s) : s));
const paragraphs = (text) => text.split(/\n\n+/).map((t) => el('p', {}, ...inline(t)));
const verses = (e) => (e.vs ? `Verse${e.ve && e.ve !== e.vs ? `s ${e.vs}–${e.ve}` : ` ${e.vs}`}` : '');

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

    // Something a reader should know before relying on the work: printed in the pane, where a phone shows it too.
    const caveat = () => (item.caveat ? el('p', { class: 'basis' }, item.caveat) : '');

    function article(e) {
      const title = [verses(e), e.title].filter(Boolean).join(' · ') || 'This chapter';
      // Prefaces and book introductions are long: folded away until asked for.
      return e.kind
        ? el('details', { class: 'entry' }, el('summary', {}, e.title), ...paragraphs(e.text))
        : el('article', { class: 'entry' }, el('h3', {}, title), ...paragraphs(e.text));
    }

    async function draw() {
      const my = ++seq;
      const p = ctx.passage();
      const all = await getCommentary(item.id, p.b, p.c);
      if (my !== seq) return;
      const want = `${p.b}.${p.c}.${p.v || ''}.${p.ve || ''}.${q}`;
      if (want === shown) return;
      // With a verse chosen, show the comment that covers it; the chapter overview and front matter step aside.
      const entries = all.filter((e) => (!p.v || (e.vs && e.vs <= (p.ve || p.v) && (e.ve || e.vs) >= p.v))
        && (!q || norm(`${e.title || ''} ${e.text.replace(/\*/g, '')}`).includes(q)));
      const rest = p.v && entries.length < all.length;
      out.replaceChildren(
        el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}${p.v ? `:${p.v}` : ''}`),
        caveat(),
        ...(entries.length ? entries.map(article) : [el('p', { class: 'muted' }, q ? 'Nothing in this chapter matches.' : 'No commentary for this passage in this work.')]),
        rest ? el('button', { class: 'btn', type: 'button', onclick: () => { shown = ''; drawChapter(all, p); } }, 'Show the whole chapter') : '',
        el('p', { class: 'muted' }, `${item.name}. ${item.attribution || ''} ${item.license || ''}`, item.source_url ? [' · ', el('a', { href: item.source_url, target: '_blank', rel: 'noopener' }, 'source')] : ''),
      );
      shown = want;
      host.scrollTop = 0;
    }
    function drawChapter(all, p) {
      out.replaceChildren(el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`), caveat(), ...all.map(article));
      shown = `${p.b}.${p.c}.${p.v || ''}.${p.ve || ''}.${q}`; // stays until the passage changes
      host.scrollTop = 0;
    }
    draw();
    return { refresh: draw, destroy() {} };
  },
};
