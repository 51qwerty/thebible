import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { getSigla, own } from '../ui/connections.js';
import { eraYear } from '../core/people.js';
import { item, itemsOf, getChapter, getImages, getReadings } from '../core/data.js';
import { bookOf } from '../core/refs.js';
import { MAQAF, isTokens, plain } from '../core/text.js';
import { tr, trn, trx, msg, textAttrs, textDir, uiRtl, uiLang } from '../core/i18n.js';

// What two editions may differ in without it counting as a different word. Punctuation, capitals and editorial signs
// are always ignored; accents, breathings and Hebrew points only when `marks` is set.
const SIGNS = /[⸀-⸅]\d?/g; // apparatus signs, with the number that tells two in one verse apart
const key = (w, marks) => {
  const s = w.normalize('NFD').replace(SIGNS, '').replace(/[\p{P}\p{S}\p{N}]/gu, '');
  return (marks ? s.replace(/\p{M}/gu, '') : s).toLowerCase().normalize('NFC');
};

// Longest-common-subsequence diff of two word lists; returns the positions of the words unique to each side.
// A "word" that is nothing but punctuation or signs has an empty key and takes no part.
function diff(a, b, marks) {
  const keys = (ws) => ws.map((w, i) => [key(w.w, marks), i]).filter(([k]) => k);
  const A = keys(a);
  const B = keys(b);
  const dp = Array.from({ length: A.length + 1 }, () => new Uint16Array(B.length + 1));
  for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) dp[i][j] = A[i][0] === B[j][0] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const ea = new Set();
  const eb = new Set();
  let i = 0;
  let j = 0;
  while (i < A.length && j < B.length) {
    if (A[i][0] === B[j][0]) { i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) ea.add(A[i++][1]); else eb.add(B[j++][1]);
  }
  while (i < A.length) ea.add(A[i++][1]);
  while (j < B.length) eb.add(B[j++][1]);
  return [ea, eb];
}
// Each word with what follows it, so the text is shown as the edition prints it.
const words = (v) => (isTokens(v)
  ? v.map((t) => ({ w: t[0], post: t[1] || '' }))
  : plain(v).split(/\s+|(?<=־)/).filter(Boolean).map((w) => ({ w, post: '' })));

// Mark 16 has two endings. Nestle 1904 holds the shorter one as "verse 99"; SBLGNT prints it in double brackets at
// the end of verse 8. When one side has the separate verse, take it out of both so like is compared with like.
function shorterEnding(ra, rb) {
  if (!ra[98]?.length && !rb[98]?.length) return null;
  return [ra, rb].map((r) => {
    if (r[98]?.length) return words(r.splice(98)[0]);
    const v = words(r[7] || '');
    const at = v.findIndex((w, i) => i > 0 && w.w.startsWith('⟦'));
    if (at < 0) return [];
    r[7] = v.slice(0, at).map((w) => [w.w, w.post]);
    return v.slice(at);
  });
}

const LEGEND = [
  ['⸀', msg('the next word has a variant reading')],
  ['⸂ ⸃', msg('the words between them have a variant reading')],
  ['⸁, ⸄ ⸅', msg('the same, for a second variant in one verse (a number may follow a sign for the same reason)')],
  ['[ ]', msg('words whose place in the text is doubtful')],
  ['⟦ ⟧', msg('a passage the editor does not take to be part of the original text')],
];

function collate(ctx) {
  const { host, bar } = ctx;
  const eds = itemsOf('original');
  const cfg = (ctx.pane.cfg ??= {});
  const out = el('div', { class: 'ws' });
  host.append(out);
  const pairs = [...new Set(eds.map((e) => e.lang))].filter((l) => eds.filter((e) => e.lang === l).length > 1);
  if (!pairs.length) {
    out.append(el('h2', {}, tr('Compare original editions')),
      el('p', {}, tr('This tool lines up two editions of the Hebrew or Greek text, verse by verse, and marks the words that differ. It needs two editions in the same language.')),
      el('p', { class: 'muted' }, tr('Installed: {0}. Add another edition with scripts/admin.py; see docs/ADMIN.md.', eds.map((e) => e.name).join('; ') || tr('none'))));
    return { refresh() {}, destroy() {} };
  }
  const first = eds.find((e) => e.lang === pairs[0]);
  cfg.a = eds.some((e) => e.id === cfg.a && pairs.includes(e.lang)) ? cfg.a : first.id;
  cfg.marks ??= true;
  const A = () => eds.find((e) => e.id === cfg.a);
  const others = () => eds.filter((e) => e.lang === A().lang && e.id !== A().id);
  const pick = (get, set, list, label) => el('select', { 'aria-label': label, onchange: (e) => { set(e.target.value); ctx.save(); buildBar(); draw(); } },
    ...list.map((e) => el('option', { value: e.id, selected: get() === e.id }, e.name)));
  function buildBar() {
    if (!others().some((e) => e.id === cfg.b)) cfg.b = others()[0]?.id;
    bar.replaceChildren(el('div', { class: 'searchbar' },
      pick(() => cfg.a, (v) => { cfg.a = v; }, eds.filter((e) => pairs.includes(e.lang)), tr('First edition')),
      pick(() => cfg.b, (v) => { cfg.b = v; }, others(), tr('Second edition')),
      el('label', { class: 'cmp-opt' },
        el('input', { type: 'checkbox', checked: cfg.marks, onchange: (e) => { cfg.marks = e.target.checked; ctx.save(); draw(); } }),
        ` ${A().lang === 'he' ? tr('Ignore vowel points and accents') : tr('Ignore accents and breathings')}`)));
  }
  let seq = 0;
  async function draw() {
    const my = ++seq;
    const p = ctx.passage();
    const a = A();
    const b = eds.find((e) => e.id === cfg.b);
    const chapters = await Promise.all([getChapter(a.id, p.b, p.c), getChapter(b.id, p.b, p.c)]);
    if (my !== seq) return;
    const [ra, rb] = chapters.map((c) => [...c]); // copies: the Mark 16 step below edits them
    const title = el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`);
    if (!ra.length || !rb.length) {
      out.replaceChildren(title, el('p', { class: 'note' }, tr('One of these editions does not include this book.')), credits([a, b]));
      return;
    }
    const ending = p.b === 'Mark' && p.c === 16 ? shorterEnding(ra, rb) : null;
    const rows = [];
    for (let n = 1; n <= Math.max(ra.length, rb.length); n++) rows.push([n, words(ra[n - 1] || ''), words(rb[n - 1] || '')]);
    if (ending) rows.push(['', ...ending]);

    let same = 0;
    let differ = 0;
    let shown = '';
    const verses = [];
    for (const [n, wa, wb] of rows) {
      if (!wa.length && !wb.length) continue; // a number neither edition has
      const [da, db] = diff(wa, wb, cfg.marks);
      if (!da.size && !db.size) { same++; continue; }
      differ++;
      const line = (ws, d, ed) => {
        shown += ws.map((w) => w.w + w.post).join(' ');
        return el('p', { class: 'line', lang: ed.lang, dir: textDir(ed.lang === 'he') },
          el('span', { class: 'tag' }, ed.short),
          ...(ws.length ? ws.flatMap((w, i) => [d.has(i) ? el('mark', {}, w.w) : w.w, w.post, w.post.endsWith(MAQAF) || w.w.endsWith(MAQAF) ? '' : ' '])
            : [el('span', { class: 'muted', lang: uiLang(), dir: uiRtl() ? 'rtl' : 'ltr', translate: 'yes' }, tr('not in this edition'))]));
      };
      if (n === '') verses.push(el('h3', {}, tr('The shorter ending of Mark')));
      verses.push(el('div', { class: 'verse' }, el('span', { class: 'num' }, n), el('div', { class: 'lines' }, line(wa, da, a), line(wb, db, b))));
    }

    const ignored = [tr('punctuation'), tr('capital letters'), tr('apparatus signs and brackets'),
      ...(cfg.marks ? [a.lang === 'he' ? tr('vowel points and accents') : tr('accents, breathings and iota subscripts')] : [])];
    out.replaceChildren(...[title,
      el('p', { class: 'muted' }, `${trn(same + differ, '{0} of {1} verses differ; {2} read the same.', '{0} of {1} verses differ; {2} read the same.', differ, same + differ, same)} ${tr('Ignored in comparing: {0}.', ignored.join(', '))} ${tr('Words that differ are marked below.')}`),
      ending ? el('p', { class: 'muted' }, tr('The shorter ending of Mark is compared on its own, after verse 20, wherever each edition prints it.')) : null,
      /[⸀-⸅⟦[]/.test(shown) ? legend() : null,
      ...verses,
      credits([a, b])].filter(Boolean));
  }
  const legend = () => el('details', { class: 'entry' }, el('summary', {}, tr('What the signs in the text mean')),
    el('dl', { class: 'cmp-signs' }, ...LEGEND.flatMap(([sign, meaning]) => [el('dt', {}, sign), el('dd', {}, tr(meaning))])),
    item('sblgnt-apparatus') ? el('p', { class: 'muted' }, ...trx('Other readings for the SBLGNT text: {0}.',
      el('button', { class: 'link', type: 'button', onclick: () => ctx.open('sblgnt-apparatus') }, tr('SBLGNT critical apparatus')))) : null);
  const credits = (list) => el('details', { class: 'credits' }, el('summary', {}, tr('Editions and licences')),
    ...list.map((e) => el('p', {}, el('strong', {}, `${e.name}. `),
      e.license_url ? external(e.license_url, e.license || tr('licence')) : e.license || tr('licence not recorded'),
      e.attribution ? el('span', { class: 'attr', ...textAttrs() }, e.attribution) : null)));
  buildBar();
  draw();
  return { refresh: draw, destroy() {} };
}

// The editorial signs of the transcriptions.
const SIGNS_MS = [
  [msg('α̣ (dot below)'), msg('a damaged letter')],
  ['[ ]', msg('letters that are lost and have been supplied')],
  ['⋯', msg('a gap whose text is unknown')],
  [msg('θ̅σ̅ (line above)'), msg('a shortened sacred name or a number, written with a line over it')],
  ['⟨ ⟩', msg('a correction: what each hand wrote')],
  ['¯', msg('a line at the end of a line of writing, standing for the letter nu')],
  ['\ufffd', msg('a letter that cannot be made out')],
];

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

  // The verse chosen in the reference, a link or a verse's menu, if it is in the chapter on screen.
  function chosen(p) {
    if (p.v) return p.v;
    const f = bus.last('focusVerse');
    return f && f.b === p.b && f.c === p.c ? f.v : null;
  }
  // Mark that verse's readings and bring them to the top of the panel.
  function mark(v) {
    let target = null;
    for (const row of out.querySelectorAll('.verse[data-v]')) {
      const on = +row.dataset.v === v;
      row.classList.toggle('at-verse', on);
      if (on) target = row;
    }
    // After the panel itself has been brought into view; on a phone it may still be growing.
    if (target) setTimeout(() => {
      if (!target.isConnected) return;
      if (host.scrollHeight > host.clientHeight + 1) host.scrollTop += target.getBoundingClientRect().top - host.getBoundingClientRect().top;
      else target.scrollIntoView({ block: 'nearest' });
    }, 350);
  }

  // Under the transcriptions: the name and date the timeline gives for each manuscript shown, where it has one.
  function named(data, verses) {
    const box = el('details', { class: 'entry sigla', hidden: true }, el('summary', {}, tr('Names and dates of these manuscripts')));
    getSigla().then((sigla) => {
      const here = [...new Set(verses.flatMap((k) => data[k].map(([siglum]) => siglum)))].filter((s) => sigla?.[s]);
      if (!here.length) return;
      const year = (y) => { const [n, bc] = eraYear(y); return bc ? tr('{0} BC', n) : tr('AD {0}', n); };
      box.append(el('dl', { class: 'cmp-signs' }, ...here.flatMap((s) => {
        const [name, y, end, source] = sigla[s];
        return [el('dt', {}, s), el('dd', {}, own(name), ` · ${end ? `${year(y)} – ${year(end)}` : year(y)}`, source ? el('span', { class: 'muted' }, ' · ', tr('Source:'), ' ', own(source)) : null)];
      })));
      box.hidden = false;
    });
    return box;
  }

  function figure(i) {
    return el('figure', {},
      el('a', { href: i.url, target: '_blank', rel: 'noopener noreferrer' }, el('img', { src: i.thumb || i.url, alt: i.label || it.name, loading: 'lazy', referrerpolicy: 'no-referrer' })),
      el('figcaption', {}, i.label || '', i.page ? [' · ', external(i.page, tr('at the holder'))] : ''));
  }

  // Where else in this manuscript there are pictures, as buttons that move the passage there.
  function index(imgs) {
    const byBook = new Map();
    for (const r of imgs.flatMap((i) => [].concat(i.ref || []))) {
      const [b, c] = r.split('.');
      if (!byBook.has(b)) byBook.set(b, new Set());
      byBook.get(b).add(+c);
    }
    return el('details', { class: 'entry' }, el('summary', {}, tr('Chapters pictured')),
      ...[...byBook].filter(([b]) => bookOf(b)).map(([b, cs]) => el('p', {}, el('strong', {}, `${bookName(b)} `),
        ...[...cs].sort((x, y) => x - y).map((c) => el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ b, c }) }, `${c} `)))));
  }

  // Transcribed manuscripts: under each verse of the chapter, what each one reads.
  function readings(data, p) {
    const verses = Object.keys(data).filter((k) => k.startsWith(`${p.c}.`));
    if (!verses.length) return [el('p', { class: 'muted' }, tr('No manuscript transcribed here has {0} {1}.', bookName(p.b), p.c))];
    return [
      el('details', { class: 'entry' }, el('summary', {}, tr('What the signs mean')),
        el('dl', { class: 'cmp-signs' }, ...SIGNS_MS.flatMap(([sign, meaning]) => [el('dt', {}, tr(sign)), el('dd', {}, tr(meaning))]))),
      named(data, verses),
      ...verses.map((k) => el('div', { class: 'verse', dataset: { v: k.split('.')[1] } }, el('span', { class: 'num' }, k.split('.')[1]),
        el('div', { class: 'lines' }, ...data[k].map(([siglum, text]) => el('p', { class: 'line', lang: 'grc', dir: textDir(false) }, el('span', { class: 'tag' }, siglum), text))))),
    ];
  }

  async function draw() {
    const my = ++seq;
    const p = ctx.passage();
    const chapter = `${p.b}.${p.c}`;
    const imgs = it.features?.images ? await getImages(it.id) : [];
    const read = it.features?.readings ? await getReadings(it.id, p.b, p.c).catch(() => null) : undefined;
    if (my !== seq) return;
    if (shown === chapter) { mark(chosen(p)); return; }
    shown = chapter;
    const on = (refs) => [].concat(refs || []).some((r) => r === chapter || r.startsWith(`${chapter}.`));
    const here = imgs.filter((i) => !i.ref || on(i.ref));
    const near = imgs.filter((i) => on(i.near));
    const links = (it.links || []).filter((l) => l.books.includes(p.b));
    const other = (it.links || []).filter((l) => !l.books.includes(p.b));
    const linkList = (ls) => el('ul', { class: 'plist' }, ...ls.map((l) => el('li', {}, external(l.url, l.name), l.note ? el('span', { class: 'muted' }, ` ${l.note}`) : '')));
    out.replaceChildren(...[
      el('h2', {}, it.name),
      it.description ? el('p', textAttrs(), it.description) : null,
      imgs.length ? el('h3', {}, `${bookName(p.b)} ${p.c}`) : null,
      here.length ? el('div', { class: 'gallery' }, ...here.map(figure)) : null,
      near.length ? el('p', { class: 'muted' }, tr('Neighbouring pages, in case the estimate is out:')) : null,
      near.length ? el('div', { class: 'gallery' }, ...near.map(figure)) : null,
      imgs.length && !here.length && !near.length ? el('p', { class: 'muted' }, tr('No page of this manuscript is pictured for this chapter.')) : null,
      imgs.length ? index(imgs) : null,
      read === null ? el('p', { class: 'note' }, tr('The transcriptions could not be loaded.')) : null,
      ...(read ? readings(read, p) : []),
      links.length ? linkList(links) : null,
      it.links && !links.length ? el('p', { class: 'muted' }, tr('Nothing listed here contains {0}.', bookName(p.b))) : null,
      it.links && other.length ? el('details', { class: 'entry' }, el('summary', {}, tr('Other books')), linkList(other)) : null,
      el('p', { class: 'muted', ...textAttrs() }, it.attribution || it.license || '', it.license_url ? [' ', external(it.license_url, tr('Licence'))] : '',
        it.source_url ? [' · ', external(it.source_url, tr('Source'))] : ''),
    ].filter(Boolean));
    host.scrollTop = 0;
    mark(chosen(p));
  }
  draw();
  const un = bus.on('focusVerse', (r) => {
    const p = ctx.passage();
    if (ctx.pane.linked && r.b === p.b && r.c === p.c) mark(r.v);
  });
  return { refresh: draw, destroy: un };
}

export default { mount: (ctx) => (ctx.item.id === 'collate' ? collate(ctx) : card(ctx)) };
