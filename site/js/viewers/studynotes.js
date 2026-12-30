// Translators' notes and study notes that follow the passage, and the Translation Academy articles they point to.
import { el, norm } from '../core/dom.js';
import { getNotes, getArticles, getDictionary, dictionaryIndex, itemsOf } from '../core/data.js';
import { rich } from './markup.js';
import { bookOf, parseOsis } from '../core/refs.js';
import { blocks, inline, target, entriesFor, heading } from '../core/notesmd.js';
import * as bus from '../core/bus.js';
import { quoteButton, workCredit } from '../ui/quote.js';
import { tr, msgs, textAttrs } from '../core/i18n.js';

const library = () => itemsOf('notes').find((i) => i.kind === 'articles');

// Turns parsed Markdown into elements. `links` are the references a study note marks in italics: [[label, "Gen.1.3"]].
export function renderer(ctx, from, openArticle, articles, links = [], openTerm = null) {
  const queue = [...links];
  const button = (label, fn) => el('button', { class: 'link', type: 'button', onclick: fn }, ...label);
  const span = (node) => {
    if (typeof node === 'string') return node;
    const [kind, a, b] = node;
    if (kind === 'br') return el('br');
    if (kind === 'b') return el('strong', {}, ...a.map(span));
    if (kind === 'i') {
      const i = a.length === 1 && typeof a[0] === 'string' ? queue.findIndex((x) => x[0] === a[0].trim()) : -1;
      if (i < 0) return el('em', {}, ...a.map(span));
      const [[label, ref]] = queue.splice(i, 1);
      return button([label], () => ctx.goto(parseOsis(ref)));
    }
    if (kind === 'sup' || kind === 'u') return el(kind, {}, ...a.map(span));
    const to = target(a, from);
    let label = b.map(span);
    if (to?.article && articles?.[to.article]) {
      if (!label.length) label = [articles[to.article].title];
      return button(label, () => openArticle(to.article));
    }
    if (!label.length) label = [a.split('/').at(-1)];
    if (to?.ref) return button(label, () => ctx.goto(to.ref));
    if (to?.dict && openTerm) return button(label, () => openTerm(to.dict, to.word));
    if (to?.url) return el('a', { href: to.url, target: '_blank', rel: 'noopener' }, ...label);
    return el('span', {}, ...label);
  };
  const block = (node) => {
    const [kind, a, b] = node;
    if (kind === 'h') return el(`h${Math.min(6, a + 2)}`, {}, ...b.map(span));
    if (kind === 'p') return el('p', {}, ...a.map(span));
    if (kind === 'q') return el('blockquote', {}, ...a.map(span));
    if (kind === 'table') return el('table', {}, ...a.map((row) => el('tr', {}, ...row.map((c) => el('td', {}, ...c.map(span))))));
    return el(a ? 'ol' : 'ul', a && node[3] > 1 ? { start: node[3] } : {}, ...b.map((it) => el('li', {}, ...it.kids.map(span), ...it.sub.map(block))));
  };
  const own = textAttrs();
  const mark = (n) => { for (const [k, v] of Object.entries(own)) n.setAttribute(k, v); return n; };
  return { all: (text) => blocks(text).map(block).map(mark), line: (text) => inline(text).map(span) };
}

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    const out = el('div', { class: 'ws studynotes' });
    host.append(out);
    const isLibrary = item.kind === 'articles';
    let articles = null; // of the Translation Academy, loaded once
    let seq = 0;
    let at = null; // the verse chosen from a verse's menu, until the passage changes
    let q = '';

    const caveat = (it) => (it.caveat ? el('p', { class: 'basis', ...textAttrs() }, it.caveat) : '');
    const credit = (it) => el('p', { class: 'muted', ...textAttrs() }, `${it.attribution || ''} ${it.license || ''}`, it.source_url ? [' · ', el('a', { href: it.source_url, target: '_blank', rel: 'noopener' }, tr('source'))] : '');
    const loadArticles = async () => {
      const lib = library();
      if (!articles && lib) articles = await getArticles(lib.id).catch(() => null);
      return articles;
    };
    const failed = () => el('p', { class: 'muted' }, tr('This page could not be loaded.'));

    async function article(key) {
      const my = ++seq;
      await loadArticles();
      if (my !== seq) return;
      const a = articles?.[key];
      if (!a) { out.replaceChildren(failed()); return; }
      const r = renderer(ctx, { article: key }, article, articles);
      out.replaceChildren(
        el('button', { class: 'btn', type: 'button', onclick: () => { if (isLibrary) contents(); else draw(); } }, isLibrary ? tr('All articles') : tr('Back to the notes')),
        el('h2', {}, a.title), a.question ? el('p', { class: 'muted' }, a.question) : '', ...r.all(a.text), credit(library()));
      host.scrollTop = 0;
    }

    // ---- the Translation Academy on its own: a list of articles
    const PARTS = msgs({ intro: 'Introduction', process: 'Process', translate: 'Translating', checking: 'Checking' });
    async function contents() {
      const my = ++seq;
      await loadArticles();
      if (my !== seq) return;
      if (!articles) { out.replaceChildren(failed()); return; }
      const found = Object.entries(articles).filter(([, a]) => !q || norm(`${a.title} ${a.question}`).includes(q))
        .sort((a, z) => a[1].title.localeCompare(z[1].title));
      out.replaceChildren(el('h2', {}, item.name), caveat(item),
        ...Object.entries(PARTS).map(([part, name]) => {
          const list = found.filter(([k]) => k.startsWith(`${part}/`));
          if (!list.length) return '';
          const items = el('ul', { class: 'plist' }, ...list.map(([k, a]) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => article(k) }, a.title))));
          return el('details', { open: q || part === 'translate' ? '' : null }, el('summary', {}, tr(name)), items);
        }),
        found.length ? '' : el('p', { class: 'muted' }, tr('No article matches.')), credit(item));
    }

    // ---- a term of a dictionary that a note names
    async function term(dict, word) {
      const my = ++seq;
      const work = itemsOf('lexicon').find((i) => i.id === dict);
      const d = work && await getDictionary(word, dict);
      if (my !== seq) return;
      const titles = d ? await dictionaryIndex(dict).catch(() => []) : [];
      if (my !== seq) return;
      out.replaceChildren(
        el('button', { class: 'btn', type: 'button', onclick: () => draw() }, tr('Back to the notes')),
        ...(d ? [el('h2', {}, titles.find(([, k]) => k === d.word)?.[0] || d.word), ...d.text.split('\n').map((t) => el('p', textAttrs(), ...rich(ctx, t))), credit(work)] : [failed()]));
      host.scrollTop = 0;
    }

    // ---- notes on the passage
    function note({ entry, chapter }, p) {
      const r = renderer(ctx, { b: p.b, c: chapter }, article, articles, entry.l, term);
      const head = heading(entry, chapter, p.c);
      const body = r.all(entry.t || '');
      const quote = body.length ? quoteButton({
        nodes: body, fresh: () => r.all(entry.t || ''), lang: item.lang,
        from: [item.name, `${bookOf(p.b)?.name || p.b} ${chapter}`, head].join(' · '), credit: workCredit(item),
      }) : '';
      if (entry.v === undefined) return el('details', { class: 'entry' }, el('summary', {}, head), ...body, quote);
      const hebrew = /[֐-׿]/.test(entry.q || '');
      const support = entry.sr && target(entry.sr, {});
      const about = support?.article && articles?.[support.article];
      return el('article', { class: 'entry' }, el('h3', {}, head),
        entry.q ? el('p', { class: 'orig', lang: hebrew ? 'he' : 'grc', dir: hebrew ? 'rtl' : 'ltr' }, entry.q) : '',
        ...body, quote,
        about ? el('p', { class: 'muted' }, tr('More on this: '), el('button', { class: 'link', type: 'button', onclick: () => article(support.article) }, about.title)) : '');
    }

    async function draw() {
      const my = ++seq;
      const p = at || ctx.passage();
      let data = null;
      try {
        if (item.books?.includes(p.b)) data = await getNotes(item.id, p.b);
      } catch {
        if (my === seq) out.replaceChildren(failed());
        return;
      }
      if (item.id === 'uw-notes') await loadArticles();
      if (my !== seq) return;
      const all = entriesFor(data, p.c);
      let shown = p.v ? entriesFor(data, p.c, p.v) : all;
      if (p.v && p.ve) shown = all.filter((x) => { for (let v = p.v; v <= p.ve; v++) if (entriesFor({ c: { [x.chapter]: [x.entry] } }, p.c, v).length) return true; return false; });
      const front = p.c === 1 && !p.v ? data?.front || [] : [];
      const r = renderer(ctx, { b: p.b, c: p.c }, article, articles, [], term);
      out.replaceChildren(
        el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}${p.v ? `:${p.v}${p.ve ? `-${p.ve}` : ''}` : ''}`),
        caveat(item),
        ...front.map((e) => el('details', { class: 'entry' }, el('summary', {}, e.ref ? tr('Book introduction') : tr('A note the source gives no verse for')), ...r.all(e.t || ''))),
        ...(shown.length ? shown.map((x) => note(x, p)) : [el('p', { class: 'muted' }, tr('No note for this passage in this work.'))]),
        p.v && shown.length < all.length ? el('button', { class: 'btn', type: 'button', onclick: () => { at = { b: p.b, c: p.c }; draw(); } }, tr('Show the whole chapter')) : '',
        p.c !== 1 && data?.front?.length ? el('button', { class: 'btn', type: 'button', onclick: () => ctx.goto({ b: p.b, c: 1 }) }, tr('Book introduction (chapter 1)')) : '',
        credit(item));
      host.scrollTop = 0;
    }

    if (isLibrary) {
      bar.append(el('div', { class: 'searchbar' }, el('input', { type: 'search', placeholder: tr('Find an article'), 'aria-label': tr('Find an article'), oninput: (e) => { q = norm(e.target.value.trim()); contents(); } })));
      contents();
      return { refresh() {}, destroy() {} };
    }
    const un = bus.on('notesAt', (x) => {
      if (x.id !== item.id) return;
      at = { b: x.b, c: x.c, v: x.v };
      if (x.article) article(x.article); else draw();
    });
    draw();
    let last = JSON.stringify(ctx.passage());
    return {
      // only a new passage redraws: an open article or chosen verse keeps its place
      refresh: () => { const now = JSON.stringify(ctx.passage()); if (now !== last) { last = now; at = null; draw(); } },
      destroy: un,
    };
  },
};
