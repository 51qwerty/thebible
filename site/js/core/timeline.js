// The timeline's arithmetic (viewers/timeline.js draws it). Years count as in the data: 1 is AD 1, 0 is 1 BC, -1 is 2 BC,
// so that a year is always the same width and there is no hole where "year 0" would be.
import { eraYear } from './people.js';

// The lines from top to bottom, { id, name, on }: `on` is what is shown until the reader chooses.
export const tracksOf = (item) => item.tracks ?? ['bible', 'empire', 'world', 'church'].map((id) => ({ id, name: id, on: 1 }));
export const ZOOMS = [0.15, 0.3, 0.6, 1.2, 2.5, 5, 10, 20, 40, 80]; // pixels for one year
const STEPS = [1, 5, 10, 25, 50, 100, 250, 500, 1000];

export const isoYear = (n, bc) => (bc ? 1 - n : n);

// The years the line runs over, with some room at both ends.
export function extent(events) {
  let from = Infinity;
  let to = -Infinity;
  for (const e of events) { from = Math.min(from, e.y); to = Math.max(to, e.e ?? e.y); }
  return [from - 20, to + 40];
}

// Years to mark on the axis between two years: round numbers in both eras, at least `room` pixels apart, and AD 1.
export function ticks(from, to, ppy, room = 90) {
  const step = STEPS.find((s) => s * ppy >= room) ?? STEPS.at(-1);
  const out = [];
  for (let n = Math.floor((1 - from) / step) * step; n >= step; n -= step) if (1 - n <= to) out.push(1 - n);
  if (from <= 1 && to >= 1) out.push(1);
  for (let n = step === 1 ? 2 : step; n <= to; n += step) if (n >= from) out.push(n);
  return out.filter((y) => y === 1 || (Math.abs(y - 1) * ppy >= room * 0.6));
}

// Where a new piece fits in a lane kept in order of x: the index to put it at, or -1.
function slot(lane, x, w, gap) {
  let lo = 0;
  let hi = lane.length;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (lane[mid].x < x) lo = mid + 1; else hi = mid; }
  const before = lane[lo - 1];
  const after = lane[lo];
  return (before && before.x + before.w + gap > x) || (after && x + w + gap > after.x) ? -1 : lo;
}

// Events of one track in lanes. The more important ones (p) are placed first; those that find no room are gathered in
// groups `cell` pixels wide. An event with a length is as wide as its years when that is more than its words need.
export function layout(events, { from, ppy, lanes, width, gap = 4, cell = 56 }) {
  const rows = Array.from({ length: lanes }, () => []);
  const placed = [];
  const cells = new Map();
  for (const e of events.slice().sort((a, b) => (a.p ?? 2) - (b.p ?? 2) || a.y - b.y)) {
    const x = (e.y - from) * ppy;
    const span = e.e == null ? 0 : (e.e - e.y + 1) * ppy;
    const w = Math.max(width(e), span);
    const box = { e, x, w, band: span >= width(e) };
    const lane = rows.findIndex((r) => { const at = slot(r, x, w, gap); if (at >= 0) r.splice(at, 0, box); return at >= 0; });
    if (lane >= 0) { box.lane = lane; placed.push(box); continue; }
    const c = Math.floor(x / cell);
    if (!cells.has(c)) cells.set(c, { x: c * cell, w: cell, list: [] });
    cells.get(c).list.push(e);
  }
  placed.sort((a, b) => a.x - b.x || a.lane - b.lane);
  const more = [...cells.values()].sort((a, b) => a.x - b.x);
  for (const m of more) m.list.sort((a, b) => a.y - b.y);
  return { placed, more };
}

// The events told in a chapter. A run of verses is "Gen.2.4-Gen.3.24" or one verse, always inside one book.
export function inChapter(events, b, c) {
  const has = (run) => {
    const [first, last = first] = run.split('-').map((r) => r.split('.'));
    return first[0] === b && +first[1] <= c && c <= +last[1];
  };
  return events.filter((e) => e.v?.some(has));
}

// The event to start at for a chapter: one told in it, else in the nearest chapter of the book before it, else after it.
export function nearChapter(events, b, c) {
  const chapters = [...new Set(events.flatMap((e) => (e.v || []).map((s) => s.split('.')).filter((r) => r[0] === b).map((r) => +r[1])))];
  const n = Math.max(...chapters.filter((x) => x <= c));
  return inChapter(events, b, c)[0] ?? (chapters.length ? inChapter(events, b, Number.isFinite(n) ? n : Math.min(...chapters))[0] : undefined);
}

// A typed year, "586 BC", "AD 70" or "325", as the data counts it, or null. `forms` are other ways to write an era, as
// functions of the number: [(n) => 'text', isBC].
export function parseYear(text, forms = []) {
  const s = String(text).normalize('NFKC').replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 0x660).toLowerCase().trim();
  const n = +(/\d+/.exec(s)?.[0] || 0);
  if (!n || n > 9999) return null;
  const bare = (x) => x.normalize('NFKC').toLowerCase().replace(/[\s.\u2066-\u2069]/g, '');
  const q = bare(s);
  if (q === `${n}bc` || q === `bc${n}` || q === `${n}bce`) return isoYear(n, true);
  if (q === String(n) || q === `ad${n}` || q === `${n}ad` || q === `${n}ce`) return n;
  const own = forms.find(([form]) => bare(form(n)) === q);
  return own ? isoYear(n, own[1]) : null;
}

// The translations and printed texts that were made from an entry.
export const madeFrom = (events, id) => events.filter((e) => e.r?.includes(id));

// Events whose words hold every word of the search, in order of time.
export function findEvents(events, query, fold) {
  const words = fold(query).split(/\s+/).filter(Boolean);
  return events.filter((e) => { const t = fold(e.t); return words.every((w) => t.includes(w)); });
}

export { eraYear };
