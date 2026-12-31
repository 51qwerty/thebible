// The timeline (scripts/timeline.py): events of the Bible on one line of time, with the empires, world history and church
// history of the same years beside them. The line "Bible" holds the years counted from the Bible's own numbers; every
// chronology (Jones, Ussher, Hales ...) has a line of its own, and so have manuscripts, translations and printed texts. The words and dates are the sources' and are not translated.
import { el, norm, fill } from '../core/dom.js';
import { getTimeline, getTimelineSources, item as itemOf } from '../core/data.js';
import { parseOsis, fmtRef } from '../core/refs.js';
import { ZOOMS, tracksOf, eraYear, extent, ticks, layout, inChapter, nearChapter, parseYear, findEvents, madeFrom } from '../core/timeline.js';
import * as bus from '../core/bus.js';
import { tr, trn, trx, msgs, num, textAttrs } from '../core/i18n.js';

const NAMES = msgs({ bible: 'Bible', empire: 'Empires', world: 'World history', church: 'Church history', creation: 'Other creation dates',
  manuscript: 'Manuscripts', translation: 'Translations', edition: 'Printed Hebrew and Greek texts' });
const LANES = { bible: 5, jones: 3, ussher: 3, hales: 1, creation: 3, empire: 2, world: 4, church: 3, manuscript: 3, translation: 3 };
const SOURCES = { bible: 'Theographic Bible Metadata', jones: 'Theographic Bible Metadata, after Floyd Nolen Jones, The Chronology of the Old Testament',
  ussher: 'James Ussher, The Annals of the World, London 1658', easton: 'M. G. Easton, Illustrated Bible Dictionary, “Chronology”',
  britannica: 'Encyclopædia Britannica, 11th edition, “Chronology”', empire: 'Jesse L. Hurlbut, Bible Atlas', world: 'John Rudd, The Great Events by Famous Historians', church: '' };
const lanesOf = (k) => LANES[k] ?? 2;
const PAGE = 60;
const START = 4; // of ZOOMS
const data = () => textAttrs('en'); // the source's words are English

export default {
  wide: true, // main.js gives it the free width of the workspace
  mount(ctx) {
    const { host, bar, item } = ctx;
    const at = { y: null, z: START, id: null, on: {}, ...(ctx.pane.cfg.at || {}) }; // year in the middle, zoom, event shown, lines shown or hidden by the reader
    const tracks = tracksOf(item); // [{ id, name, on }]
    const TRACKS = tracks.map((k) => k.id);
    const isOn = (k) => at.on[k] ?? !!tracks.find((x) => x.id === k)?.on;
    const nameOf = (k) => (NAMES[k] ? tr(NAMES[k]) : tracks.find((x) => x.id === k)?.name ?? k); // a chronology's name is not translated
    let events = null;
    let sources = {}; // the works that date the manuscripts and translations
    let byId = new Map();
    let range = [0, 0];
    let here = new Set(); // events told in the chapter being read
    let drawn = {}; // track -> { placed, more }
    let nodes = new Map(); // what is on the line now
    let found = [];
    let shown = 0;
    let frame = 0;
    let saving = 0;
    let gone = false;

    const save = () => {
      clearTimeout(saving);
      saving = setTimeout(() => { if (gone) return; ctx.pane.cfg.at = { ...at, y: Math.round(at.y) }; ctx.save(); }, 300);
    };
    const year = (y) => { const [n, bc] = eraYear(y); return bc ? tr('{0} BC', n) : tr('AD {0}', n); };
    const span = (e) => (e.e == null || e.e === e.y ? year(e.y) : `${year(e.y)} – ${year(e.e)}`);
    const date = (e) => (e.d ? el('span', data(), e.d) : span(e));
    const visible = (e) => isOn(e.k);

    // ---- the controls
    const input = el('input', { type: 'search', placeholder: tr('Find an event or a year'), 'aria-label': tr('Find an event or a year'), autocomplete: 'off', oninput: () => { if (input.value.trim()) showList(); else showLine(); } });
    const jump = el('select', { class: 'mini', 'aria-label': tr('Go to an event'), onchange: () => { const e = byId.get(jump.value); jump.value = ''; if (e) select(e, true); } });
    const smaller = el('button', { class: 'btn', type: 'button', 'aria-label': tr('Show more years'), title: tr('Show more years'), onclick: () => zoom(-1) }, '−');
    const bigger = el('button', { class: 'btn', type: 'button', 'aria-label': tr('Show fewer years'), title: tr('Show fewer years'), onclick: () => zoom(1) }, '+');
    const chapter = el('button', { class: 'btn', type: 'button', onclick: () => showChapter() }, tr('This chapter'));
    const asList = el('button', { class: 'btn', type: 'button', 'aria-pressed': false, onclick: () => { if (list.hidden) showList(); else { input.value = ''; showLine(); } } }, tr('List'));
    // Not class "searchbar": the phone layout hides that in half height.
    bar.append(el('form', { class: 'chips tlbar', onsubmit: (e) => {
      e.preventDefault();
      const y = typedYear();
      if (y != null) { input.value = ''; showLine(); centre(y); input.blur(); } else if (input.value.trim() && found.length) { input.blur(); select(found[0], true); }
    } }, input, jump, el('span', { class: 'chips' }, smaller, bigger, chapter, asList)));

    // ---- the line
    const legend = el('div', { class: 'chips tllegend', role: 'group', 'aria-label': tr('Show or hide') }, ...TRACKS.map((k) =>
      el('button', { class: 'tlkey', type: 'button', dataset: { k }, 'aria-pressed': isOn(k), onclick: (e) => {
        at.on = { ...at.on, [k]: !isOn(k) };
        e.currentTarget.setAttribute('aria-pressed', String(isOn(k)));
        if (list.hidden) build(); else showList();
        save();
      } }, nameOf(k))));
    const em = el('span', { class: 'tlem', 'aria-hidden': 'true' }); // 1em wide, so that a new text size is noticed
    const line = el('div', { class: 'tlline' });
    const view = el('div', { class: 'tlview', dir: 'ltr', tabindex: 0, role: 'group', 'aria-label': tr('Timeline') }, line);
    const detail = el('div', { class: 'tldetail', 'aria-live': 'polite' });
    const list = el('div', { class: 'tllist', hidden: true });
    host.append(el('div', { class: 'ws timeline' }, em, legend, list, view, detail,
      el('p', { class: 'basis', role: 'note', ...data() }, item.caveat || ''),
      el('p', { class: 'muted', ...data() }, `${item.attribution} ${item.license}`)));

    const px = () => ZOOMS[at.z];
    const xOf = (y) => (y - range[0]) * px();
    const pen = document.createElement('canvas').getContext('2d');
    const widths = new Map();
    let size = 0;
    function width(e) {
      if (!widths.has(e)) widths.set(e, Math.ceil(Math.min(size * 11, Math.max(pen.measureText(e.t).width, pen.measureText(span(e)).width) + size * 1.1)));
      return widths.get(e);
    }

    // Lay the tracks out for the present zoom, and put the year `at.y` back in the middle.
    function build() {
      if (!events || !view.clientWidth) return;
      const now = em.getBoundingClientRect().width;
      if (now !== size) {
        size = now;
        widths.clear();
        const css = getComputedStyle(em);
        pen.font = `${css.fontSize} ${css.fontFamily}`;
      }
      line.style.width = `${Math.ceil((range[1] - range[0]) * px())}px`;
      nodes = new Map();
      drawn = {};
      const parts = [];
      const axis = el('div', { class: 'tlaxis', 'aria-hidden': 'true' });
      for (const k of TRACKS) {
        if (isOn(k)) {
          drawn[k] = layout(events.filter((e) => e.k === k), { from: range[0], ppy: px(), lanes: lanesOf(k), width, cell: size * 3.6 });
          drawn[k].box = el('div', { class: 'tllanes', style: `--lanes:${lanesOf(k) + (drawn[k].more.length ? 0.8 : 0)}` });
          parts.push(el('div', { class: 'tltrack', dataset: { k }, role: 'group', 'aria-label': nameOf(k) }, el('div', { class: 'tlname', 'aria-hidden': 'true' }, nameOf(k)), drawn[k].box));
        }
        if (k === 'bible') parts.push(axis);
      }
      drawn.axis = { box: axis };
      line.replaceChildren(...parts);
      smaller.disabled = at.z === 0;
      bigger.disabled = at.z === ZOOMS.length - 1;
      view.scrollLeft = xOf(at.y) - view.clientWidth / 2;
      draw();
    }

    // Only what is near the window is on the page: the whole line has thousands of events.
    function draw() {
      const w = view.clientWidth;
      if (!w || !events) return;
      const from = view.scrollLeft - w;
      const to = view.scrollLeft + 2 * w;
      const keep = new Set();
      const put = (box, key, make, before) => {
        keep.add(key);
        let n = nodes.get(key);
        if (!n) { n = make(); nodes.set(key, n); }
        const next = before ? before.nextSibling : box.firstChild;
        if (n !== next) box.insertBefore(n, next); // kept in order of time, for the Tab key and screen readers
        return n;
      };
      const place = (x, wide) => `left:${x.toFixed(1)}px;width:${wide.toFixed(1)}px`;
      const plan = [];
      for (const k of TRACKS) {
        if (!drawn[k]) continue;
        for (const p of drawn[k].placed) if (p.x < to && p.x + p.w > from) plan.push([drawn[k].box, p.e.i, () => mark(p, place)]);
        for (const m of drawn[k].more) {
          if (m.x < to && m.x + m.w > from) {
            plan.push([drawn[k].box, `${k}+${m.x}`, () => el('button', { class: 'tlmore', type: 'button', style: `${place(m.x, m.w - 3)};--lane:${lanesOf(k)}`,
              'aria-label': trn(m.list.length, '{0} more event here', '{0} more events here', num(m.list.length)), onclick: () => showMore(m.list) }, `+${m.list.length}`)]);
          }
        }
      }
      for (const y of ticks(range[0] + from / px(), range[0] + to / px(), px())) {
        plan.push([drawn.axis.box, `t${y}`, () => el('span', { class: 'tltick', dir: 'auto', style: `left:${xOf(y).toFixed(1)}px` }, year(y))]);
      }
      const wanted = new Set(plan.map((p) => p[1]));
      for (const [key, n] of nodes) if (!wanted.has(key) && n !== document.activeElement) { n.remove(); nodes.delete(key); }
      let box = null;
      let last = null;
      for (const [b, key, make] of plan) {
        if (b !== box) { box = b; last = null; }
        last = put(b, key, make, last);
      }
    }
    function mark(p, place) {
      const { e } = p;
      return el('button', { class: `tlev${p.band ? ' band' : ''}${here.has(e) ? ' here' : ''}`, type: 'button', dataset: { id: e.i }, 'aria-current': e.i === at.id ? 'true' : null,
        style: `${place(p.x, p.w)};--lane:${p.lane}`, title: `${e.d || span(e)}: ${e.t}`, onclick: () => select(e) },
      el('span', { class: 'tlin' }, el('span', { class: 'y', dir: 'auto' }, span(e)), el('span', { class: 't', ...data() }, e.t)));
    }

    function centre(y) {
      at.y = y;
      view.scrollLeft = xOf(y) - view.clientWidth / 2;
      draw();
      save();
    }
    function zoom(by) {
      at.z = Math.max(0, Math.min(ZOOMS.length - 1, at.z + by));
      if (!list.hidden) { input.value = ''; showLine(); } else build();
      save();
    }
    view.addEventListener('scroll', () => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        if (gone || !events || !view.clientWidth) return; // hidden: the browser forgets the scroll position
        const y = range[0] + (view.scrollLeft + view.clientWidth / 2) / px();
        if (Math.abs(y - at.y) * px() > 1.5) { at.y = y; save(); }
        draw();
      });
    }, { passive: true });
    // With a mouse, the line can be dragged; a drag is not a click on the event under it.
    let drag = null;
    view.addEventListener('pointerdown', (e) => { if (e.pointerType === 'mouse' && e.button === 0) drag = { x: e.clientX, left: view.scrollLeft, moved: false }; });
    const move = (e) => {
      if (!drag) return;
      if (!drag.moved && Math.abs(e.clientX - drag.x) < 5) return;
      drag.moved = true;
      view.classList.add('dragging');
      view.scrollLeft = drag.left + drag.x - e.clientX;
    };
    const drop = () => { if (!drag) return; const was = drag; drag = null; view.classList.remove('dragging'); if (was.moved) { view.dataset.moved = '1'; setTimeout(() => delete view.dataset.moved); } };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', drop);
    view.addEventListener('click', (e) => { if (view.dataset.moved) { e.preventDefault(); e.stopPropagation(); } }, true);
    const sizes = new ResizeObserver(() => { if (list.hidden) build(); });
    sizes.observe(view);
    sizes.observe(em);

    // ---- one event
    // Bring what is under the line into the lower half of the panel, so that the line stays in sight above it.
    function reveal() {
      const h = host.getBoundingClientRect();
      const d = detail.getBoundingClientRect();
      const by = d.top + Math.min(d.height, h.height * 0.55) - h.bottom;
      if (by > 0) host.scrollTop += by; else if (d.top < h.top) host.scrollTop -= h.top - d.top;
    }
    function select(e, go = false) {
      if (!visible(e)) {
        at.on = { ...at.on, [e.k]: true };
        legend.querySelector(`[data-k=${e.k}]`).setAttribute('aria-pressed', 'true');
        if (list.hidden) build();
      }
      at.id = e.i;
      if (!list.hidden) { input.value = ''; showLine(); }
      if (go) {
        centre(e.y);
        while (!drawn[e.k].placed.some((p) => p.e === e) && at.z < ZOOMS.length - 1) { at.z++; build(); } // closer, until it has room
      }
      for (const n of nodes.values()) if (n.dataset.id) { if (n.dataset.id === e.i) n.setAttribute('aria-current', 'true'); else n.removeAttribute('aria-current'); }
      showDetail(e);
      save();
    }
    // How a year on the line "Bible" is reached: so many years from another event, and the verse that says so.
    function counted(e) {
      if (!e.c) return null;
      const from = byId.get(e.c.f);
      if (!from) {
        return el('p', { class: 'basis' }, e.y < -100
          ? tr('The older years are counted back from here. No verse ties this year to the birth of Jesus, so it is the year the chronologists give from other records.')
          : tr('The years are counted from here, forward and back.'));
      }
      const n = Math.abs(e.y - from.y);
      const other = el('button', { class: 'link', type: 'button', onclick: () => select(from, true) }, el('span', data(), from.t));
      const say = e.c.x || !n ? trx('Told beside: {0}.', other)
        : e.y > from.y ? trx('Counted: {0} years after {1}.', num(n), other) : trx('Counted: {0} years before {1}.', num(n), other);
      return el('p', { class: 'basis' }, ...say, ' ', ...e.c.v.flatMap((s, i) => {
        const r = parseOsis(s);
        return [i ? '; ' : null, el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(r) }, fmtRef(r))];
      }));
    }
    // A manuscript, translation or printed text: every date with the words and the work that give it, and what it was made from.
    function quoted([key, words, y, end]) {
      const s = sources[key];
      const name = s && el('span', data(), s.name);
      const work = s?.item && itemOf(s.item) ? el('button', { class: 'link', type: 'button', onclick: () => { ctx.open(s.item); bus.emit('article:open', { item: s.item, head: s.head }); } }, name)
        : s?.url ? el('a', { href: s.url, target: '_blank', rel: 'noopener' }, name) : name;
      return el('li', {}, y == null ? null : el('strong', {}, span({ y, e: end }), ' '), el('q', { ...data(), dir: 'auto' }, words), work ? el('div', { class: 'muted' }, tr('Source:'), ' ', work) : null);
    }
    function made(e) {
      if (!e.a) return [];
      const others = (label, some) => (some.length ? el('p', { class: 'chips' }, el('span', { class: 'muted' }, label), ...some.map((x) =>
        el('button', { class: 'btn', type: 'button', onclick: () => select(x, true) }, el('span', data(), x.t)))) : null);
      return [el('h3', {}, tr('When it was made')), el('ul', { class: 'tlquotes' }, ...e.a.map(quoted)),
        e.k === 'manuscript' && !e.f ? null : el('h3', {}, tr('What it was made from')),
        e.f ? el('ul', { class: 'tlquotes' }, ...e.f.map(quoted)) : e.k === 'manuscript' ? null : el('p', {}, tr('Not known: the sources used here do not name the manuscripts or texts.')),
        others(tr('On this timeline:'), (e.r || []).map((i) => byId.get(i)).filter(Boolean)),
        others(tr('Used for:'), madeFrom(events, e.i))];
    }
    function showDetail(e, scroll = true) {
      const same = events.filter((x) => x.k === e.k);
      const n = same.indexOf(e);
      const step = (by, label) => el('button', { class: 'btn', type: 'button', disabled: !same[n + by], onclick: () => select(same[n + by], true) }, label);
      const links = [];
      const add = (text, onclick) => links.push(el('li', {}, el('button', { class: 'link', type: 'button', onclick }, text)));
      for (const l of e.l || []) {
        const it = itemOf(l.item);
        if (!it) continue;
        const name = el('span', data(), it.name);
        if (l.w) add(name, () => { ctx.open(it.id, { at: { w: l.w, l: 'en', b: l.b } }); bus.emit('background:open', l); });
        else add(name, () => { ctx.open(it.id); bus.emit('guide:open', l); });
      }
      for (const id of e.b || []) if (itemOf(id)) add(el('span', data(), itemOf(id).name), () => ctx.open(id));
      if (e.h) links.push(el('li', {}, el('a', { href: e.h, target: '_blank', rel: 'noopener' }, tr('The library’s own page with pictures'))));
      const web = (v, text) => { if (item.volumes?.[v]) links.push(el('li', {}, el('a', { href: item.volumes[v], target: '_blank', rel: 'noopener' }, text))); };
      const volume = e.k === 'world' ? +/^w(\d+)/.exec(e.i)[1] : null;
      // the web copy of the volume is offered only where the article itself is not in the Library
      if (e.s && !e.l?.some((l) => l.item === 'book-great-events')) web(e.s, tr('The Great Events, volume {0}, which has an article on this (Project Gutenberg)', e.s));
      fill(detail,
        el('p', { class: 'tldate', dataset: { k: e.k } }, el('strong', {}, date(e)), ` · ${nameOf(e.k)}`, e.u ? ` · ${tr('Date uncertain')}` : null),
        el('p', { class: 'tltext', ...data() }, e.t),
        counted(e),
        ...made(e),
        e.w ? el('p', { class: 'muted' }, tr('The margin prints {0}, a misprint. The year here follows the year of the world beside it, {1}.', e.m, e.w))
          : e.m ? el('p', { class: 'muted' }, tr('The source has:'), ' ', el('span', data(), e.m)) : null,
        e.n ? el('p', { class: 'muted', ...data() }, e.n) : null,
        e.v?.length ? el('div', {}, el('h3', {}, tr('In the Bible')), el('p', { class: 'chips' }, ...e.v.map((s) => {
          const r = parseOsis(s);
          return el('button', { class: 'btn', type: 'button', onclick: () => ctx.goto(r) }, fmtRef(r));
        }))) : null,
        links.length ? el('div', {}, el('h3', {}, tr('Read more')), el('ul', {}, ...links)) : null,
        SOURCES[e.q || e.k] ? el('p', { class: 'muted' }, tr('Source:'), ' ', el('span', data(), `${SOURCES[e.q || e.k]}${volume ? `, vol. ${volume}` : ''}`)) : null,
        el('p', { class: 'chips' }, step(-1, tr('‹ Earlier')), step(1, tr('Later ›'))));
      if (scroll) reveal();
    }

    // ---- lists of events
    const chronology = (e) => !NAMES[e.k] || e.k === 'creation' || e.k === 'edition'; // lines of one colour: the name says which
    const row = (e, inside) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => select(e, inside) }, el('span', { class: 'tldot', dataset: { k: e.k } }), date(e), ' ', el('span', data(), e.t), chronology(e) ? el('span', { class: 'muted' }, ` · ${nameOf(e.k)}`) : null));
    function showMore(some) {
      fill(detail, el('p', {}, el('strong', {}, trn(some.length, '{0} more event here', '{0} more events here', num(some.length)))), el('ul', { class: 'tlrows' }, ...some.map((e) => row(e, true))));
      reveal();
    }
    const typedYear = () => parseYear(input.value, [[(n) => tr('{0} BC', n), true], [(n) => tr('AD {0}', n), false]]);
    function showList() {
      if (!events) return;
      const q = input.value.trim();
      const y = typedYear();
      // A search looks on the hidden lines too; opening such an event shows its line.
      found = y != null ? events.filter((e) => e.y === y) : q ? findEvents(events, q, norm) : events.filter(visible);
      const rows = el('ul', { class: 'tlrows' });
      const more = el('button', { class: 'btn', type: 'button', onclick: () => page() }, tr('Show more'));
      const page = () => { rows.append(...found.slice(shown, shown + PAGE).map((e) => row(e, true))); shown = Math.min(found.length, shown + PAGE); more.hidden = shown >= found.length; };
      shown = 0;
      page();
      fill(list, el('p', { class: 'muted', role: 'status' }, found.length ? trn(found.length, '{0} event', '{0} events', num(found.length)) : tr('No event found.')),
        y != null ? el('p', {}, el('button', { class: 'btn', type: 'submit', onclick: () => { input.value = ''; showLine(); centre(y); } }, tr('Go to {0}', year(y)))) : null, rows, more);
      list.hidden = false;
      view.hidden = true;
      detail.hidden = true;
      asList.setAttribute('aria-pressed', 'true');
    }
    function showLine() {
      list.hidden = true;
      view.hidden = false;
      detail.hidden = false;
      asList.setAttribute('aria-pressed', 'false');
      build();
    }
    function markChapter() {
      const r = ctx.passage();
      here = new Set(r ? inChapter(events, r.b, r.c) : []);
    }
    function showChapter() {
      if (!events) return;
      markChapter();
      const some = [...here].filter(visible);
      if (some.length === 1) { select(some[0], true); return; }
      if (!list.hidden) { input.value = ''; showLine(); }
      if (some.length) centre(some[0].y);
      const r = ctx.passage();
      const name = fmtRef({ b: r.b, c: r.c });
      fill(detail, el('p', {}, el('strong', {}, some.length ? tr('In {0}', name) : tr('The timeline has no event for {0}.', name))), el('ul', { class: 'tlrows' }, ...some.map((e) => row(e, true))));
      reveal();
    }

    const unShow = bus.on('timeline:show', (t) => { const e = t.item === item.id && byId?.get(t.id); if (e) select(e, true); });

    getTimeline(item.id).then(async (rows) => {
      if (rows.some((e) => e.a)) sources = await getTimelineSources(item.id).catch(() => ({}));
      if (gone) return;
      events = rows;
      byId = new Map(rows.map((e) => [e.i, e]));
      range = extent(rows);
      jump.append(el('option', { value: '' }, tr('Go to…')), ...TRACKS.map((k) => el('optgroup', { label: nameOf(k) },
        ...rows.filter((e) => e.k === k && e.p === 0).map((e) => el('option', { value: e.i, ...data() }, `${span(e)}: ${e.t.length > 60 ? `${e.t.slice(0, 57)}…` : e.t}`)))));
      markChapter();
      if (at.y == null) { // near what is being read, else the birth of Christ
        const r = ctx.passage();
        at.y = (r && nearChapter(rows, r.b, r.c))?.y ?? 0;
      }
      build();
      const e = byId.get(at.id);
      if (e) showDetail(e, false);
    }, () => fill(detail, el('p', { class: 'muted' }, tr('This page could not be loaded.'))));

    return {
      refresh() {
        if (!events) return;
        markChapter();
        for (const n of nodes.values()) if (n.dataset.id) n.classList.toggle('here', here.has(byId.get(n.dataset.id)));
      },
      destroy() { gone = true; unShow(); clearTimeout(saving); cancelAnimationFrame(frame); sizes.disconnect(); window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', drop); },
    };
  },
};
