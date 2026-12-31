// From a verse or a topic to what else the site holds on it: who cites it, the sermons on it, its people, its events and
// its manuscripts. Only names, titles, headings and dates the sources give are shown.
import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { item, itemsOf, getJoined, getPeopleIndex, getPeopleChapters, getPerson, getTimeline } from '../core/data.js';
import { fmtRef } from '../core/refs.js';
import { mineFirst } from '../core/lang.js';
import { sermonsOn, sermonTitles } from '../viewers/sermons.js';
import { tr, msg, num, textAttrs } from '../core/i18n.js';

const PAGE = 20;

// A list in a dialog. `sections` is [[title, [[label, note, go]]]]; a section shows its first rows and offers the rest.
export function showList(title, sections) {
  const d = el('dialog', { class: 'joined' });
  const part = ([name, rows]) => {
    const list = el('ul', { class: 'plist' });
    const more = el('button', { class: 'btn', type: 'button', onclick: () => page() });
    let shown = 0;
    function page() {
      list.append(...rows.slice(shown, shown + PAGE).map(([label, note, go]) => el('li', {},
        el('button', { class: 'link', type: 'button', onclick: () => { d.close(); go(); } }, label),
        note ? el('span', { class: 'muted' }, ` ${note}`) : null)));
      shown = Math.min(rows.length, shown + PAGE);
      more.hidden = shown >= rows.length;
      more.textContent = tr('Show {0} more', num(Math.min(PAGE, rows.length - shown)));
    }
    page();
    return el('section', {}, el('h4', {}, `${name} (${num(rows.length)})`), list, more);
  };
  d.append(el('h3', {}, title), ...sections.map(part), el('button', { class: 'btn', type: 'button', onclick: () => d.close() }, tr('Close')));
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
}

// ---- "Cited in": confessions and catechisms first, then theology, then the church fathers
const KINDS = [msg('Confessions and catechisms'), msg('Theology'), msg('Church fathers')];

export async function citedIn(b, c, v) {
  const data = await getJoined(`cited/${b}`);
  const hits = (data?.v[`${c}.${v}`] || []).map((i) => data.p[i]).filter(([id]) => item(id));
  return hits.length ? hits : null;
}

export function showCited(open, ref, hits) {
  const go = ([id, where]) => () => {
    if (typeof where === 'string') { open(id); bus.emit('guide:open', { item: id, page: where }); return; }
    const [w, b, division] = where;
    open(id, { at: { w, l: 'en', b } });
    bus.emit('background:open', { item: id, w, b, c: division });
  };
  showList(tr('Cited in: {0}', fmtRef(ref)), KINDS.map((name, kind) => [tr(name), hits.filter((h) => h[3] === kind)
    .map((h) => [h[2], item(h[0]).short || item(h[0]).name, go(h)])]).filter(([, rows]) => rows.length));
}

// ---- one list of the sermons on a passage, or on several, the reader's language first
export async function sermonSections(open, refs) {
  const sections = await Promise.all(mineFirst(itemsOf('sermon')).map(async (it) => {
    try {
      const ids = [...new Set((await Promise.all(refs.map((r) => sermonsOn(it, r)))).flat())];
      if (!ids.length) return null;
      const titles = await sermonTitles(it, ids);
      return [it.short || it.name, titles.map(([id, title, at]) => [title, at, () => { open(it.id); bus.emit('sermonRead', { id: it.id, sermon: id }); }])];
    } catch { return null; } // offline and not yet stored
  }));
  return sections.filter(Boolean);
}

// ---- the people named in a verse, the events the timeline ties to it, the manuscripts that have it
export async function peopleIn(b, c, v) {
  const it = itemsOf('people')[0];
  if (!it) return null;
  const here = (await getPeopleChapters(it.id))[b]?.[c] || [];
  const records = await Promise.all(here.map((n) => getPerson(it.id, n)));
  const rows = await getPeopleIndex(it.id);
  const ref = `${b}.${c}.${v}`;
  const found = records.map((r, i) => (r?.v?.includes(ref) ? [rows[here[i]][0], r.x] : null)).filter(Boolean);
  return found.length ? { it, found } : null;
}

// "Gen.11.26-Gen.11.27", "Gen.12", "Gen.12.4": does it take in chapter c, verse v of book b?
export function covers(range, b, c, v) {
  const [from, to = from] = range.split('-').map((s) => s.split('.'));
  if (from[0] !== b || from.length < 3) return false;
  const n = c * 1000 + v;
  const end = to.length === 1 ? +from[1] * 1000 + +to[0] : +to[1] * 1000 + +(to[2] ?? 999);
  return n >= +from[1] * 1000 + +from[2] && n <= end;
}

export async function eventsOn(b, c, v) {
  const it = itemsOf('timeline')[0];
  if (!it) return null;
  const found = (await getTimeline(it.id)).filter((e) => e.v?.some((s) => covers(s, b, c, v)));
  return found.length ? { it, found } : null;
}

export async function manuscriptsOf(b, c, v) {
  const data = await getJoined(`manuscripts/${b}`);
  const verse = (data?.v[`${c}.${v}`] || []).filter((id) => item(id));
  const chapter = (data?.c[c] || []).filter((id) => item(id) && !verse.includes(id));
  return verse.length || chapter.length ? { verse, chapter } : null;
}

// ---- manuscript sigla: the name and date the timeline gives
export const getSigla = () => getJoined('sigla');
export const own = (text) => el('span', textAttrs('en'), text);
