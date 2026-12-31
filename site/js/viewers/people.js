import * as bus from '../core/bus.js';
// The who's who (scripts/people.py): find a person, see their family tree and the verses that name them.
// Names, other names, places and groups are the source's (Theographic Bible Metadata) and are not translated.
import { el, norm, fill } from '../core/dom.js';
import { getPeopleIndex, getPeopleChapters, getPerson, itemsOf } from '../core/data.js';
import { parseOsis, fmtRef } from '../core/refs.js';
import { eraYear, findPeople, sharedNames, fatherLine } from '../core/people.js';
import { refList } from '../ui/reflist.js';
import { defaultText } from '../ui/versions.js';
import { tr, trn, textAttrs } from '../core/i18n.js';

const PAGE = 60;
const data = () => textAttrs('en'); // the source's words are English

export default {
  mount(ctx) {
    const { host, bar, item } = ctx;
    let rows = null;
    let shared = new Set();
    let chapters = null;
    let at = ctx.pane.cfg.person ?? null; // lookup id of the person shown
    const trail = [];
    let found = [];
    let shown = 0;
    let seq = 0;
    const person = (n) => getPerson(item.id, n);
    const version = () => defaultText(itemsOf('bible', 'translation'))?.id;

    const input = el('input', { type: 'search', placeholder: tr('Find a person'), 'aria-label': tr('Find a person'), autocomplete: 'off', oninput: () => showList() });
    const here = el('input', { type: 'checkbox', onchange: () => showList() });
    const back = el('button', { class: 'btn', type: 'button', hidden: true, onclick: () => { const n = trail.pop(); if (n == null) showList(); else show(n, false); } }, tr('Back'));
    // Not class "searchbar": the phone layout hides that in half height, and finding a person is what this panel is for.
    bar.append(el('form', { class: 'chips peoplebar', onsubmit: async (e) => { e.preventDefault(); await showList(); if (found.length) show(found[0]); } },
      input, el('label', { class: 'tog' }, here, tr('Only this chapter'))));

    const out = el('div', { class: 'ws people' });
    const list = el('ul', { class: 'plist' });
    const count = el('p', { class: 'muted' });
    const more = el('button', { class: 'btn', type: 'button', hidden: true, onclick: () => page() }, tr('Show more'));
    const credit = el('p', { class: 'muted', ...data() }, `${item.attribution} ${item.license}`);
    host.append(back, out, count, list, more, credit);

    // Who is meant, where the name alone does not say: the father, else the first verse that names them.
    function which(n) {
      const [title, , , , father, first, sex, name] = rows[n];
      if (!shared.has(name) || title !== name) return '';
      if (father != null) return sex === 'F' ? tr('daughter of {0}', rows[father][0]) : tr('son of {0}', rows[father][0]);
      return first ? fmtRef(parseOsis(first)) : '';
    }
    function chip(n, note) {
      const hint = which(n);
      return el('li', {}, note ? el('span', { class: 'rel' }, note) : null,
        el('button', { class: 'who', type: 'button', onclick: () => show(n) }, el('span', data(), rows[n][0]),
          hint ? el('span', { class: 'hint' }, hint) : null));
    }

    function page() {
      const next = found.slice(shown, shown + PAGE);
      shown += next.length;
      list.append(...next.map((n) => {
        const hint = which(n);
        return el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => show(n) }, el('span', data(), rows[n][0])),
          hint ? el('span', { class: 'muted' }, ` ${hint}`) : null);
      }));
      more.hidden = shown >= found.length;
    }
    async function inChapter() {
      chapters ||= await getPeopleChapters(item.id);
      const c = ctx.passage();
      return new Set(chapters[c.b]?.[c.c] || []);
    }
    async function showList() {
      const my = ++seq;
      if (!rows) return;
      let only = null;
      try { if (here.checked) only = await inChapter(); } catch { if (my === seq) failed(); return; }
      if (my !== seq) return;
      at = null;
      delete ctx.pane.cfg.person;
      ctx.save();
      trail.length = 0;
      back.hidden = true;
      out.replaceChildren();
      found = findPeople(rows, input.value, norm, only);
      count.textContent = found.length ? trn(found.length, '{0} person, the most often named first', '{0} people, the most often named first', found.length) : tr('No one found.');
      shown = 0;
      list.replaceChildren();
      page();
    }
    const failed = () => fill(out, el('p', { class: 'muted' }, tr('This page could not be loaded.')));

    const year = (iso) => { const [y, bc] = eraYear(iso); return bc ? tr('{0} BC', y) : tr('AD {0}', y); };
    function born(label, y, places) {
      if (!y && !places?.length) return null;
      return el('p', {}, el('strong', {}, label), ' ', y ? year(y) : null, y && places?.length ? ' · ' : null,
        places?.length ? el('span', data(), places.join(', ')) : null);
    }
    const word = (n, male, female, either) => (rows[n][6] === 'M' ? male : rows[n][6] === 'F' ? female : either);

    // A child, with their own children behind a disclosure, so the tree can be followed down on any screen.
    function child(n, rel) {
      const li = chip(n, rel);
      const d = el('details', {}, el('summary', {}, tr('Their children')));
      d.addEventListener('toggle', async () => {
        if (!d.open || d.childElementCount > 1) return;
        const r = await person(n).catch(() => null);
        if (d.childElementCount > 1) return;
        d.append(el('ul', { class: 'tree' }, ...(r?.c || []).map((c) => child(c, childWord(r, c)))));
      });
      person(n).then((r) => { if (r?.c?.length) li.append(d); }, () => {});
      return li;
    }
    const childWord = (parent, c) => (parent.lc?.includes(c)
      ? word(c, tr('Son (legal father)'), tr('Daughter (legal father)'), tr('Child (legal father)'))
      : word(c, tr('Son'), tr('Daughter'), tr('Child')));

    const level = (title, items, cls = '') => (items.length ? el('div', { class: `gen ${cls}` }, el('h4', {}, title), el('ul', {}, ...items)) : null);

    async function tree(n, r) {
      const parents = [
        ...(r.f || []).map((x) => ({ n: x, rel: r.lf?.[0] === x ? tr('Legal father') : tr('Father') })),
        ...(r.mo || []).map((x) => ({ n: x, rel: tr('Mother') })),
      ];
      const grand = [];
      for (const p of parents) {
        const q = await person(p.n);
        for (const x of [...(q?.f || []), ...(q?.mo || [])]) {
          grand.push(chip(x, tr('{0} of {1}', q.f?.includes(x) ? (q.lf?.[0] === x ? tr('Legal father') : tr('Father')) : tr('Mother'), rows[p.n][0])));
        }
      }
      const sibling = (x) => chip(x, word(x, tr('Brother'), tr('Sister'), tr('Sibling')));
      const half = (x) => chip(x, word(x, tr('Half-brother'), tr('Half-sister'), tr('Half-sibling')));
      const line = el('details', { class: 'line' }, el('summary', {}, tr('Line of fathers')));
      line.addEventListener('toggle', async () => {
        if (!line.open || line.childElementCount > 1) return;
        const up = await fatherLine(n, person).catch(() => []);
        if (line.childElementCount > 1) return;
        line.append(el('ol', {}, ...up.map((x) => chip(x.n, x.legal ? tr('Legal father') : null))));
      });
      return el('div', { class: 'family' },
        r.f?.length ? line : null,
        level(tr('Grandparents'), grand),
        level(tr('Parents'), parents.map((p) => chip(p.n, p.rel))),
        el('div', { class: 'gen self' }, el('ul', {},
          el('li', {}, el('span', { class: 'who on', ...data() }, r.t)),
          ...(r.p || []).map((x) => chip(x, tr('Partner'))))),
        level(tr('Children'), (r.c || []).map((c) => child(c, childWord(r, c)))),
        level(tr('Brothers and sisters'), [...(r.s || []).map(sibling), ...(r.hf || []).map(half), ...(r.hm || []).map(half)], 'side'));
    }

    // Matthew 1 and Luke on the birth of Jesus, where the source says only "father".
    function legal(r) {
      const refs = r.lf?.[1];
      if (!refs) return null;
      return el('p', { class: 'basis' }, tr('The data lists {0} as father. On the virgin birth, read:', rows[r.lf[0]][0]), ' ',
        ...refs.flatMap((s, i) => {
          const ref = parseOsis(s);
          return [i ? '; ' : null, el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(ref) }, fmtRef(ref))];
        }));
    }

    async function show(n, remember = true) {
      const my = ++seq;
      let r;
      let family;
      try {
        r = await person(n);
        family = await tree(n, r);
      } catch { if (my === seq) failed(); return; }
      if (my !== seq) return;
      if (remember && at != null) trail.push(rows.findIndex((x) => x[1] === at));
      at = r.x;
      ctx.pane.cfg.person = at;
      ctx.save();
      back.hidden = false;
      count.textContent = '';
      list.replaceChildren();
      more.hidden = true;
      const verses = el('details', { class: 'verses' }, el('summary', {}, trn((r.v || []).length, 'Named in {0} verse', 'Named in {0} verses', (r.v || []).length)));
      verses.addEventListener('toggle', () => {
        if (verses.open && verses.childElementCount === 1) verses.append(refList(r.v || [], { layer: version, onOpen: (ref) => ctx.goto(ref) }));
      });
      fill(out,
        el('h2', data(), r.t),
        r.a ? el('p', {}, el('strong', {}, tr('Also called:')), ' ', el('span', data(), r.a.split(',').join(', '))) : null,
        born(tr('Born:'), r.b, r.bp), born(tr('Died:'), r.d, r.dp),
        r.m ? el('p', {}, el('strong', {}, tr('Groups:')), ' ', el('span', data(), r.m.join(', '))) : null,
        legal(r),
        (r.v || []).length ? verses : null,
        el('h3', {}, tr('Family tree')),
        r.f || r.mo || r.p || r.c || r.s || r.hf || r.hm ? family : el('p', { class: 'muted' }, tr('The data names no family.')));
      host.scrollTop = 0;
    }

    const un = bus.on('person:show', (t) => { if (t.item !== item.id || !rows) return; const n = rows.findIndex((r) => r[1] === t.person); if (n >= 0) show(n); });
    getPeopleIndex(item.id).then((index) => {
      rows = index;
      shared = sharedNames(rows);
      const n = at == null ? -1 : rows.findIndex((r) => r[1] === at);
      at = null;
      if (n < 0) showList(); else show(n);
    }, failed);
    return { refresh() { if (rows && here.checked && at == null) showList(); }, destroy() { seq++; un(); } };
  },
};
