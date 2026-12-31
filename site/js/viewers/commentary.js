import { creditNodes } from '../core/credit.js';
import { el, norm } from '../core/dom.js';
import { getCommentary, dataUrl } from '../core/data.js';
import { bookOf, fmtRef } from '../core/refs.js';
import * as bus from '../core/bus.js';
import { rich, unmarked } from './markup.js';
import { dataFetch } from '../core/bundles.js';
import { tr, trn, textAttrs } from '../core/i18n.js';
import { quoteButton, workCredit } from '../ui/quote.js';

// *words* in a commentary are emphasis (which may hold references); {Gen.1.1|Gen 1:1} is a reference.
const inline = (ctx, text) => text.split(/\*([^*]+)\*/).flatMap((s, i) => (i % 2 ? [el('em', {}, ...rich(ctx, s))] : rich(ctx, s)));
// A paragraph that opens with a raised verse number is Scripture quoted by the work: the browser must not translate it.
const attrsFor = (t) => (/^[⁰¹²³⁴⁵⁶⁷⁸⁹]/.test(t) ? { ...textAttrs(), translate: 'no' } : textAttrs());
const paragraphs = (ctx, text) => text.split(/\n\n+/).map((t) => el('p', attrsFor(t), ...inline(ctx, t)));
const verses = (e) => (e.vs ? (e.ve && e.ve !== e.vs ? tr('Verses {0}–{1}', e.vs, e.ve) : tr('Verse {0}', e.vs)) : '');

// The volumes of a work that comment on a book (meta.json "volumes"), each with its own page at the source.
export const volumesFor = (item, book) => (item.volumes || []).filter((v) => v.books?.includes(book));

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
    const filter = el('input', { type: 'search', placeholder: tr('Filter this chapter'), 'aria-label': tr('Filter commentary'), oninput: (e) => { q = norm(e.target.value.trim()); draw(); } });
    bar.append(el('div', { class: 'searchbar' }, filter));
    const out = el('div', { class: 'ws' });
    // ---- Search the whole work: a word index per two-letter prefix, built with the site (see scripts/searchindex.py).
    const hits = el('div', { class: 'ws' });
    const searchBox = el('input', { type: 'search', placeholder: tr('Search the whole commentary'), 'aria-label': tr('Search the whole commentary') });
    if (item.features?.search) bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); searchAll(searchBox.value); } }, searchBox, el('button', { class: 'btn', type: 'submit' }, tr('Search'))));
    host.append(hits, out);
    const fetched = new Map();
    const shard = (k) => {
      if (!fetched.has(k)) fetched.set(k, dataFetch(dataUrl(`data/commentary/${item.id}/_search/${k}.json?v=${item.h}`)).then((r) => (r.ok ? r.json() : {})).catch(() => ({})));
      return fetched.get(k);
    };
    const splitKeys = new Set(item.features?.search_split || []);
    const decode = (s) => { let n = 0; return s.split(',').map((g) => (n += parseInt(g, 16))); };
    async function searchAll(text) {
      const words = [...new Set(norm(text).replace(/[^a-z]+/g, ' ').split(' ').filter((w) => w.length >= 3))];
      if (!words.length) { hits.replaceChildren(); return; }
      hits.replaceChildren(el('p', { class: 'muted' }, tr('Searching…')));
      const names = await dataFetch(dataUrl(`data/commentary/${item.id}/_search/_chapters.json?v=${item.h}`)).then((r) => r.json()).catch(() => null);
      if (!names) { hits.replaceChildren(el('p', { class: 'muted' }, tr('The search index could not be loaded.'))); return; }
      let found = null;
      const common = [];
      for (const w of words) {
        const sh = await shard(splitKeys.has(w.slice(0, 2)) ? w.slice(0, 3) : w.slice(0, 2));
        // A word typed in part matches every word that begins with it.
        const keys = Object.keys(sh).filter((k) => k.startsWith(w));
        if (keys.length && keys.every((k) => sh[k] === '*')) { common.push(w); continue; }
        const ids = new Set(keys.filter((k) => sh[k] !== '*').flatMap((k) => decode(sh[k])));
        found = found ? new Set([...found].filter((i) => ids.has(i))) : ids;
      }
      const note = common.length ? el('p', { class: 'muted' }, tr('Too common to narrow the search, so left out: {0}.', common.join(', '))) : '';
      if (!found) { hits.replaceChildren(note, el('p', { class: 'muted' }, tr('Try a less common word.'))); return; }
      const list = [...found].sort((a, b) => a - b);
      const page = list.slice(0, 60);
      hits.replaceChildren(
        el('h2', {}, trn(list.length, '{0} chapter in {1}', '{0} chapters in {1}', list.length, item.short || item.name)), note,
        list.length ? '' : el('p', { class: 'muted' }, tr('No chapter matches.')),
        el('ul', { class: 'list' }, ...page.map((i) => {
          const [b, c] = names[i].split('.');
          const r = { b, c: +c };
          return el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(r) }, fmtRef(r)));
        })),
        list.length > page.length ? el('p', { class: 'muted' }, tr('Showing the first {0}. Add another word to narrow the search.', page.length)) : '',
        el('button', { class: 'btn', type: 'button', onclick: () => hits.replaceChildren() }, tr('Close results')));
    }
    let seq = 0;
    let shown = ''; // what is on screen, so that an unchanged passage keeps the reader's place
    let at = null; // the verse chosen from a verse's menu, until the passage changes

    // Something a reader should know before relying on the work: printed in the pane, where a phone shows it too.
    const caveat = () => (item.caveat ? el('p', { class: 'basis', ...textAttrs() }, item.caveat) : '');

    // The credit, with the link back to the source. A work in several volumes also links the volume this book is in.
    const credit = (p) => el('p', { class: 'muted', ...textAttrs() }, ...creditNodes(item, `${item.name}. ${item.attribution || ''} ${item.license || ''}`),
      item.source_url ? [' · ', el('a', { href: item.source_url, target: '_blank', rel: 'noopener' }, tr('source'))] : '',
      ...volumesFor(item, p.b).flatMap((v) => [' · ', el('a', { class: 'volume', href: v.url, target: '_blank', rel: 'noopener' }, v.title)]));

    function article(e, p) {
      const title = [verses(e), e.title].filter(Boolean).join(' · ') || tr('This chapter');
      const where = `${bookOf(p.b)?.name || p.b} ${p.c}`;
      const body = paragraphs(ctx, e.text);
      const quote = quoteButton({
        nodes: body, fresh: () => paragraphs(ctx, e.text), lang: item.lang,
        from: [item.short || item.name, where, title].join(' · '), credit: workCredit(item, volumesFor(item, p.b).map((v) => v.url)),
      });
      // Prefaces and book introductions are long: folded away until asked for.
      return e.kind
        ? el('details', { class: 'entry' }, el('summary', textAttrs(), e.title), ...body, quote)
        : el('article', { class: 'entry' }, el('h3', {}, title), ...body, quote);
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
      const nodes = entries.map((e) => article(e, p));
      let target = null;
      entries.forEach((e, i) => {
        if (!p.v || e.kind || !e.ve || e.ve === e.vs) return;
        const n = paragraphFor(e, p.c, p.v);
        const para = n < 0 ? null : nodes[i].children[n + 1]; // after the heading
        if (para) { para.classList.add('at-verse'); target ??= para; }
        nodes[i].children[0].after(el('p', { class: 'muted' }, `${tr('Verse {0} is within this section on verses {1}–{2}.', p.v, e.vs, e.ve)}${para ? ` ${tr('Shown from where it is first cited.')}` : ''}`));
      });
      out.replaceChildren(
        el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}${p.v ? `:${p.v}` : ''}`),
        caveat(),
        ...(entries.length ? nodes : [el('p', { class: 'muted' }, q ? tr('Nothing in this chapter matches.') : tr('No commentary for this passage in this work.'))]),
        rest ? el('button', { class: 'btn', type: 'button', onclick: () => { shown = ''; drawChapter(all, p); } }, tr('Show the whole chapter')) : '',
        credit(p),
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
      out.replaceChildren(el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`), caveat(), ...all.map((e) => article(e, p)), credit(p));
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
