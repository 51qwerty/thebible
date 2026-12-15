// Which journey segments, events and places belong to a book or chapter. Pure functions: no DOM, so Node can test them.
//
// A run is an OSIS string "Matt.4.12" or a range "Matt.4.12-Matt.4.13" (data/map/<id>/journeys.json).
// A scope is { b } for a book or { b, c } for a chapter. `order` maps a book id to its position in the canon.

const KEY = /^(\w+)\.(\d+)\.(\d+)$/;

export function parseRun(run, order) {
  const [a, z = a] = run.split('-');
  const ma = KEY.exec(a);
  const mz = KEY.exec(z);
  if (!ma || !mz || !(ma[1] in order) || !(mz[1] in order)) return null;
  return [[order[ma[1]], +ma[2], +ma[3]], [order[mz[1]], +mz[2], +mz[3]]];
}

const cmp = (x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2];

// The two ends of a scope, widened by `margin` chapters on each side for a chapter scope.
function span(scope, order, margin = 0) {
  const b = order[scope.b];
  if (b === undefined) return null;
  if (scope.c === undefined) return [[b, 0, 0], [b, 1e6, 1e6]];
  return [[b, Math.max(0, scope.c - margin), 0], [b, scope.c + margin, 1e6]];
}

export function overlaps(runs, scope, order, margin = 0) {
  const s = span(scope, order, margin);
  if (!s) return false;
  return (runs || []).some((r) => {
    const p = parseRun(r, order);
    return p && cmp(p[0], s[1]) <= 0 && cmp(s[0], p[1]) <= 0;
  });
}

// 'in': a run lies inside the scope; 'near': only within one chapter either side (chapters only).
export const where = (runs, scope, order) => (overlaps(runs, scope, order) ? 'in' : scope.c !== undefined && overlaps(runs, scope, order, 1) ? 'near' : null);

// The route's segments that fall in or near the scope, in the route's own order: [{ seg, near }].
export function segmentsIn(route, scope, order) {
  const out = [];
  for (const seg of route.segs || []) {
    const w = where(seg.r, scope, order);
    if (w) out.push({ seg, near: w === 'near' });
  }
  return out;
}

export const eventsIn = (events, scope, order) => events.filter((e) => where(e.r, scope, order) === 'in');

// Places named in the scope, in the order they are first named: the "order of mention" path.
// It is the text's order only, not a verified itinerary. place.refs are single verses "Matt.4.12".
export function mentionOrder(places, scope, order) {
  const s = span(scope, order);
  if (!s) return [];
  const first = [];
  for (const p of places) {
    let best = null;
    for (const r of p.refs || []) {
      const m = KEY.exec(r);
      if (!m || !(m[1] in order)) continue;
      const k = [order[m[1]], +m[2], +m[3]];
      if (cmp(k, s[0]) >= 0 && cmp(k, s[1]) <= 0 && (!best || cmp(k, best) < 0)) best = k;
    }
    if (best) first.push([best, p]);
  }
  return first.sort((a, b) => cmp(a[0], b[0])).map((x) => x[1]);
}
