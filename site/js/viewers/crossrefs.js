import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { itemsOf, getXrefs, getCitedBy, getQuotes } from '../core/data.js';
import { parseRef, parseOsis, fmtRef } from '../core/refs.js';
import { refList } from '../ui/reflist.js';

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const trail = [];
    let focus = null;
    let layer = itemsOf('bible')[0]?.id;
    const input = el('input', { type: 'search', placeholder: 'Verse, e.g. John 3:16', 'aria-label': 'Verse to find cross references for' });
    const pick = el('select', { class: 'mini', 'aria-label': 'Show verses from', onchange: (e) => { layer = e.target.value; host.querySelectorAll('.reflist').forEach((r) => r.refresh()); } },
      ...itemsOf('bible', 'translation').map((i) => el('option', { value: i.id }, i.short)));
    const back = el('button', { class: 'btn', type: 'button', disabled: true, onclick: () => { focus = trail.pop(); draw(); } }, 'Back');
    bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); const r = parseRef(input.value); if (r?.v) setFocus(r); } }, input, el('button', { class: 'btn', type: 'submit' }, 'Show'), pick, back));
    let drawSeq = 0;
    const expandKey = (t) => { const [a, z] = t.split('-'); if (!z) return [t]; const [b, c, v] = a.split('.'); const [zb, zc, zv] = z.split('.'); return zb === b && zc === c ? Array.from({ length: Math.max(0, +zv - +v) + 1 }, (_, i) => `${b}.${c}.${+v + i}`) : [a]; };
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
      const my = ++drawSeq;
      for (const s of sets) {
        const refs = (await getXrefs(s.id, focus.b))[key] || [];
        const credit = el('p', { class: 'muted' }, s.attribution || s.license || '');
        blocks.push(el('h3', {}, s.name, refs.length ? el('span', { class: 'muted' }, ` (${refs.length})`) : null), refs.length
          ? refList(refs, { layer: () => layer, onOpen: (r) => { setFocus(r); ctx.goto(r); } })
          : el('p', { class: 'muted' }, 'No cross references for this verse in this set.'), credit);
        // Incoming: verses that point here and that this verse does not already point to.
        const out_ = new Set(refs.flatMap(expandKey));
        const cited = ((await getCitedBy(s.id, focus.b))[`${focus.c}.${focus.v}`] || []).filter((x) => !out_.has(x));
        if (cited.length) {
          blocks.push(el('h3', {}, 'Cited by', el('span', { class: 'muted' }, ` (${cited.length})`)),
            el('p', { class: 'muted' }, 'Verses whose cross references lead here.'),
            refList(cited, { layer: () => layer, onOpen: (r) => { setFocus(r); ctx.goto(r); } }));
        }
        const q = await getQuotes(s.id);
        const quoted = q[key];
        const quoters = Object.keys(q).filter((k) => q[k].includes(key));
        if (quoted?.length || quoters.length) {
          blocks.push(el('h3', {}, quoted?.length ? 'Old Testament quotation' : 'Quoted in the New Testament'),
            el('p', { class: 'muted' }, 'Probable only: found by matching wording in the KJV, not from a scholar\'s list of quotations.'),
            refList(quoted?.length ? quoted : quoters, { layer: () => layer, onOpen: (r) => { setFocus(r); ctx.goto(r); } }));
        }
      }
      if (my !== drawSeq) return;
      out.replaceChildren(...blocks);
    }
    const offs = [bus.on('focusVerse', (r) => setFocus(r)),
      bus.on('passage', (p) => { if (p.v && (!focus || focus.b !== p.b || focus.c !== p.c || focus.v !== p.v)) setFocus(p); })];
    const f = bus.last('focusVerse');
    const p = ctx.passage();
    if (f) setFocus(f, false); else if (p.v) setFocus(p, false); else draw();
    return { refresh() {}, destroy: () => offs.forEach((o) => o()) };
  },
};
