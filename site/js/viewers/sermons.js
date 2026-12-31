import { el, norm } from '../core/dom.js';
import { item, dataUrl } from '../core/data.js';
import { isRtl } from '../core/lang.js';
import { bookOf, parseRef } from '../core/refs.js';
import { dataFetch } from '../core/bundles.js';
import * as bus from '../core/bus.js';
import { tr, trn, textAttrs } from '../core/i18n.js';
import { quoteButton, workCredit } from '../ui/quote.js';

// Sermons found by Bible passage (scripts/build.py build_sermon). Files, all gzipped:
//   index.json.gz        { vols: {n: {series, year}}, list: [[id, title, vol, ref|null, shard]] }
//   s/<shard>.json.gz    { id: { n, quote, ref, osis, blocks } }   ten sermons to a file
//   by/<Book>.json.gz    [[id, c, v, ec, ve]]                      v and ve 0 mean "the whole chapter"
// blocks: ["p", text] a paragraph, ["q", text] a quotation (lines joined with a line break), ["h", level, text] a heading.

const PAGE = 100;
const files = new Map();
async function packed(url) {
  if (!files.has(url)) {
    files.set(url, dataFetch(url).then(async (r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      const bytes = new Uint8Array(await r.arrayBuffer());
      if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return JSON.parse(new TextDecoder().decode(bytes)); // a server that unpacks it
      return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
    }).catch((e) => { files.delete(url); throw e; }));
  }
  return files.get(url);
}
const file = (it, path) => packed(dataUrl(`data/sermon/${it.id}/${path}?v=${it.h}`));

// Sermon ids that preach on a passage: the entry's range overlaps the passage's. A whole chapter has verse 0.
export async function sermonsOn(it, r) {
  if (!it.features?.by?.includes(r.b)) return [];
  const entries = await file(it, `by/${r.b}.json.gz`);
  const qs = r.c * 1000 + (r.v || 0);
  const qe = (r.ec || r.c) * 1000 + (r.ve || r.v || 999);
  return [...new Set(entries.filter(([, c, v, ec, ve]) => c * 1000 + v <= qe && (ec * 1000 + (ve || 999)) >= qs).map((e) => e[0]))];
}

// [id, title, passage as printed] of each of these sermons, in the collection's order.
export async function sermonTitles(it, ids) {
  const want = new Set(ids);
  return (await file(it, 'index.json.gz')).list.filter((r) => want.has(r[0])).map((r) => [r[0], r[1], r[3] || '']);
}

// Markdown the edition keeps in the text: *emphasis*, **strong**, and a backslash before a character.
const inline = (s) => s.split(/(\*{1,2}[^*\n]+\*{1,2})/).map((t) => {
  const m = /^(\*{1,2})([^*]+)\1$/.exec(t);
  const plain = (x) => x.replace(/\\(.)/g, '$1');
  return m ? el(m[1].length === 2 ? 'strong' : 'em', {}, plain(m[2])) : plain(t);
});
const number = (id) => parseInt(id, 10);

export default {
  mount(ctx) {
    const { host, bar, item: it } = ctx;
    const nameOf = (r) => `${bookOf(r.b)?.name || r.b} ${r.c}${r.v ? `:${r.v}${r.ve ? `-${r.ve}` : ''}` : ''}`;
    const own = textAttrs(it.lang || 'en', isRtl(it.lang, it.script)); // of the sermons' own words
    let index = null; // the list
    let query = '';
    let shown = PAGE;
    let on = null; // a passage the list is limited to: { b, c, v?, ve? }, with the ids found
    let follow = false;
    let seq = 0;

    const box = el('input', { type: 'search', placeholder: tr('Title, number (e.g. 1) or passage (e.g. John 3:16)'), 'aria-label': tr('Find a sermon by title, number or passage'), oninput: (e) => { query = e.target.value.trim(); on = null; shown = PAGE; list(); } });
    const followBox = el('input', { type: 'checkbox', onchange: (e) => { follow = e.target.checked; if (follow) here(); } });
    bar.append(el('div', { class: 'searchbar' }, box), el('label', { class: 'muted' }, followBox, ` ${tr('Sermons on the passage I am reading')}`));
    const out = el('div', { class: 'ws' });
    host.append(out);

    const credit = () => el('p', { class: 'muted', ...textAttrs() }, `${it.name}. ${it.attribution || ''} ${it.license ? `Licence: ${it.license}.` : ''}`,
      it.source_url ? [' ', el('a', { href: it.source_url, target: '_blank', rel: 'noopener' }, tr('Source'))] : '',
      // a collection in several volumes also links each volume's own page
      ...(it.volumes || []).flatMap((v) => [' · ', el('a', { href: v.url, target: '_blank', rel: 'noopener' }, v.title)]));
    const caveat = () => (it.caveat ? el('p', { class: 'basis', ...textAttrs() }, it.caveat) : '');

    async function loadIndex() {
      if (!index) index = await file(it, 'index.json.gz');
      return index;
    }

    async function matches() {
      const { list: all } = await loadIndex();
      if (on) { const ids = new Set(on.ids); return all.filter((r) => ids.has(r[0])); }
      if (!query) return all;
      const q = norm(query);
      if (/^\d+[a-z]?$/.test(q)) return all.filter((r) => norm(r[0]) === q || norm(r[0]).startsWith(`${q}-`) || String(number(r[0])) === q);
      const ref = /\d/.test(q) ? parseRef(query) : null;
      if (ref && bookOf(ref.b)) {
        const ids = new Set(await sermonsOn(it, ref));
        return all.filter((r) => ids.has(r[0]));
      }
      const words = q.split(/\s+/);
      return all.filter((r) => { const t = norm(`${r[1]} ${r[3] || ''} ${r[0]}`); return words.every((w) => t.includes(w)); });
    }

    async function list() {
      const my = ++seq;
      out.replaceChildren(el('p', { class: 'muted' }, tr('Loading…')));
      let found;
      try { found = await matches(); } catch { out.replaceChildren(el('p', { class: 'muted' }, tr('The sermons could not be loaded. Check your connection and try again.'))); return; }
      if (my !== seq) return;
      const heading = on ? tr('Sermons on {0}', nameOf(on)) : query ? tr('Sermons matching “{0}”', query) : it.name;
      out.replaceChildren(
        el('h2', {}, heading), on ? '' : caveat(),
        el('p', { class: 'muted' }, trn(found.length, '{0} sermon', '{0} sermons', found.length)),
        el('ul', { class: 'list' }, ...found.slice(0, shown).map((r) => el('li', {},
          el('button', { class: 'link', type: 'button', onclick: () => read(r[0]) }, `${r[0]}. ${r[1]}`),
          r[3] ? el('span', { class: 'muted' }, ` · ${r[3]}`) : ''))),
        found.length > shown ? el('button', { class: 'btn', type: 'button', onclick: () => { shown += PAGE; list(); } }, tr('Show {0} more', Math.min(PAGE, found.length - shown))) : '',
        found.length ? '' : el('p', { class: 'muted' }, on ? tr('No sermon in this collection has a text in this passage.') : tr('Nothing matches.')),
        on ? el('button', { class: 'btn', type: 'button', onclick: () => { on = null; list(); } }, tr('Show all sermons')) : '',
        credit());
      host.scrollTop = 0;
    }

    async function read(id) {
      const my = ++seq;
      out.replaceChildren(el('p', { class: 'muted' }, tr('Loading…')));
      try {
        const { list: all, vols } = await loadIndex();
        const row = all.find((r) => r[0] === id);
        const s = (await file(it, `s/${row[4]}.json.gz`))[id];
        if (my !== seq) return;
        const v = vols[row[2]] || {};
        const places = (s.osis || []).map((o) => { const [a, z] = o.split('-'); const [b, c, vs] = a.split('.'); return { b, c: +c, ...(vs ? { v: +vs } : {}), ...(z && vs ? { ve: +z.split('.')[2] } : {}) }; });
        const blocks = () => s.blocks.map((b) => (b[0] === 'h' ? el(`h${Math.min(b[1] + 1, 6)}`, own, ...inline(b[2]))
          : b[0] === 'q' ? el('blockquote', { style: 'white-space:pre-line', ...own }, ...inline(b[1]))
            : el('p', { style: 'white-space:pre-line', ...own }, ...inline(b[1]))));
        const body = blocks();
        out.replaceChildren(
          el('button', { class: 'btn', type: 'button', onclick: () => list() }, tr('← All sermons')),
          el('article', { class: 'entry sermon' },
            el('h2', own, row[1]),
            el('p', { class: 'muted' }, row[2] && v.year ? tr('Sermon {0} · {1}, volume {2}, {3}', s.n, v.series || '', row[2], v.year) : tr('Sermon {0} · {1}', s.n, v.series || '')),
            s.quote != null ? el('blockquote', { style: 'white-space:pre-line', ...own }, s.quote, el('br'), places.length
              ? el('button', { class: 'link', type: 'button', title: tr('Go to this passage'), onclick: () => ctx.goto(places[0]) }, s.ref)
              : s.ref) : '',
            ...body,
            quoteButton({ nodes: body, fresh: blocks, lang: it.lang, from: `${it.short || it.name} · ${row[1]}`, credit: workCredit(it, [it.volumes?.find((x) => x.vol === row[2])?.url]) })),
          el('p', { class: 'muted' }, tr('The text is shown as the edition prints it.')), credit());
        host.scrollTop = 0;
      } catch { out.replaceChildren(el('p', { class: 'muted' }, tr('This sermon could not be loaded.')), el('button', { class: 'btn', type: 'button', onclick: () => list() }, tr('← All sermons'))); }
    }

    async function limit(r) {
      box.value = '';
      query = '';
      shown = PAGE;
      on = { ...r, ids: await sermonsOn(it, r) };
      list();
    }
    const here = () => { const p = ctx.passage(); limit({ b: p.b, c: p.c, ...(p.v ? { v: p.v, ...(p.ve ? { ve: p.ve } : {}) } : {}) }); };

    const un = bus.on('sermonsAt', (r) => { if (r.id === it.id) { followBox.checked = follow = false; limit({ b: r.b, c: r.c, ...(r.v ? { v: r.v } : {}) }); } });
    // a sermon chosen in another list (ui/connections.js); it may have been chosen before this panel existed
    const wanted = (t) => { if (t && !t.done && t.id === it.id) { t.done = true; read(t.sermon); } };
    const unRead = bus.on('sermonRead', wanted);
    list();
    wanted(bus.last('sermonRead'));
    return { refresh: () => { if (follow) here(); }, destroy: () => { un(); unRead(); } };
  },
};
