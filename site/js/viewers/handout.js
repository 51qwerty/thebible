// Sermons and handouts: passages from any chapter and text, with headings and comments, to print or export.
// The handout stores only references; the wording is read from the text files each time.
import { creditText } from '../core/credit.js';
import { el, copy, toast } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { item, itemsOf, isText, getChapter } from '../core/data.js';
import { fmtRef, parseRef } from '../core/refs.js';
import { load } from '../core/state.js';
import { store, download, today } from '../core/store.js';
import { plain } from '../core/text.js';
import { htmlLang, isRtl } from '../core/lang.js';
import { alwaysLinked } from './own.js';
import { printOnly } from './print.js';
import { tr, textDir, uiLang } from '../core/i18n.js';

const entryName = (x) => fmtRef({ b: x.b, c: x.c, v: x.from, ve: x.from && x.to > x.from ? x.to : undefined });

// The handout as blocks ready to write out. A passage that cannot be read is marked `failed`, never left blank.
export async function compose(handout) {
  const used = new Map();
  const quoted = new Set((handout.items || []).filter((x) => x.k === 'q' && x.credit).map((x) => x.credit));
  const blocks = await Promise.all((handout.items || []).map(async (x) => {
    if (x.k === 'q') return { k: 'q', s: x.s, from: x.from, lang: x.lang };
    if (x.k !== 'p') return { k: x.k, s: x.s };
    const it = item(x.t);
    let rows = null;
    if (isText(it)) { try { rows = await getChapter(x.t, x.b, x.c); } catch { rows = null; } }
    const verses = [];
    for (let v = x.from || 1; rows && v <= Math.min(x.to || (x.from ? x.from : rows.length), rows.length); v++) if (rows[v - 1] != null) verses.push([v, plain(rows[v - 1])]);
    if (!verses.length) return { k: 'p', ref: entryName(x), short: it?.short || x.t, failed: true };
    used.set(it.id, it);
    const s = verses.length > 1 ? verses.map(([v, t]) => `${v} ${t}`).join(' ') : verses[0][1];
    return { k: 'p', ref: entryName(x), short: it.short, s, lang: htmlLang(it), dir: textDir(isRtl(it.lang, it.script)) };
  }));
  const credits = [...used.values()].map((it) => [`${it.short}: ${it.name}.`, it.license ? `${it.license}.` : tr('License not recorded.'), it.attribution, it.source_url, creditText(it)].filter(Boolean).join(' '));
  return { title: handout.title || tr('Untitled handout'), blocks, credits, quoted: [...quoted], failed: blocks.filter((b) => b.failed).map((b) => `${b.ref} (${b.short})`) };
}

export function asText({ title, blocks, credits, quoted = [] }) {
  const body = blocks.map((b) => {
    if (b.k === 'h') return b.s.toUpperCase();
    if (b.k === 'c') return b.s;
    if (b.k === 'q') return `${b.from}\n${b.s}`;
    return `${b.ref} (${b.short})\n${b.failed ? tr('[text not available]') : b.s}`;
  });
  return `${[title, ...body, ...(credits.length ? [[tr('Bible texts:'), ...credits].join('\n')] : []), ...(quoted.length ? [[tr('Quoted works:'), ...quoted].join('\n')] : [])].filter(Boolean).join('\n\n')}\n`;
}

// Built as elements, so that nothing typed or read can turn into markup.
export function sheet({ title, blocks, credits, quoted = [] }) {
  return el('article', { class: 'sheet' },
    el('h1', {}, title),
    ...blocks.map((b) => {
      if (b.k === 'h') return el('h2', {}, b.s);
      if (b.k === 'c') return el('p', { class: 'comment', style: 'white-space: pre-wrap' }, b.s);
      if (b.k === 'q') return el('blockquote', {}, el('p', {}, el('strong', {}, b.from)), el('p', { lang: b.lang, dir: 'auto', style: 'white-space: pre-wrap' }, b.s));
      return el('blockquote', {}, el('p', {}, el('strong', {}, `${b.ref} (${b.short})`)),
        el('p', { lang: b.lang || null, dir: b.dir, translate: b.failed ? null : 'no' }, b.failed ? tr('[text not available]') : b.s));
    }),
    credits.length ? el('footer', {}, el('p', {}, el('strong', {}, tr('Bible texts'))), ...credits.map((c) => el('p', {}, c))) : null,
    quoted.length ? el('footer', {}, el('p', {}, el('strong', {}, tr('Quoted works'))), ...quoted.map((c) => el('p', {}, c))) : null);
}
export const asWord = (node) => `<html><head><meta charset="utf-8"></head><body>${node.outerHTML}</body></html>`;

const fileName = (title, ext) => `${title.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'handout'}-${today()}.${ext}`;

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const out = el('div', { class: 'ws handout' });
    const paper = el('div', { class: 'paper' }); // shown only on paper
    host.append(out, paper);
    alwaysLinked(ctx);
    let message = null;
    let textId = null;
    let typed = '';
    let seq = 0;
    let ready = null; // the handout as last read, so that copying can happen at once, as some browsers require

    const texts = () => itemsOf('bible', 'translation', 'original');
    const onScreen = () => load().panes.flatMap((p) => p.cfg?.layers || [p.item]).find((id) => isText(item(id)));
    const current = () => { const id = store.currentHandout(); return id ? [id, store.handouts()[id]] : [null, null]; };

    async function preview() {
      const my = ++seq;
      ready = null;
      const [, h] = current();
      const doc = h && await compose(h);
      if (my !== seq) return;
      ready = doc && !doc.failed.length ? doc : null;
      paper.replaceChildren(...(doc ? [sheet(doc)] : []));
    }
    // Change the current handout; `redraw` is not wanted while its text is being typed.
    function change(fn, redraw = true) {
      const [id, h] = current();
      if (!h) return;
      const next = { ...h, items: [...(h.items || [])] };
      fn(next);
      store.saveHandout(id, next);
      message = null;
      if (redraw) draw(); else preview();
    }

    function entry(x, i, count, words) {
      const move = (by) => change((h) => { const [m] = h.items.splice(i, 1); h.items.splice(i + by, 0, m); });
      const what = x.k === 'p' ? entryName(x) : x.k === 'q' ? tr('quotation##part of a handout, inside a sentence') : x.k === 'h' ? tr('heading##part of a handout, inside a sentence') : tr('comment##part of a handout, inside a sentence');
      const btn = (label, aria, fn, disabled) => el('button', { class: 'btn', type: 'button', 'aria-label': aria, disabled, onclick: fn }, label);
      const body = x.k === 'p' ? [el('p', {}, el('strong', {}, entryName(x)), ' ', el('span', { class: 'tag' }, item(x.t)?.short || x.t)), words]
        : x.k === 'q' ? [el('p', {}, el('strong', {}, x.from)), el('p', { class: 'rt', lang: x.lang, dir: 'auto', style: 'white-space: pre-wrap' }, x.s)]
        : x.k === 'h' ? [el('input', { type: 'text', 'aria-label': tr('Heading'), placeholder: tr('Heading'), value: x.s || null, oninput: (e) => change((h) => { h.items[i] = { k: 'h', s: e.target.value }; }, false) })]
          : [el('textarea', { rows: 3, 'aria-label': tr('Comment'), placeholder: tr('Comment'), oninput: (e) => change((h) => { h.items[i] = { k: 'c', s: e.target.value }; }, false) }, x.s || '')];
      return el('li', {}, ...body, el('div', { class: 'row' },
        btn('↑', tr('Move {0} up', what), () => move(-1), i === 0),
        btn('↓', tr('Move {0} down', what), () => move(1), i === count - 1),
        btn(tr('Remove'), tr('Remove {0}', what), () => {
          const written = store.handouts()[store.currentHandout()]?.items[i]?.s;
          if (!written || window.confirm(`${tr('Remove this {0}?', what)}\n\n${written.slice(0, 200)}`)) change((h) => h.items.splice(i, 1));
        })));
    }

    function addPassage() {
      const value = typed.trim();
      const r = parseRef(value);
      if (!r) { message = tr('Could not find “{0}”. Try a form like John 3:16-18.', value); return draw(); }
      if (/[:.]\s*\d+\s*[-–]\s*\d+\s*[:.]/.test(value)) { message = tr('A passage here stays within one chapter. Add each chapter’s verses separately.'); return draw(); }
      const t = textId || onScreen() || texts()[0]?.id;
      typed = '';
      change((h) => h.items.push({ k: 'p', b: r.b, c: r.c, from: r.v, to: r.ve || r.v, t }));
      out.querySelector('.addref')?.focus({ preventScroll: true });
    }

    async function exportAs(kind) {
      const [, h] = current();
      if (!h) return;
      const doc = ready || await compose(h);
      if (doc.failed.length) { message = tr('Not exported: the text could not be loaded for {0}. Check your connection, or remove it.', doc.failed.join(', ')); return draw(); }
      if (kind === 'copy') copy(asText(doc), tr('Copied the handout'));
      else if (kind === 'txt') download(fileName(doc.title, 'txt'), asText(doc), 'text/plain;charset=utf-8');
      else if (kind === 'doc') download(fileName(doc.title, 'doc'), asWord(sheet(doc)), 'application/msword');
      else {
        paper.replaceChildren(sheet(doc));
        printOnly(host.closest('.pane'));
      }
    }

    function draw() {
      const top = host.scrollTop;
      const all = store.handouts();
      const [id, h] = current();
      const button = (label, fn, cls = '') => el('button', { class: `btn ${cls}`, type: 'button', onclick: fn }, label);
      const start = button(tr('New handout'), () => { store.newHandout(); message = null; draw(); out.querySelector('.htitle')?.focus(); });
      if (!h) {
        out.replaceChildren(el('p', {}, tr('Gather verses from any chapter and translation, add headings and comments, then print or export.')),
          el('div', { class: 'row' }, start),
          el('p', { class: 'muted' }, tr('You can also choose a verse number, then “Select verses”, then “Add to handout”.')));
        paper.replaceChildren();
        return;
      }
      const items = h.items || [];
      // Each passage's wording is filled in once read; the order of the list does not wait for it.
      const words = items.map((x) => (x.k === 'p' ? el('p', { class: 'rt' }, tr('Loading…')) : null));
      compose(h).then((doc) => doc.blocks.forEach((b, i) => {
        if (b.k !== 'p' || !words[i]) return;
        words[i].setAttribute('lang', b.failed ? uiLang() : b.lang || 'en');
        if (!b.failed) words[i].setAttribute('translate', 'no');
        if (b.dir && !b.failed) words[i].setAttribute('dir', b.dir);
        words[i].replaceChildren(b.failed ? tr('This text is not available for these verses.') : b.s);
      }));
      const textSelect = el('select', { 'aria-label': tr('Translation for the passage'), onchange: (e) => { textId = e.target.value; } },
        ...texts().map((t) => el('option', { value: t.id, selected: t.id === (textId || onScreen()) }, t.short || t.name)));
      out.replaceChildren(
        el('div', { class: 'row' },
          el('select', { 'aria-label': tr('Handout'), onchange: (e) => { store.chooseHandout(e.target.value); message = null; draw(); } },
            ...Object.entries(all).map(([k, v]) => el('option', { value: k, selected: k === id }, v.title || tr('Untitled handout')))),
          start,
          button(tr('Delete'), () => {
            if (!window.confirm(tr('Delete the handout “{0}”? It cannot be undone.', h.title || tr('Untitled handout')))) return;
            store.saveHandout(id, null);
            message = null;
            draw();
          }, 'danger')),
        el('input', { type: 'text', class: 'htitle', 'aria-label': tr('Title'), placeholder: tr('Title'), value: h.title || null, oninput: (e) => change((x) => { x.title = e.target.value; }, false) }),
        items.length ? el('ol', { class: 'hitems' }, ...items.map((x, i) => entry(x, i, items.length, words[i]))) : el('p', { class: 'muted' }, tr('Nothing added yet.')),
        el('form', { class: 'row', onsubmit: (e) => { e.preventDefault(); addPassage(); } },
          el('input', { type: 'text', class: 'addref', 'aria-label': tr('Passage to add'), placeholder: tr('e.g. John 3:16-18'), list: 'booklist', value: typed || null, oninput: (e) => { typed = e.target.value; } }),
          textSelect, el('button', { class: 'btn', type: 'submit' }, tr('Add passage'))),
        el('div', { class: 'row' },
          button(tr('Add heading'), () => { change((x) => x.items.push({ k: 'h', s: '' })); [...out.querySelectorAll('input')].filter((i) => i.placeholder === tr('Heading')).at(-1)?.focus(); }),
          button(tr('Add comment'), () => { change((x) => x.items.push({ k: 'c', s: '' })); [...out.querySelectorAll('textarea')].at(-1)?.focus(); })),
        message ? el('p', { class: 'note', role: 'status' }, message) : '',
        el('div', { class: 'row' }, button(tr('Print or save as PDF'), () => exportAs('print')), button(tr('Copy text'), () => exportAs('copy')),
          button(tr('Download text'), () => exportAs('txt')), button(tr('Download for Word'), () => exportAs('doc'))),
        el('p', { class: 'muted' }, tr('Your notes are never added to a handout. The translations used are credited at the end.')));
      host.scrollTop = top;
      preview();
    }

    bar.append(el('p', { class: 'muted' }, tr('Sermon outlines and handouts, kept in this browser.')));
    draw();
    const onStorage = () => { if (!['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName)) draw(); };
    window.addEventListener('storage', onStorage);
    const off = bus.on('handout', () => { message = null; draw(); });
    return { destroy() { seq++; off(); window.removeEventListener('storage', onStorage); } };
  },
};
