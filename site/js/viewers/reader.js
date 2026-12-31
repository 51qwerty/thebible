// Reading guides (Bible topics, creeds and confessions, Daily Light) and books (scripts/books.py). A list of pages, and
// one page at a time.
import { creditNodes } from '../core/credit.js';
import { el, norm } from '../core/dom.js';
import { crisisPage } from '../core/crisis.js';
import { item as itemOf, itemsOf, getGuide } from '../core/data.js';
import { isRtl } from '../core/lang.js';
import { parseOsis, fmtRef } from '../core/refs.js';
import { refList } from '../ui/reflist.js';
import * as bus from '../core/bus.js';
import { rich, bookText } from './markup.js';
import { mineFirst } from '../core/lang.js';
import { ownText } from '../ui/versions.js';
import { tr, num, textAttrs } from '../core/i18n.js';
import { showList, sermonSections } from '../ui/connections.js';
import { entries } from '../ui/find.js';

// What a question is about: "what is baptism?" and "how to be saved" are asked about "baptism" and "saved".
const ASKING = /^(help (with|for) |i am |i'm |feeling |(what|who) (does the bible say (about )?|is |are |was |were )(a |an |the )?|how (do i |can i |to )(be )?)/;
export const subject = (text) => norm(text).trim().replace(/[?.!]+$/, '').replace(/\s+/g, ' ').replace(ASKING, '').trim();

// The page of a guide that answers a word such as "worry" or "grief": { item, page } or null.
export async function findTopic(text) {
  const q = subject(text);
  if (!q) return null;
  // said first, and without waiting for anything to load
  const urgent = crisisPage(text);
  const help = urgent && itemsOf('guide').find((i) => i.help);
  if (help) return { item: help.id, page: urgent };
  for (const it of itemsOf('guide').filter((i) => i.help)) {
    try {
      const found = (await getGuide(it.id)).pages.find((p) => norm(p.title) === q || (p.words || []).includes(q));
      if (found) return { item: it.id, page: found.id };
    } catch { /* offline and not yet stored */ }
  }
  return null;
}

const two = (n) => String(n).padStart(2, '0');
export const today = (d = new Date()) => `${two(d.getMonth() + 1)}.${two(d.getDate())}`;

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    let guide = null;
    let current = null; // the page on screen
    let seq = 0;
    let q = '';
    let layer = (ownText(itemsOf('bible', 'translation')) || itemsOf('bible')[0])?.id;
    const out = el('div', { class: 'ws guide' });
    const own = textAttrs(item.gloss_lang || item.lang || 'en', isRtl(item.gloss_lang || item.lang || 'en', item.script)); // of the work's own words
    const input = el('input', { type: 'search', placeholder: item.help ? tr('Search topics: worry, grief, hope…') : tr('Find a page'), 'aria-label': tr('Find a page'), oninput: () => { q = norm(input.value).trim(); contents(); } });
    const step = (by) => {
      const i = guide.pages.findIndex((p) => p.id === current);
      if (i >= 0) show(guide.pages[(i + by + guide.pages.length) % guide.pages.length].id);
    };
    const version = el('select', { class: 'mini', 'aria-label': tr('Show verses from'), onchange: (e) => { layer = e.target.value; out.querySelectorAll('.reflist').forEach((r) => r.refresh()); } },
      ...mineFirst(itemsOf('bible', 'translation')).map((i) => el('option', { value: i.id }, i.short)));
    if (layer) version.value = layer;
    bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); const first = q && matches()[0]; if (first) show(first.id); } },
      input,
      el('button', { class: 'btn', type: 'button', onclick: () => { input.value = ''; q = ''; contents(); } }, tr('Contents')),
      ...(item.daily ? [
        el('button', { class: 'btn', type: 'button', onclick: () => step(-1) }, tr('Previous day')),
        el('button', { class: 'btn', type: 'button', onclick: () => show(today()) }, tr('Today')),
        el('button', { class: 'btn', type: 'button', onclick: () => step(1) }, tr('Next day')),
      ] : []),
      ...(item.book ? [
        el('button', { class: 'btn', type: 'button', onclick: () => turn(-1) }, tr('Previous')),
        el('button', { class: 'btn', type: 'button', onclick: () => turn(1) }, tr('Next')),
      ] : []),
      item.help ? version : null));
    host.append(out);
    // A book has a first and a last page: from the contents, Next starts it.
    const turn = (by) => {
      if (!guide) return;
      const next = guide.pages[current === null ? (by > 0 ? 0 : -1) : guide.pages.findIndex((p) => p.id === current) + by];
      if (next) show(next.id); else contents();
    };

    const matches = () => guide.pages.filter((p) => !q || (item.help && p.id === crisisPage(q))
      || [p.title, p.group, ...(p.words || [])].some((t) => norm(t).includes(q)));
    const review = () => (item.caveat ? el('p', { class: 'basis', ...textAttrs() }, item.caveat) : null);
    const notice = () => (guide.notice ? el('p', { class: 'muted', ...textAttrs() }, ...rich(ctx, guide.notice)) : null);
    const credit = () => el('p', { class: 'muted', ...textAttrs() }, ...creditNodes(item, `${item.attribution || ''} ${item.license || ''}`),
      // the timeline opens this book in place of the web copy, so the page itself links to where it came from
      ...(item.id === 'book-great-events' && item.source_url ? [' · ', el('a', { href: item.source_url, target: '_blank', rel: 'noopener noreferrer' }, 'Project Gutenberg')] : []));

    function contents() {
      if (!guide) return;
      seq++;
      current = null;
      const found = matches();
      const groups = new Map();
      for (const p of found) groups.set(p.group, [...(groups.get(p.group) || []), p]);
      const links = (pages) => el('ul', { class: 'plist' }, ...pages.map((p) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => show(p.id) }, p.title))));
      out.replaceChildren(...[el('h2', own, item.name), review(), notice(),
        ...[...groups].map(([name, pages]) => (item.help || q || groups.size === 1
          ? el('section', own, el('h3', {}, name), links(pages))
          : el('details', own, el('summary', {}, name), links(pages)))),
        found.length ? null : el('p', { class: 'muted' }, tr('Nothing matches. Try another word, or search the Bible text.')),
        credit()].filter(Boolean));
      host.scrollTop = 0;
    }

    const passage = (r) => el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(parseOsis(r)) }, fmtRef(parseOsis(r)));
    function block([kind, value]) {
      // A book's words are printed as they are: only the references the importer marked are read in them.
      const marked = (text) => (item.book ? bookText(ctx, text) : rich(ctx, text));
      if (kind === 'pre') return el('pre', own, value);
      if (kind === 'table') return el('div', { class: 'scrollx', ...own }, el('table', {}, el('tbody', {}, ...value.map((row) => el('tr', {}, ...row.map((c) => el('td', {}, ...marked(c))))))));
      if (kind === 'h') return el('h3', own, value);
      // A paragraph of a scanned book: its words, with a link to the page image wherever a printed page begins.
      if (kind === 'sp') return el('p', own, ...value.map((v) => (typeof v === 'string' ? v
        : el('a', { class: 'scanpage', href: v[1], target: '_blank', rel: 'noopener noreferrer' }, v[0]))));
      if (kind === 'q') return el('blockquote', own, ...marked(value));
      if (kind === 'refs') return refList(value, { layer: () => layer, onOpen: (r) => ctx.goto(r), page: 50 });
      if (kind === 'cite') return el('p', { class: 'cite' }, ...value.flatMap((r, i) => [i ? '; ' : '', passage(r)]));
      return el('p', own, ...marked(value));
    }

    // What else the site has on a topic page: the sermons on its passages, and dictionary and topical-book entries.
    function related(meta, blocks) {
      const box = el('section', { class: 'related' });
      const refs = blocks.filter(([k]) => k === 'refs' || k === 'cite').flatMap(([, v]) => v).filter((r) => typeof r === 'string').map(parseOsis);
      const my = seq;
      Promise.all([sermonSections(ctx.open, refs), findEntries(meta)]).then(([sermons, found]) => {
        if (my !== seq || (!sermons.length && !found.length)) return;
        box.append(el('h3', {}, tr('More on this')),
          sermons.length ? el('button', { class: 'btn', type: 'button', onclick: () => showList(tr('Sermons on these passages'), sermons) }, tr('Sermons on these passages ({0})', num(sermons.reduce((n, [, rows]) => n + rows.length, 0)))) : '',
          el('ul', { class: 'plist' }, ...found.map((d) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => { ctx.open(d.item); bus.emit('dictAt', d); } }, `${d.title} · ${itemOf(d.item).short || itemOf(d.item).name}`)))));
      }, () => {});
      return box;
    }
    // The books' entries under the page's title, else under one of its own search words.
    async function findEntries(meta) {
      for (const q of [meta.title, ...(meta.words || [])].map((t) => norm(t))) {
        const found = await entries(q);
        if (found.length) return found;
      }
      return [];
    }

    async function show(id) {
      const meta = guide?.pages.find((p) => p.id === id);
      if (!meta) return;
      const my = ++seq;
      current = id;
      let blocks;
      try { blocks = (await getGuide(item.id, meta.part))[id]; } catch {
        if (my === seq) out.replaceChildren(el('p', { class: 'muted' }, tr('This page could not be loaded.')));
        return;
      }
      if (my !== seq) return;
      out.replaceChildren(...[el('h2', own, meta.title), el('p', { class: 'muted', ...own }, meta.group), review(),
        // Daily Light's readings are made only of verses of Scripture, so the browser must not translate them.
        ...blocks.map((b) => { const node = block(b); if (item.daily && b[0] === 'p') node.setAttribute('translate', 'no'); return node; }),
        item.help ? related(meta, blocks) : null, item.help ? notice() : null, credit()].filter(Boolean));
      host.scrollTop = 0;
    }

    const wanted = (t) => (t?.item === item.id ? t.page : null);
    const un = bus.on('guide:open', (t) => { if (wanted(t)) show(t.page); });
    getGuide(item.id).then((g) => {
      guide = g;
      const first = wanted(bus.last('guide:open')) || (item.daily ? today() : null);
      if (first) show(first); else contents();
    }).catch(() => out.replaceChildren(el('p', { class: 'muted' }, tr('{0} could not be loaded.', item.name))));
    return { refresh() {}, destroy: un };
  },
};
