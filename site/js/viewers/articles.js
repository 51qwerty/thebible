// A work made of whole articles (ISBE, the UBS dictionaries and handbooks; scripts/articles.py): search its headwords,
// read an article, follow its links. In a Hebrew or Greek dictionary a tapped word with a Strong's number is looked up.
import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { getArticle, getArticleIndex, parseStrongs } from '../core/data.js';
import { baseLang, isRtl } from '../core/lang.js';
import { rich } from './markup.js';
import { tr } from '../core/i18n.js';

// Matching ignores accents, breathings, vowel points and case.
const fold = (s) => String(s).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const PAGE = 100;

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    const L = { he: 'H', grc: 'G' }[baseLang(item.lang)]; // the Strong's letter of an original-language dictionary
    const head = { lang: item.lang, dir: isRtl(item.lang, item.script) ? 'rtl' : 'ltr' };
    const body = { lang: item.gloss_lang || item.lang, dir: (item.gloss_lang ? isRtl(item.gloss_lang) : isRtl(item.lang, item.script)) ? 'rtl' : 'ltr' };
    let rows = []; // [[headword, file, Strong's numbers, gloss]]
    let keys = []; // the folded headword and gloss of each, to search
    let found = [];
    let shown = 0;
    let seq = 0;
    const entry = el('div', { class: 'ws' });
    const list = el('ul', { class: 'plist' });
    const more = el('button', { class: 'btn', type: 'button', hidden: true, onclick: () => fill() }, tr('Show more'));
    const input = el('input', { type: 'search', placeholder: L ? tr('Headword, meaning or {0}-number', L) : tr('Search the headings'), 'aria-label': tr('Search this work'), autocomplete: 'off', oninput: () => draw() });
    const note = (text) => el('p', { class: 'muted' }, text);
    const failed = () => entry.replaceChildren(note(tr('{0} could not be loaded.', item.name)));

    const link = (label, n) => el('button', { class: 'link', type: 'button', onclick: () => show(n) }, label);
    // {>headword|label} is another article; the rest of the marks are those of markup.js.
    const line = (text) => text.split(/\{>([^{}|]+\|[^{}]*)\}/).flatMap((s, i) => {
      if (i % 2 === 0) return rich(ctx, s);
      const [to, label] = s.split('|');
      const n = rows.findIndex((r) => r[0] === to);
      return n < 0 ? label : link(label, n);
    });
    function block(t) {
      if (t.startsWith('## ')) return el('h4', {}, ...line(t.slice(3)));
      if (!t.startsWith('§')) return el('p', {}, ...line(t));
      // A long list of references is made only when it is opened.
      const [label, refs] = t.slice(1).split('\t');
      const d = el('details', {}, el('summary', {}, label));
      d.addEventListener('toggle', () => { if (d.open && d.childElementCount === 1) d.append(el('p', {}, ...line(refs))); });
      return d;
    }

    async function show(n) {
      const my = ++seq;
      const [title, file, numbers, gloss] = rows[n];
      let text = null;
      try { text = await getArticle(item.id, file, n); } catch { if (my === seq) failed(); return; }
      if (my !== seq) return;
      entry.replaceChildren(el('article', { class: 'entry' },
        el('h3', head, title), numbers || gloss ? el('p', { class: 'sn' }, [gloss, numbers].filter(Boolean).join(' · ')) : null,
        el('div', body, ...String(text ?? '').split('\n').map(block)),
        note([item.attribution, item.license].filter(Boolean).join(' · '))));
      host.scrollTop = 0;
    }
    function fill() {
      const next = found.slice(shown, shown + PAGE);
      shown += next.length;
      list.append(...next.map((n) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => show(n) },
        el('span', head, rows[n][0]), rows[n][3] ? el('span', { class: 'muted' }, ` ${rows[n][3]}`) : null))));
      more.hidden = shown >= found.length;
    }
    function draw() {
      const q = input.value.trim();
      const s = L && parseStrongs(q);
      const f = fold(q);
      const all = rows.map((_, n) => n);
      if (!q) found = all;
      else if (s) found = all.filter((n) => rows[n][2].split(' ').includes(s.id));
      else found = [...all.filter((n) => keys[n][0].startsWith(f)), ...all.filter((n) => !keys[n][0].startsWith(f) && (keys[n][0].includes(f) || keys[n][1].includes(f)))];
      shown = 0;
      list.replaceChildren();
      fill();
      if (!found.length && rows.length) list.append(el('li', { class: 'muted' }, tr('No article found.')));
    }
    // A tapped Hebrew or Greek word opens its article: the first one filed under its Strong's number; the rest are listed.
    function lookup(w) {
      const sid = L && w?.strongs?.find((x) => x[0] === L);
      if (!sid || !rows.length) return;
      input.value = sid;
      draw();
      if (found.length) show(found[0]);
      else entry.replaceChildren(note(tr('No article for {0}.', sid)));
    }

    bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); if (found.length) show(found[0]); } },
      input, el('button', { class: 'btn', type: 'submit' }, tr('Open'))));
    if (item.caveat) host.append(el('p', { class: 'basis' }, item.caveat));
    host.append(entry, list, more);
    // Another panel asks for an article by its headword: at once, or when the list has arrived.
    function asked(t) {
      if (t?.item !== item.id || t.done || !rows.length) return false;
      t.done = true;
      const n = rows.findIndex((r) => r[0] === t.head);
      if (n >= 0) show(n);
      return n >= 0;
    }
    getArticleIndex(item.id).then((index) => {
      rows = index;
      keys = rows.map((r) => [fold(r[0]), fold(r[3])]);
      draw();
      if (!asked(bus.last('article:open'))) lookup(bus.last('word'));
    }, failed);
    const offs = [bus.on('word', lookup), bus.on('article:open', asked)];
    return { refresh() {}, destroy() { offs.forEach((off) => off()); } };
  },
};
