import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { itemsOf, getXrefs, getIncoming, getCitedBy, getParallels } from '../core/data.js';
import { parseRef, parseOsis, fmtRef } from '../core/refs.js';
import { parallelsFor } from '../core/parallels.js';
import { refList } from '../ui/reflist.js';
import { defaultText } from '../ui/versions.js';
import { mineFirst } from '../core/lang.js';
import { tr, trn } from '../core/i18n.js';

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const trail = [];
    let focus = null;
    let layer = defaultText(itemsOf('bible', 'translation'))?.id;
    const input = el('input', { type: 'search', placeholder: tr('Verse, e.g. John 3:16'), 'aria-label': tr('Verse to find cross references for') });
    const pick = el('select', { class: 'mini', 'aria-label': tr('Show verses from'), onchange: (e) => { layer = e.target.value; host.querySelectorAll('.reflist').forEach((r) => r.refresh()); } },
      ...mineFirst(itemsOf('bible', 'translation')).map((i) => el('option', { value: i.id }, i.short)));
    const back = el('button', { class: 'btn', type: 'button', disabled: true, onclick: () => { focus = trail.pop(); draw(); } }, tr('Back'));
    bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); const r = parseRef(input.value); if (r?.v) setFocus(r); } }, input, el('button', { class: 'btn', type: 'submit' }, tr('Show')), pick, back));
    const out = el('div', { class: 'ws' });
    host.append(out);

    function setFocus(r, push = true) {
      if (push && focus) trail.push(focus);
      focus = { b: r.b, c: r.c, v: r.v || 1 };
      draw();
    }
    async function draw() {
      back.disabled = !trail.length;
      if (!focus) { out.replaceChildren(el('p', { class: 'muted' }, tr('Choose a verse number in a Bible pane, or type a verse above, to see where else it is echoed or explained.'))); return; }
      input.value = fmtRef(focus);
      const sets = itemsOf('crossrefs');
      const key = `${focus.b}.${focus.c}.${focus.v}`;
      const blocks = [el('h2', {}, fmtRef(focus))];
      for (const s of sets) {
        const refs = (await getXrefs(s.id, focus.b))[key] || [];
        const credit = el('p', { class: 'muted' }, s.attribution || s.license || '');
        blocks.push(el('h3', {}, s.name, refs.length ? el('span', { class: 'muted' }, ` (${refs.length})`) : null), refs.length
          ? refList(refs, { layer: () => layer, onOpen: (r) => { setFocus(r); ctx.goto(r); } })
          : el('p', { class: 'muted' }, tr('No cross references for this verse in this set.')), incoming(s, focus, refs), credit);
      }
      for (const s of itemsOf('parallels')) blocks.push(parallels(s, focus));
      out.replaceChildren(...blocks);
    }
    // The other direction: verses whose lists include this one, from the per-book index made at build time.
    // (Without that index the whole set is read, and only on request.)
    function incoming(s, at, refs) {
      const box = el('div', {});
      const open = (r) => { setFocus(r); ctx.goto(r); };
      if (!s.features?.cited) return scanAll(s, at, box, open);
      getCitedBy(s.id, at.b).then((all) => {
        const mine = new Set(refs.flatMap(expand));
        const cited = (all[`${at.c}.${at.v}`] || []).filter((x) => !mine.has(x)); // those already listed above are not repeated
        if (cited.length) {
          box.append(el('h4', {}, tr('Cited by'), el('span', { class: 'muted' }, ` (${cited.length})`)),
            el('p', { class: 'muted' }, tr('Other verses whose cross references lead here.')), refList(cited, { layer: () => layer, onOpen: open }));
        }
      });
      return box;
    }
    const expand = (t) => {
      const [a, z] = t.split('-');
      if (!z) return [t];
      const [b, c, v] = a.split('.');
      const [zb, zc, zv] = z.split('.');
      return zb === b && zc === c ? Array.from({ length: Math.max(0, +zv - +v) + 1 }, (_, i) => `${b}.${c}.${+v + i}`) : [a];
    };
    function scanAll(s, at, box, open) {
      const btn = el('button', { class: 'btn', type: 'button', onclick: async () => {
        btn.disabled = true;
        btn.textContent = tr('Reading the whole set…');
        const { refs, failed } = await getIncoming(s.id, at);
        btn.remove();
        box.append(...[el('h4', {}, tr('Verses that refer to this one'), el('span', { class: 'muted' }, ` (${refs.length})`)),
          failed ? el('p', { class: 'note' }, trn(failed, 'The lists of {0} books could not be loaded, so some may be missing.', 'The lists of {0} books could not be loaded, so some may be missing.', failed)) : null,
          refs.length ? refList(refs, { layer: () => layer, onOpen: open })
            : el('p', { class: 'muted' }, tr('No verse in this set refers to it.'))].filter(Boolean));
      } }, tr('Show verses that refer to this one'));
      box.append(btn);
      return box;
    }
    // Groups of parallel passages from a published database, which does not say what kind each group is.
    function parallels(s, at) {
      const box = el('div', {}, el('h3', {}, s.name));
      const open = (r) => { setFocus(r); ctx.goto(r); };
      getParallels(s.id).then((groups) => {
        const found = groups && parallelsFor(groups, at);
        if (found?.length) box.firstChild.append(el('span', { class: 'muted' }, ` (${found.length})`));
        box.append(el('p', { class: 'muted' }, tr('Includes Old Testament quotations in the New. The data does not mark which groups are quotations.')));
        if (!found) box.append(el('p', { class: 'note' }, tr('This list could not be loaded.')));
        else if (!found.length) box.append(el('p', { class: 'muted' }, tr('No parallel passages for this verse in this database.')));
        else for (const g of found) box.append(el('h4', {}, tr('Parallel to {0}', g.here.map((r) => fmtRef(parseOsis(r))).join(', '))), refList(g.others, { layer: () => layer, onOpen: open }));
        box.append(el('p', { class: 'muted' }, s.attribution));
      });
      return box;
    }
    const offs = [bus.on('focusVerse', (r) => setFocus(r)),
      bus.on('passage', (p) => { if (p.v && (!focus || focus.b !== p.b || focus.c !== p.c || focus.v !== p.v)) setFocus(p); })];
    const f = bus.last('focusVerse');
    const p = ctx.passage();
    if (f) setFocus(f, false); else if (p.v) setFocus(p, false); else draw();
    return { refresh() {}, destroy: () => offs.forEach((o) => o()) };
  },
};
