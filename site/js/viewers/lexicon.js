// A fuller lexicon (Brown-Driver-Briggs, Abbott-Smith, Dodson) as its own resource: find an entry by its Hebrew or Greek
// headword or its Strong's number. The headwords are the first line of each entry (scripts/build.py, build_lexica).
import { creditNodes } from '../core/credit.js';
import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { getLexica, getLexicaIndex, parseStrongs } from '../core/data.js';
import { isRtl } from '../core/lang.js';
import { rich } from './markup.js';
import { tr, textAttrs } from '../core/i18n.js';

// Matching ignores accents, breathings, vowel points and case.
const fold = (s) => String(s).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const PAGE = 100;
// "X12" is only our key for an article that has no Strong's number: it is not shown.
const strongsNumber = (sid) => (sid.startsWith('X') ? '' : sid);

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    const dir = isRtl(item.lang, item.script) ? 'rtl' : 'ltr';
    const L = item.lang === 'he' ? 'H' : 'G';
    let index = []; // [[number, headword]]
    let shown = 0;
    let seq = 0;
    const entry = el('div', { class: 'ws' });
    const list = el('ul', { class: 'plist' });
    const more = el('button', { class: 'btn', type: 'button', hidden: true, onclick: () => fill() }, tr('Show more'));
    const input = el('input', { type: 'search', placeholder: tr('Headword or {0}-number', L), 'aria-label': tr('Search this lexicon'), autocomplete: 'off', oninput: () => draw() });
    let found = [];

    async function show(sid) {
      const my = ++seq;
      let text = null;
      try { text = await getLexica(item.id, sid); } catch { if (my === seq) entry.replaceChildren(el('p', { class: 'muted' }, tr('{0} could not be loaded.', item.name))); return; }
      if (my !== seq) return;
      entry.replaceChildren(text
        ? el('article', { class: 'entry' }, strongsNumber(sid) ? el('p', { class: 'sn' }, sid) : '', ...text.split('\n').map((t, i) => el(i ? 'p' : 'h3', i ? textAttrs() : { lang: item.lang, dir }, ...rich(ctx, t))),
          el('p', { class: 'muted', ...textAttrs() }, ...creditNodes(item, [item.attribution, item.license, item.description].filter(Boolean).join(' · '))))
        : el('p', { class: 'muted' }, tr('No entry for {0}.', sid)));
      host.scrollTop = 0;
    }
    function fill() {
      const next = found.slice(shown, shown + PAGE);
      shown += next.length;
      list.append(...next.map(([sid, head]) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => show(sid) },
        el('span', { class: 'orig', lang: item.lang, dir }, head), ' ', el('span', { class: 'sn' }, strongsNumber(sid))))));
      more.hidden = shown >= found.length;
    }
    function draw() {
      const q = input.value.trim();
      const s = parseStrongs(q);
      found = !q ? index : s ? index.filter(([sid]) => sid === s.id) : index.filter(([, head]) => fold(head).includes(fold(q)));
      shown = 0;
      list.replaceChildren();
      fill();
      if (!found.length && index.length) list.append(el('li', { class: 'muted' }, tr('No entry found.')));
    }
    bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); if (found.length) show(found[0][0]); } },
      input, el('button', { class: 'btn', type: 'submit' }, tr('Open'))));
    host.append(entry, list, more);
    getLexicaIndex(item.id).then((rows) => { index = rows; draw(); }, () => entry.replaceChildren(el('p', { class: 'muted' }, tr('{0} could not be loaded.', item.name))));
    // A tapped Hebrew or Greek word with a Strong's number opens its entry here.
    const un = bus.on('word', (w) => { const sid = w.strongs?.find((x) => x[0] === L); if (sid) show(sid); });
    const prev = bus.last('word');
    const sid = prev?.strongs?.find((x) => x[0] === L);
    if (sid) show(sid);
    return { refresh() {}, destroy: un };
  },
};
