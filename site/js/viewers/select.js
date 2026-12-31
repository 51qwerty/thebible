// The Bible pane's extras: choosing a run of verses by tapping, copying and sharing with the reference and the
// translation, bookmarks in the verse menu, and printing only the chapter being read.
import { el, fill, copy, toast } from '../core/dom.js';
import { fmtRef } from '../core/refs.js';
import { store } from '../core/store.js';
import { quote } from '../core/text.js';
import { tr } from '../core/i18n.js';

// Verses from..to in each of `list` ([{ it, v }]), each with its reference and translation. '' if none has them.
export function quoted(p, list, from, to) {
  return list.map((r) => {
    const q = quote(r.v, from, to);
    return q && `“${q.text}” — ${fmtRef({ b: p.b, c: p.c, v: q.from, ve: q.to > q.from ? q.to : undefined })} (${r.it.short})`;
  }).filter(Boolean).join('\n\n');
}
const canShare = () => typeof navigator.share === 'function';
export async function share(title, text) {
  if (canShare()) {
    try { await navigator.share({ title, text }); return; } catch (err) { if (err?.name === 'AbortError') return; }
  }
  await copy(text, tr('Sharing is not available here, so it was copied'));
}

// One selection at a time, whichever pane it is in. { owner, p, texts, from, to, all, bar, keys }
let active = null;
function clearSelection() {
  if (!active) return;
  const { owner, bar, keys } = active;
  active = null;
  bar.remove();
  document.removeEventListener('keydown', keys);
  owner.repaint();
}

export function createSelection({ host, ctx, layers, viewOf }) {
  // The pane's own texts, in its order; not the Hebrew or Greek added automatically for word-by-word view.
  const own = (rows) => {
    const list = layers().map((id) => rows.find((r) => r.id === id)).filter(Boolean);
    return list.length ? list : rows;
  };
  const me = { repaint: () => host.querySelectorAll('.chapter').forEach(paint) };

  function paint(section) {
    const mine = active?.owner === me ? active : null;
    for (const row of section.querySelectorAll('.verse')) {
      const [b, c, v] = row.dataset.ref.split('.');
      row.classList.toggle('picked', !!mine && b === mine.p.b && +c === mine.p.c && +v >= mine.from && +v <= mine.to);
    }
  }

  const textFor = () => {
    const { p, texts, from, to, all } = active;
    const withText = texts.filter((r) => quote(r.v, from, to));
    return quoted(p, all ? withText : withText.slice(0, 1), from, to);
  };
  const reference = () => fmtRef({ b: active.p.b, c: active.p.c, v: active.from, ve: active.to > active.from ? active.to : undefined });
  const withLink = () => `${textFor()}\n${ctx.link({ ...active.p, v: active.from, ve: active.to > active.from ? active.to : undefined })}`;

  function drawBar() {
    const { bar, texts, from, to, p } = active;
    const btn = (label, fn) => el('button', { class: 'btn', type: 'button', onclick: fn }, label);
    fill(bar,
      el('strong', { role: 'status' }, reference()),
      el('span', { class: 'muted' }, tr('Tap verses to lengthen or shorten.')),
      texts.length > 1 ? el('select', { 'aria-label': tr('Which translation'), onchange: (e) => { active.all = e.target.value === 'all'; if (!active.all) { const i = +e.target.value; active.texts = [texts[i], ...texts.filter((_, k) => k !== i)]; drawBar(); } } },
        ...texts.map((r, i) => el('option', { value: i, selected: !active.all && i === 0 }, r.it.short)),
        el('option', { value: 'all', selected: !!active.all }, tr('All {0} texts', texts.length))) : el('span', { class: 'tag' }, texts[0]?.it.short || ''),
      btn(tr('Copy'), () => copy(textFor(), tr('Copied {0}', reference()))),
      canShare() ? btn(tr('Share'), () => share(reference(), withLink())) : null,
      btn(tr('Add to handout'), () => {
        const first = active.texts.find((r) => quote(r.v, active.from, active.to));
        if (!first) return;
        const added = store.addToHandout({ k: 'p', b: p.b, c: p.c, from, to, t: first.id });
        toast(added.saved ? tr('Added to “{0}”. See Handouts in the Library.', added.title) : tr('This browser would not save it'));
      }),
      btn(tr('Done'), clearSelection));
  }

  function start(p, rows, n) {
    clearSelection();
    const keys = (e) => { if (e.key === 'Escape') clearSelection(); };
    const bar = el('div', { class: 'selbar', role: 'group', 'aria-label': tr('Selected verses') });
    active = { owner: me, p: { b: p.b, c: p.c }, texts: own(rows), from: n, to: n, all: false, bar, keys };
    document.body.append(bar);
    document.addEventListener('keydown', keys);
    drawBar();
    me.repaint();
  }

  function choose(p, rows, n) {
    if (p.b !== active.p.b || p.c !== active.p.c) return start(p, rows, n); // a range stays within one chapter
    const { from, to } = active;
    if (n < from) active.from = n;
    else if (n > to) active.to = n;
    else if (from === to) return clearSelection();
    else if (n === from) active.from = n + 1; // tapping an end takes it off
    else active.to = n === to ? n - 1 : n;
    drawBar();
    me.repaint();
  }

  // The chapter being read prints; its neighbors, loaded for scrolling, do not.
  let closed = [];
  const beforePrint = () => {
    const p = ctx.passage();
    for (const section of host.querySelectorAll('.chapter')) {
      const at = viewOf(section)?.p;
      section.classList.toggle('print-skip', !!at && !(at.b === p.b && at.c === p.c) && !!host.closest('.pane.continuous'));
    }
    closed = [...host.querySelectorAll('.credits')].filter((d) => !d.open);
    closed.forEach((d) => { d.open = true; });
  };
  const afterPrint = () => { closed.forEach((d) => { d.open = false; }); closed = []; };
  window.addEventListener('beforeprint', beforePrint);
  window.addEventListener('afterprint', afterPrint);

  return {
    paint,
    // Returns true if the click was part of choosing verses.
    tap(e) {
      const num = e.target.closest('.num');
      const shift = !!num && e.shiftKey;
      if (active?.owner !== me && !shift) return false;
      const row = e.target.closest('.verse');
      if (!row || e.target.closest('.xr')) return false;
      const { p, rows } = viewOf(row);
      const n = +row.dataset.ref.split('.')[2];
      if (active?.owner === me) choose(p, rows, n); else start(p, rows, n);
      return true;
    },
    // Entries for the verse menu, each as [label, what it does]; bible.js puts them in its order.
    entries({ p, rows, n, btn }) {
      const ref = `${p.b}.${p.c}.${n}`;
      const list = own(rows).filter((r) => r.v[n - 1] != null);
      return {
        bookmark: [store.bookmarks()[ref] ? tr('Remove bookmark') : tr('Bookmark##the button that adds one'), () => {
          btn.closest('.verse').classList.toggle('marked', store.toggleBookmark(ref));
        }],
        share: list.length ? [tr('Share verse'), () => share(fmtRef({ ...p, v: n }), `${quoted(p, list.slice(0, 1), n, n)}\n${ctx.link({ ...p, v: n, ve: undefined })}`)] : null,
        select: [tr('Select verses'), () => start(p, rows, n)],
      };
    },
    // The button by the chapter heading: the verses marked in the reference, else the whole chapter.
    shareChapter(node) {
      const { p, rows } = viewOf(node);
      const cur = ctx.passage();
      const v = cur.b === p.b && cur.c === p.c ? cur.v : null;
      const first = own(rows)[0];
      if (!first) return;
      const range = v ? [v, Math.max(v, cur.ve || v)] : [1, first.v.length];
      share(fmtRef({ b: p.b, c: p.c, v: v || undefined, ve: v && range[1] > v ? range[1] : undefined }),
        `${quoted(p, [first], ...range)}\n${ctx.link({ b: p.b, c: p.c, v: v || null, ve: v && range[1] > v ? range[1] : undefined })}`);
    },
    clear() { if (active?.owner === me) clearSelection(); },
    destroy() {
      if (active?.owner === me) clearSelection();
      window.removeEventListener('beforeprint', beforePrint);
      window.removeEventListener('afterprint', afterPrint);
    },
  };
}
