// Background texts (Josephus, the Apostolic Fathers): not Scripture, so they have their own reader and always say so.
// Files, all gzipped (scripts/build.py build_background):
//   index.json.gz                 { works: [{ id, title, warning?, langs: { en: { url, books: [[n, label]] } } }] }
//   <work>.<lang>.<book>.json.gz  { front, nodes }   the node kinds are listed in scripts/import_background.py
import { creditNodes } from '../core/credit.js';
import * as bus from '../core/bus.js';
import { el } from '../core/dom.js';
import { refButton } from './markup.js';
import { getBackground } from '../core/data.js';
import { tr, msgs, textAttrs, textPart, textDir } from '../core/i18n.js';

const LANGS = msgs({ en: 'English', grc: 'Greek' });
const MARKS = [['“', '”'], ['‘', '’']];
const chapterName = (unit, n) => (/^pr/.test(n) ? 'Preface' : `${unit === 'v' ? 'Section' : 'Chapter'} ${n}`);

// Which divisions can be jumped to: chapters; a work without any (Josephus: Life, Against Apion) has Whiston's sections.
export function hasChapters(nodes) {
  return nodes.some((n) => Array.isArray(n) && ((n[0] === 's' && n[1] === 'chapter') || (n[0] === 'm' && n[1] === 'c')
    || (n[0] !== 'm' && Array.isArray(n.at(-1)) && hasChapters(n.at(-1)))));
}

// nodes -> DOM. `state` carries the chapter list and where we are.
export function render(nodes, state, depth = 0) {
  return nodes.map((n) => {
    if (typeof n === 'string') return n;
    const [kind] = n;
    const kids = (d = depth) => render(n.at(-1), state, d);
    const anchor = (unit, num) => {
      const key = String(state.chapters.length);
      state.chapters.push([key, chapterName(unit, num)]);
      return key;
    };
    if (kind === 's') {
      const [, type, num] = n;
      if (type === 'chapter') {
        const key = anchor('c', num);
        state.chapter = num;
        return el('section', { dataset: { ch: key } }, el('h4', {}, chapterName('c', num)), ...kids());
      }
      const div = el('div', { class: 'bgsec' }, ...kids());
      const label = el('span', { class: 'nat', title: tr('Section number') }, `§${num}`);
      const p = div.querySelector('p');
      if (p) p.prepend(label); else div.prepend(label);
      return div;
    }
    if (kind === 'm') {
      const [, unit, num] = n;
      if (unit === 'c') {
        state.chapter = num;
        return el('h4', { dataset: { ch: anchor('c', num) } }, chapterName('c', num));
      }
      const jump = state.byChapter ? null : anchor('v', num);
      return el('span', { class: 'nat', title: tr('Whiston’s chapter and section'), dataset: jump == null ? {} : { ch: jump } },
        state.byChapter && state.chapter ? `[${state.chapter}.${num}]` : `[${num}]`);
    }
    if (kind === 't') { // a division of the printed work: it can be jumped to, and prints nothing
      const key = String(state.chapters.length);
      state.chapters.push([key, n[1]]);
      return el('span', { dataset: { ch: key } });
    }
    if (kind === 'table') return el('div', { class: 'scrollx' }, el('table', {}, el('tbody', {}, ...kids())));
    if (kind === 'tr') return el('tr', {}, ...kids());
    if (kind === 'td') return el('td', {}, ...kids());
    if (kind === 'h') return el('h3', {}, ...kids());
    if (kind === 'p') return el('p', {}, ...kids());
    if (kind === 'q') {
      const [open, close] = MARKS[depth % 2];
      return el('span', {}, n[1] ? open : '', ...kids(depth + 1), n[2] ? close : '');
    }
    if (kind === 'note') {
      const body = el('span', { class: 'bgnote', hidden: true }, ' (', ...render(n[2], state, 0), ') ');
      return el('span', {}, el('button', { class: 'bgmark', type: 'button', 'aria-label': tr('Note'), title: tr('Show or hide the note'), 'aria-expanded': false,
        onclick: (e) => { body.hidden = !body.hidden; e.currentTarget.setAttribute('aria-expanded', String(!body.hidden)); } }, '†'), body);
    }
    if (kind === 'del') return el('span', { class: 'bgdel', title: tr('Marked by the editor as not original') }, '[', ...kids(), ']');
    if (kind === 'r') return state.goto ? refButton(state, n[1], ...kids()) : el('span', {}, ...kids()); // a Scripture reference
    if (kind === 'i') return el('em', {}, ...kids());
    if (kind === 'b') return el('b', {}, ...kids()); // thick type that means something (Charles's emended words)
    if (kind === 'sup') return el('sup', {}, ...kids());
    if (kind === 'gap') return n[1];
    if (kind === 'br') return el('br');
    if (kind === 'list') return el('ul', {}, ...kids());
    if (kind === 'item') return el('li', {}, ...kids());
    if (kind === 'l') return el('div', {}, ...kids());
    if (kind === 'block') return el('blockquote', {}, ...kids());
    return el('span', {}, ...kids());
  });
}

export default {
  mount(ctx) {
    const { host, bar, item: it, pane } = ctx;
    const at = { w: null, l: 'en', b: 0, ...(pane.cfg?.at || {}) };
    let index = null;
    let chapters = [];
    let seq = 0;

    const select = (label, onchange) => el('select', { class: 'mini', 'aria-label': label, onchange: (e) => onchange(e.target.value) });
    const work = select(tr('Work'), (v) => { at.w = v; at.b = 0; load(); });
    const lang = select(tr('Language'), (v) => { at.l = v; load(); });
    const book = select(tr('Book'), (v) => { at.b = +v; load(); });
    const chap = select(tr('Chapter'), (v) => host.querySelector(`[data-ch="${CSS.escape(v)}"]`)?.scrollIntoView({ block: 'start' }));
    const prev = el('button', { class: 'btn', type: 'button', onclick: () => step(-1) }, tr('‹ Previous'));
    const next = el('button', { class: 'btn', type: 'button', onclick: () => step(1) }, tr('Next ›'));
    bar.append(el('div', { class: 'searchbar' }, work, lang, book, chap, prev, next));
    const out = el('div', { class: 'ws bg' });
    host.append(out);

    const current = () => index.works.find((w) => w.id === at.w) || index.works[0];
    const fill = (sel, pairs, value) => {
      sel.replaceChildren(...pairs.map(([v, t]) => el('option', { value: v }, t)));
      sel.value = String(value);
      sel.hidden = pairs.length < 2;
    };
    // Previous and next go through the books of a work, then on to the next work.
    function place(by) {
      const w = current();
      const n = w.langs[at.l].books.length;
      if (at.b + by >= 0 && at.b + by < n) return { w: w.id, b: at.b + by };
      const other = index.works[index.works.indexOf(w) + by];
      return other ? { w: other.id, b: by > 0 ? 0 : (other.langs[at.l] || other.langs.en).books.length - 1 } : null;
    }
    function step(by) {
      const p = index && place(by);
      if (p) { Object.assign(at, p); load(); }
    }

    // `division`: the name of a division (a 't' node) to go to once the book is there.
    async function load(division) {
      const my = ++seq;
      out.replaceChildren(el('p', { class: 'muted' }, tr('Loading…')));
      try {
        index = index || await getBackground(it.id, 'index');
        const w = current();
        at.w = w.id;
        if (!w.langs[at.l]) at.l = Object.keys(w.langs)[0];
        const side = w.langs[at.l];
        at.b = Math.min(Math.max(at.b, 0), side.books.length - 1);
        const data = await getBackground(it.id, `${w.id}.${at.l}.${at.b}`);
        if (my !== seq) return;
        const nodes = [...data.front, ...data.nodes];
        const state = { chapters: [], chapter: '', byChapter: hasChapters(nodes), goto: (r) => ctx.goto(r) };
        const text = el('div', { lang: at.l, dir: textDir(false), class: 'bgtext' }, ...render(nodes, state));
        chapters = state.chapters;
        fill(work, index.works.map((x) => [x.id, x.title]), w.id);
        fill(lang, Object.keys(w.langs).map((l) => [l, tr(LANGS[l] || l)]), at.l);
        fill(book, side.books.map(([, label], i) => [i, label || w.title]), at.b);
        fill(chap, chapters, chapters[0]?.[0] ?? '');
        prev.disabled = !place(-1);
        next.disabled = !place(1);
        const label = side.books[at.b][1];
        out.replaceChildren(
          el('p', { class: 'basis', role: 'note' }, el('strong', textAttrs(), it.caveat || ''), w.warning ? textPart(` ${w.warning}`) : '',
            text.querySelector('.bgdel') ? tr(' Words in [square brackets] are marked by the editor as not original.') : ''),
          el('h2', textAttrs(at.l), label ? `${w.title}: ${label}` : w.title),
          text,
          el('p', { class: 'muted', ...textAttrs() }, ...creditNodes(it, `${it.attribution || ''} Licence: ${it.license}. `), ' · ', el('a', { href: side.url, target: '_blank', rel: 'noopener' }, tr('Source file'))));
        host.scrollTop = 0;
        const go = division && chapters.find(([, label]) => label === division);
        if (go) { chap.value = go[0]; host.querySelector(`[data-ch="${go[0]}"]`)?.scrollIntoView({ block: 'start' }); }
        pane.cfg = { ...pane.cfg, at: { ...at } };
        ctx.save();
      } catch {
        if (my === seq) out.replaceChildren(el('p', { class: 'muted' }, tr('This text could not be loaded. Check your connection and try again.')));
      }
    }
    // Another panel (the timeline) opens a book of a work, and a division of it: { item, w, b, c }.
    // It may have been asked for before this panel existed.
    const wanted = (t) => { if (!t || t.done || t.item !== it.id) return false; t.done = true; Object.assign(at, { w: t.w, l: 'en', b: t.b }); load(t.c); return true; };
    const un = bus.on('background:open', wanted);
    if (!wanted(bus.last('background:open'))) load();
    return { refresh() {}, destroy: () => { seq++; un(); } };
  },
};
