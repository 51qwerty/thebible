import { el, norm } from '../core/dom.js';
import { getCommentary } from '../core/data.js';
import { bookOf } from '../core/refs.js';
import { rich } from '../core/richtext.js';

const verses = (e) => (e.vs ? `Verse${e.ve && e.ve !== e.vs ? `s ${e.vs}–${e.ve}` : ` ${e.vs}`}` : '');

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    const paragraphs = (text) => text.split(/\n\n+/).map((t) => el('p', {}, ...rich(ctx.goto, t)));
    let q = '';
    const filter = el('input', { type: 'search', placeholder: 'Filter this chapter', 'aria-label': 'Filter commentary', oninput: (e) => { q = norm(e.target.value.trim()); draw(); } });
    bar.append(el('div', { class: 'searchbar' }, filter));
    const out = el('div', { class: 'ws' });
    // ---- Search the whole work: a word index per two-letter prefix, built with the site (see scripts/searchindex.py).
    const hits = el('div', { class: 'ws' });
    const searchBox = el('input', { type: 'search', placeholder: 'Search the whole commentary', 'aria-label': 'Search the whole commentary' });
    if (item.features?.search) bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); searchAll(searchBox.value); } }, searchBox, el('button', { class: 'btn', type: 'submit' }, 'Search')));
    host.append(hits, out);
    const fetched = new Map();
    const shard = (k) => {
      if (!fetched.has(k)) fetched.set(k, fetch(`data/commentary/${item.id}/_search/${k}.json?v=${item.h}`).then((r) => (r.ok ? r.json() : {})).catch(() => ({})));
      return fetched.get(k);
    };
    const splitKeys = new Set(item.features?.search_split || []);
    const decode = (s) => { let n = 0; return s.split(',').map((g) => (n += parseInt(g, 16))); };
    async function searchAll(text) {
      const words = [...new Set(norm(text).replace(/[^a-z]+/g, ' ').split(' ').filter((w) => w.length >= 3))];
      if (!words.length) { hits.replaceChildren(); return; }
      hits.replaceChildren(el('p', { class: 'muted' }, 'Searching…'));
      const names = await fetch(`data/commentary/${item.id}/_search/_chapters.json?v=${item.h}`).then((r) => r.json()).catch(() => null);
      if (!names) { hits.replaceChildren(el('p', { class: 'muted' }, 'The search index could not be loaded.')); return; }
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
      const note = common.length ? el('p', { class: 'muted' }, `Too common to narrow the search, so left out: ${common.join(', ')}.`) : '';
      if (!found) { hits.replaceChildren(note, el('p', { class: 'muted' }, 'Try a less common word.')); return; }
      const list = [...found].sort((a, b) => a - b);
      const page = list.slice(0, 60);
      hits.replaceChildren(
        el('h2', {}, `${list.length} chapter${list.length === 1 ? '' : 's'} in ${item.short || item.name}`), note,
        list.length ? '' : el('p', { class: 'muted' }, 'No chapter matches.'),
        el('ul', { class: 'list' }, ...page.map((i) => {
          const [b, c] = names[i].split('.');
          const r = { b, c: +c };
          return el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(r) }, fmtRef(r)));
        })),
        list.length > page.length ? el('p', { class: 'muted' }, `Showing the first ${page.length}. Add another word to narrow the search.`) : '',
        el('button', { class: 'btn', type: 'button', onclick: () => hits.replaceChildren() }, 'Close results'));
    }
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
        && (!q || norm(`${e.title || ''} ${e.text.replace(/\*|\{[^|{}]*\||\}/g, '')}`).includes(q)));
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
