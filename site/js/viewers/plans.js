// Reading plans. The schedules are worked out here from the list of books, so they need no download; progress is
// kept with the other personal data (core/store.js).
import { el } from '../core/dom.js';
import { books, bookOf, fmtRef } from '../core/refs.js';
import { getBook, itemsOf } from '../core/data.js';
import { load } from '../core/state.js';
import { store, today } from '../core/store.js';
import { alwaysLinked } from './own.js';
import { ownText } from '../ui/versions.js';

const chapters = (list) => list.flatMap((b) => Array.from({ length: b.plan || b.ch }, (_, i) => ({ b: b.id, c: i + 1 })));
const named = (ids) => ids.map(bookOf).filter(Boolean);
// `list` shared over `days` in order, as evenly as whole chapters allow.
const spread = (list, days) => Array.from({ length: days }, (_, d) => list.slice(Math.floor((d * list.length) / days), Math.floor(((d + 1) * list.length) / days)))
  .filter((day) => day.length);

const FIRST_MONTH = [
  ...Array.from({ length: 21 }, (_, i) => `John.${i + 1}`),
  'Gen.1', 'Gen.3', 'Exod.20', 'Ps.23', 'Ps.51', 'Isa.53', 'Rom.3', 'Rom.8', '1Cor.13',
];

export const PLANS = [
  { id: 'beginner', name: 'First month (beginner)', about: '30 days: the Gospel of John, then nine chapters from elsewhere in the Bible.',
    days: () => FIRST_MONTH.map((s) => { const [b, c] = s.split('.'); return { b, c: +c }; }).filter((r) => bookOf(r.b)?.ch >= r.c).map((r) => [r]) },
  { id: 'gospels', name: 'The Gospels', about: 'Matthew, Mark, Luke and John, a chapter a day.',
    days: () => chapters(named(['Matt', 'Mark', 'Luke', 'John'])).map((r) => [r]) },
  { id: 'psalms', name: 'The Psalms in a month', about: 'Five psalms a day for 30 days: day 1 reads Psalms 1, 31, 61, 91 and 121.',
    days: () => {
      const n = bookOf('Ps')?.ch || 0;
      return n ? Array.from({ length: 30 }, (_, d) => [0, 30, 60, 90, 120].map((k) => d + 1 + k).filter((c) => c <= n).map((c) => ({ b: 'Ps', c }))) : [];
    } },
  { id: 'year', name: 'The whole Bible in a year', about: '365 days, Genesis to Revelation in order, three or four chapters a day (without the Apocrypha).',
    days: () => spread(chapters(books().filter((b) => b.t === 'OT' || b.t === 'NT')), 365) },
];

// Which day of the plan a date is, counting the start date as day 1.
export function dayNumber(start, date = today()) {
  const at = (s) => { const [y, m, d] = String(s).split('-').map(Number); return Date.UTC(y, m - 1, d); };
  return Math.round((at(date) - at(start)) / 864e5) + 1;
}

export default {
  mount(ctx) {
    const { host, bar, pane } = ctx;
    const cfg = (pane.cfg ??= {});
    const out = el('div', { class: 'ws plans' });
    host.append(out);
    alwaysLinked(ctx);
    let browsing = null; // a day looked at other than today's
    let listOpen = false;
    let fetched = '';

    const plan = () => PLANS.find((p) => p.id === cfg.plan) || PLANS[0];

    // So that the coming week can be read without a connection, ask for those books now: the service worker keeps them.
    function keepAhead(days, from) {
      const text = load().panes.flatMap((p) => p.cfg?.layers || [p.item]).find((id) => itemsOf('bible', 'translation').some((i) => i.id === id))
        || (ownText(itemsOf('bible', 'translation')) || itemsOf('bible', 'translation')[0])?.id;
      const need = [...new Set(days.slice(from - 1, from + 6).flat().map((r) => r.b))];
      const key = `${text}:${need}`;
      if (!text || key === fetched) return;
      fetched = key;
      need.forEach((b) => getBook(text, b));
    }

    const links = (day) => el('div', { class: 'row readings' },
      ...day.map((r) => el('button', { class: 'btn', type: 'button', onclick: () => ctx.goto({ b: r.b, c: r.c }) }, fmtRef(r))));

    function tick(id, n, label) {
      return el('label', { class: 'tog' }, el('input', { type: 'checkbox', checked: !!store.plans()[`${id}.${n}`], dataset: { day: n },
        onchange: (e) => { store.setPlan({ [`${id}.${n}`]: e.target.checked ? 1 : null }); draw(); [...out.querySelectorAll('input')].find((i) => +i.dataset.day === n)?.focus({ preventScroll: true }); } }), label);
    }

    function draw() {
      const top = host.scrollTop;
      const p = plan();
      const days = p.days();
      const state = store.plans();
      const start = state[`${p.id}.start`];
      const pick = el('select', { 'aria-label': 'Reading plan', onchange: (e) => { cfg.plan = e.target.value; browsing = null; listOpen = false; ctx.save(); draw(); out.querySelector('select')?.focus(); } },
        ...PLANS.map((x) => el('option', { value: x.id, selected: x.id === p.id }, x.name)));
      const head = [pick, el('p', { class: 'muted' }, p.about)];
      if (!days.length) { out.replaceChildren(...head, el('p', { class: 'note' }, 'The books this plan needs are not available.')); return; }
      if (!start) {
        out.replaceChildren(...head,
          el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: () => { store.setPlan({ [`${p.id}.start`]: today() }); draw(); } }, 'Start today')),
          el('p', { class: 'muted' }, 'Day 1:'), links(days[0]));
        return;
      }
      const now = Math.max(1, dayNumber(start));
      const calendar = Math.min(now, days.length);
      const n = Math.min(browsing || calendar, days.length);
      const read = days.map((_, i) => !!state[`${p.id}.${i + 1}`]);
      const done = read.filter(Boolean).length;
      const behind = read.slice(0, calendar - 1).map((x, i) => (x ? 0 : i + 1)).filter(Boolean);
      const show = (day) => { browsing = day === calendar ? null : day; draw(); };
      const step = (day, label) => el('button', { class: 'btn', type: 'button', disabled: day < 1 || day > days.length, onclick: () => show(day) }, label);
      const list = el('details', { class: 'allplan', open: listOpen }, el('summary', {}, `All ${days.length} days`));
      const fillList = () => {
        if (list.querySelector('ul')) return;
        list.append(el('ul', { class: 'plist days' }, ...days.map((day, i) => el('li', {}, tick(p.id, i + 1, ''),
          el('button', { class: 'link', type: 'button', onclick: () => show(i + 1) }, `Day ${i + 1}: ${day.map(fmtRef).join(', ')}`)))));
      };
      list.addEventListener('toggle', () => { listOpen = list.open; if (list.open) fillList(); });
      if (listOpen) fillList();
      out.replaceChildren(...head,
        el('h2', {}, n === calendar ? (now > days.length ? `Last day (${n})` : `Today: day ${n} of ${days.length}`) : `Day ${n} of ${days.length}`),
        links(days[n - 1]),
        el('div', { class: 'row' }, tick(p.id, n, n === calendar ? 'I have read this' : `I have read day ${n}`)),
        el('div', { class: 'row' }, step(n - 1, '‹ Earlier day'), step(n + 1, 'Later day ›'), browsing ? el('button', { class: 'btn', type: 'button', onclick: () => show(calendar) }, 'Back to today') : null),
        el('progress', { max: days.length, value: done, 'aria-label': 'Days read' }),
        el('p', { role: 'status' }, done === days.length ? `Finished: all ${days.length} days read.` : `${done} of ${days.length} days read (${Math.floor((100 * done) / days.length)}%). Started ${start}.`),
        behind.length ? el('p', { class: 'muted' }, `${behind.length} earlier ${behind.length === 1 ? 'day is' : 'days are'} not ticked. `,
          el('button', { class: 'link', type: 'button', onclick: () => show(behind[0]) }, `Go to day ${behind[0]}`)) : '',
        list,
        el('div', { class: 'row' }, el('button', { class: 'btn danger', type: 'button', onclick: () => {
          if (!window.confirm(`Stop “${p.name}” and clear its ticks?`)) return;
          store.setPlan(Object.fromEntries(Object.keys(store.plans()).filter((k) => k.startsWith(`${p.id}.`)).map((k) => [k, null])));
          browsing = null;
          draw();
        } }, 'Stop this plan')));
      host.scrollTop = top;
      keepAhead(days, calendar);
    }

    bar.append(el('p', { class: 'muted' }, 'Choose a plan, then tap a chapter to read it.'));
    draw();
    // A new day, or a change made in another tab.
    const again = () => { if (!document.hidden) draw(); };
    document.addEventListener('visibilitychange', again);
    window.addEventListener('storage', again);
    return { destroy() { document.removeEventListener('visibilitychange', again); window.removeEventListener('storage', again); } };
  },
};
