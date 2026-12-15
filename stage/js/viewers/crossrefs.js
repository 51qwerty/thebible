import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { itemsOf, getXrefs, getIncoming, getCitedBy, getQuotes } from '../core/data.js';
import { parseRef, parseOsis, fmtRef } from '../core/refs.js';
import { refList } from '../ui/reflist.js';
import { defaultText } from '../ui/versions.js';

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const trail = [];
    let focus = null;
    let layer = defaultText(itemsOf('bible', 'translation'))?.id;
    const input = el('input', { type: 'search', placeholder: 'Verse, e.g. John 3:16', 'aria-label': 'Verse to find cross references for' });
    const pick = el('select', { class: 'mini', 'aria-label': 'Show verses from', onchange: (e) => { layer = e.target.value; host.querySelectorAll('.reflist').forEach((r) => r.refresh()); } },
      ...itemsOf('bible', 'translation').map((i) => el('option', { value: i.id }, i.short)));
    const back = el('button', { class: 'btn', type: 'button', disabled: true, onclick: () => { focus = trail.pop(); draw(); } }, 'Back');
    bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); const r = parseRef(input.value); if (r?.v) setFocus(r); } }, input, el('button', { class: 'btn', type: 'submit' }, 'Show'), pick, back));
    const out = el('div', { class: 'ws' });
    host.append(out);

    function setFocus(r, push = true) {
      if (push && focus) trail.push(focus);
      focus = { b: r.b, c: r.c, v: r.v || 1 };
      draw();
    }
    async function draw() {
      back.disabled = !trail.length;
      if (!focus) { out.replaceChildren(el('p', { class: 'muted' }, 'Choose a verse number in a Bible pane, or type a verse above, to see where else it is echoed or explained.')); return; }
      input.value = fmtRef(focus);
      const sets = itemsOf('crossrefs');
      const key = `${focus.b}.${focus.c}.${focus.v}`;
      const blocks = [el('h2', {}, fmtRef(focus))];
      for (const s of sets) {
        const refs = (await getXrefs(s.id, focus.b))[key] || [];
        const credit = el('p', { class: 'muted' }, s.attribution || s.license || '');
        blocks.push(el('h3', {}, s.name, refs.length ? el('span', { class: 'muted' }, ` (${refs.length})`) : null), refs.length
          ? refList(refs, { layer: () => layer, onOpen: (r) => { setFocus(r); ctx.goto(r); } })
          : el('p', { class: 'muted' }, 'No cross references for this verse in this set.'), incoming(s, focus, refs), quotes(s, key), credit);
      }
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
          box.append(el('h4', {}, 'Cited by', el('span', { class: 'muted' }, ` (${cited.length})`)),
            el('p', { class: 'muted' }, 'Other verses whose cross references lead here.'), refList(cited, { layer: () => layer, onOpen: open }));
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
        btn.textContent = 'Reading the whole set…';
        const { refs, failed } = await getIncoming(s.id, at);
        btn.remove();
        box.append(...[el('h4', {}, 'Verses that refer to this one', el('span', { class: 'muted' }, ` (${refs.length})`)),
          failed ? el('p', { class: 'note' }, `The lists of ${failed} books could not be loaded, so some may be missing.`) : null,
          refs.length ? refList(refs, { layer: () => layer, onOpen: open })
            : el('p', { class: 'muted' }, 'No verse in this set refers to it.')].filter(Boolean));
      } }, 'Show verses that refer to this one');
      box.append(btn);
      return box;
    }
    // Old Testament quotations in the New Testament: a guess from shared wording in the KJV, made at build time.
    function quotes(s, key) {
      const box = el('div', {});
      if (!s.features?.quotes) return box;
      getQuotes(s.id).then((q) => {
        const quoted = q[key];
        const quoters = Object.keys(q).filter((k) => q[k].includes(key));
        const list = quoted?.length ? quoted : quoters;
        if (!list.length) return;
        box.append(el('h4', {}, quoted?.length ? 'Old Testament quotation' : 'Quoted in the New Testament'),
          el('p', { class: 'muted' }, 'Probable only: found by matching wording in the KJV, not from a scholar\'s list of quotations.'),
          refList(list, { layer: () => layer, onOpen: (r) => { setFocus(r); ctx.goto(r); } }));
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
