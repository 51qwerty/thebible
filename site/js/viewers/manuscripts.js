import { el, norm } from '../core/dom.js';
import { itemsOf, getChapter, getImages } from '../core/data.js';
import { bookOf } from '../core/refs.js';
import { isTokens, plain } from '../core/text.js';

// Longest-common-subsequence diff of two word lists; returns the words unique to each side.
function diff(a, b) {
  const A = a.map(norm);
  const B = b.map(norm);
  const dp = Array.from({ length: A.length + 1 }, () => new Uint16Array(B.length + 1));
  for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) dp[i][j] = A[i] === B[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const ea = new Set();
  const eb = new Set();
  let i = 0;
  let j = 0;
  while (i < A.length && j < B.length) {
    if (A[i] === B[j]) { i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) ea.add(i++); else eb.add(j++);
  }
  while (i < A.length) ea.add(i++);
  while (j < B.length) eb.add(j++);
  return [ea, eb];
}
const words = (v) => (isTokens(v) ? v.map((t) => t[0]) : plain(v).split(/\s+/).filter(Boolean));

function collate(ctx) {
  const { host, bar } = ctx;
  const eds = itemsOf('original');
  const cfg = (ctx.pane.cfg ??= {});
  const out = el('div', { class: 'ws' });
  host.append(out);
  const pairs = [...new Set(eds.map((e) => e.lang))].filter((l) => eds.filter((e) => e.lang === l).length > 1);
  if (!pairs.length) {
    out.append(el('h2', {}, 'Compare original editions'),
      el('p', {}, 'This tool lines up two editions of the Hebrew or Greek text, verse by verse, and marks the words that differ. It needs two editions in the same language.'),
      el('p', { class: 'muted' }, `Installed: ${eds.map((e) => e.name).join('; ') || 'none'}. Add another edition (for example a Byzantine or Textus Receptus Greek text) with scripts/admin.py; see docs/ADMIN.md.`));
    return { refresh() {}, destroy() {} };
  }
  const first = eds.find((e) => e.lang === pairs[0]);
  cfg.a = eds.some((e) => e.id === cfg.a) ? cfg.a : first.id;
  const A = () => eds.find((e) => e.id === cfg.a);
  const others = () => eds.filter((e) => e.lang === A().lang && e.id !== A().id);
  const pick = (get, set, list, label) => el('select', { 'aria-label': label, onchange: (e) => { set(e.target.value); ctx.save(); buildBar(); draw(); } },
    ...list.map((e) => el('option', { value: e.id, selected: get() === e.id }, e.name)));
  function buildBar() {
    if (!others().some((e) => e.id === cfg.b)) cfg.b = others()[0]?.id;
    bar.replaceChildren(el('div', { class: 'searchbar' },
      pick(() => cfg.a, (v) => { cfg.a = v; }, eds.filter((e) => pairs.includes(e.lang)), 'First edition'),
      pick(() => cfg.b, (v) => { cfg.b = v; }, others(), 'Second edition')));
  }
  let seq = 0;
  async function draw() {
    const my = ++seq;
    const p = ctx.passage();
    const a = A();
    const b = eds.find((e) => e.id === cfg.b);
    const [ra, rb] = await Promise.all([getChapter(a.id, p.b, p.c), getChapter(b.id, p.b, p.c)]);
    if (my !== seq) return;
    const blocks = [el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`)];
    if (!ra.length || !rb.length) blocks.push(el('p', { class: 'note' }, 'One of these editions does not include this book.'));
    let same = 0;
    for (let n = 1; n <= Math.max(ra.length, rb.length); n++) {
      const wa = words(ra[n - 1] || '');
      const wb = words(rb[n - 1] || '');
      const [da, db] = diff(wa, wb);
      if (!da.size && !db.size) { same++; continue; }
      const line = (ws, d, ed) => el('p', { class: 'line', lang: ed.lang, dir: ed.lang === 'he' ? 'rtl' : null },
        el('span', { class: 'tag' }, ed.short), ...ws.flatMap((w, i) => [d.has(i) ? el('mark', {}, w) : w, ' ']));
      blocks.push(el('div', { class: 'verse' }, el('span', { class: 'num' }, n), el('div', { class: 'lines' }, line(wa, da, a), line(wb, db, b))));
    }
    blocks.splice(1, 0, el('p', { class: 'muted' }, `${same} verses are identical in both editions (accents and capitalization ignored). Words that differ are marked below.`));
    out.replaceChildren(...blocks);
  }
  buildBar();
  draw();
  return { refresh: draw, destroy() {} };
}

const bookName = (id) => bookOf(id)?.name || id;
const external = (href, text) => el('a', { href, target: '_blank', rel: 'noopener noreferrer' }, text);

// One manuscript: photographs of the pages that carry the passage (held on the owner's server), and links.
function card(ctx) {
  const { host } = ctx;
  const it = ctx.item;
  const out = el('div', { class: 'ws' });
  host.append(out);
  let seq = 0;
  let shown = '';

  function figure(i) {
    return el('figure', {},
      el('a', { href: i.url, target: '_blank', rel: 'noopener noreferrer' }, el('img', { src: i.thumb || i.url, alt: i.label || it.name, loading: 'lazy', referrerpolicy: 'no-referrer' })),
      el('figcaption', {}, i.label || '', i.page ? [' · ', external(i.page, 'at the holder')] : ''));
  }

  // Where else in this manuscript there are pictures, as buttons that move the passage there.
  function index(imgs) {
    const byBook = new Map();
    for (const r of imgs.flatMap((i) => [].concat(i.ref || []))) {
      const [b, c] = r.split('.');
      if (!byBook.has(b)) byBook.set(b, new Set());
      byBook.get(b).add(+c);
    }
    return el('details', { class: 'entry' }, el('summary', {}, 'Chapters pictured'),
      ...[...byBook].filter(([b]) => bookOf(b)).map(([b, cs]) => el('p', {}, el('strong', {}, `${bookName(b)} `),
        ...[...cs].sort((x, y) => x - y).map((c) => el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ b, c }) }, `${c} `)))));
  }

  async function draw() {
    const my = ++seq;
    const p = ctx.passage();
    const chapter = `${p.b}.${p.c}`;
    const imgs = it.features?.images ? await getImages(it.id) : [];
    if (my !== seq || shown === chapter) return;
    shown = chapter;
    const on = (refs) => [].concat(refs || []).some((r) => r === chapter || r.startsWith(`${chapter}.`));
    const here = imgs.filter((i) => !i.ref || on(i.ref));
    const near = imgs.filter((i) => on(i.near));
    const links = (it.links || []).filter((l) => l.books.includes(p.b));
    const other = (it.links || []).filter((l) => !l.books.includes(p.b));
    const linkList = (ls) => el('ul', { class: 'plist' }, ...ls.map((l) => el('li', {}, external(l.url, l.name), l.note ? el('span', { class: 'muted' }, ` ${l.note}`) : '')));
    out.replaceChildren(...[
      el('h2', {}, it.name),
      it.description ? el('p', {}, it.description) : null,
      imgs.length ? el('h3', {}, `${bookName(p.b)} ${p.c}`) : null,
      here.length ? el('div', { class: 'gallery' }, ...here.map(figure)) : null,
      near.length ? el('p', { class: 'muted' }, 'Neighbouring pages, in case the estimate is out:') : null,
      near.length ? el('div', { class: 'gallery' }, ...near.map(figure)) : null,
      imgs.length && !here.length && !near.length ? el('p', { class: 'muted' }, 'No page of this manuscript is pictured for this chapter.') : null,
      imgs.length ? index(imgs) : null,
      links.length ? linkList(links) : null,
      it.links && !links.length ? el('p', { class: 'muted' }, `Nothing listed here contains ${bookName(p.b)}.`) : null,
      it.links && other.length ? el('details', { class: 'entry' }, el('summary', {}, 'Other books'), linkList(other)) : null,
      el('p', { class: 'muted' }, it.attribution || it.license || '', it.license_url ? [' ', external(it.license_url, 'Licence')] : '',
        it.source_url ? [' · ', external(it.source_url, 'Source')] : ''),
    ].filter(Boolean));
    host.scrollTop = 0;
  }
  draw();
  return { refresh: draw, destroy() {} };
}

export default { mount: (ctx) => (ctx.item.id === 'collate' ? collate(ctx) : card(ctx)) };
