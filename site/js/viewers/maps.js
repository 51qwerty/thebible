import { el } from '../core/dom.js';
import { getPlaces, getJourneys, getRegion, itemsOf } from '../core/data.js';
import { segmentsIn, mentionOrder } from '../core/routes.js';
import { refList } from '../ui/reflist.js';
import * as bus from '../core/bus.js';
import { googleMapsUrl, osmUrl } from '../core/placeindex.js';
import { fmtRef, parseOsis, books } from '../core/refs.js';
import { ownText } from '../ui/versions.js';
import { tr, trn, trx, textAttrs } from '../core/i18n.js';

const NS = 'http://www.w3.org/2000/svg';
const s = (tag, a = {}, ...kids) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(a)) {
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
  }
  n.append(...kids);
  return n;
};
const LIST = 80; // places listed at once; the rest are reached by searching or zooming
const COLORS = { jesus: '#1b5e9e', paul1: '#b3261e', paul2: '#7b3fa0', paul3: '#1f7a3f', paul4: '#b7791f' };
const names = (p) => [p.name, ...(p.alt || [])];

// An SVG basemap is drawn as part of the map, not as a picture of one: inside an <image> its lines keep their width in
// degrees, not on screen, so zooming in turns coasts and rivers into wide bands. Only its shapes are taken over (class
// and path), and app.css colors them. Null when it cannot be read; the picture is then used as before.
async function shapes(url) {
  try {
    const r = await fetch(url);
    if (!r.ok) return null;
    const doc = new DOMParser().parseFromString(await r.text(), 'image/svg+xml');
    const view = doc.documentElement.getAttribute('viewBox')?.split(/\s+/).map(Number);
    const parts = [...doc.querySelectorAll('rect[class], path[class]')];
    if (!view || view.length !== 4 || !parts.length) return null;
    return { w: view[2], h: view[3], parts: parts.map((x) => s(x.tagName, Object.fromEntries(['class', 'd', 'width', 'height', 'fill-rule']
      .filter((k) => x.hasAttribute(k)).map((k) => [k, x.getAttribute(k)])))) };
  } catch { return null; }
}
const usedId = (p) => p.ids?.find((x) => x.use); // the OpenBible identification the marker is drawn from
const hint = (p) => {
  const u = usedId(p);
  const what = u ? trn(p.ids.length, '{0}: source score {1}; {2} proposed identification', '{0}: source score {1}; {2} proposed identifications', p.name, u.s, p.ids.length) : p.name;
  return p.unsure ? tr('{0}; position uncertain', what) : what;
};

// The source's proposals and scores. The quoted words are from the source's readme.
function proposalNotes(p) {
  const u = usedId(p);
  if (!u) return [el('p', { class: 'muted' }, tr('Theographic Bible Metadata: one position, no score.'))];
  const n = p.ids.length;
  return [
    el('p', {}, el('strong', {}, p.unsure ? tr('Uncertain position. ') : ''), tr('Marker: {0} (source score {1}).', u.at || u.d, u.s),
      p.ids[0].s > u.s ? ` ${tr('A higher-scored proposal has no position in the data.')}` : ''),
    el('details', { open: n > 1 && n <= 6 }, el('summary', {}, trn(n, '{0} proposed identification', '{0} proposed identifications', n)),
      el('ol', {}, ...p.ids.map((x) => el('li', {}, tr('{0}: score {1}', x.d, x.s), x.use ? el('strong', {}, ` ${tr('(marker)')}`) : null,
        x.to ? el('div', { class: 'muted' }, trn(x.to.length, 'Location in the source: {0}', 'Locations in the source: {0}', x.to.join('; '))) : null))),
      el('p', { class: 'muted' }, tr('Score: OpenBible.info time_total (CC BY 4.0). Its documentation: “best viewed as a fraction of 1000, where 1000 represents very high confidence”. Published opinion, not archaeological proof.'))),
  ];
}

// Which places get a name on the map: the most important first, and none that would cover another name.
// `ranked` is [place, x, y]; u is one seventieth of the width shown.
export function labelled(ranked, u) {
  const boxes = [];
  const out = new Set();
  for (const [p, x, y] of ranked) {
    const b = [x + u, y - u * 0.8, x + u + p.name.length * u * 0.8, y + u * 0.8];
    if (boxes.some((o) => b[0] < o[2] && o[0] < b[2] && b[1] < o[3] && o[1] < b[3])) continue;
    boxes.push(b);
    out.add(p);
  }
  return out;
}

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const it = ctx.item;
    const [S, W, N, E] = it.bounds || [26, 10, 44, 50];
    const k = Math.cos((((S + N) / 2) * Math.PI) / 180);
    const X = (lon) => (lon - W) * k;
    const Y = (lat) => N - lat;
    const full = { x: 0, y: 0, w: (E - W) * k, h: N - S };
    let vb = { ...full };
    let places = [];
    let sel = null;
    let here = false;
    let q = '';
    let foc = null; // { ids: Set, ref } when opened from a verse or chapter in the Bible text
    let jr = { events: [], routes: [] }; // journeys.json: Theographic events and routes
    let route = null; // a route chosen from the list, shown whole
    let showMention = false; // the order-of-mention path
    let showRegions = false;
    const regions = new Map(); // OpenBible outline files already fetched
    let pending = null;
    let base = null; // the basemap's shapes, once read
    const order = Object.fromEntries(books().map((b, i) => [b.id, i]));
    const byId = new Map();
    const scopeOf = () => foc?.scope || null;
    // Segments to draw: those of every route that lie in or near the chapter or book, else the chosen route whole.
    const active = () => {
      const sc = scopeOf();
      const rs = sc ? jr.routes : route ? [route] : [];
      return rs.map((r) => ({ r, items: sc ? segmentsIn(r, sc, order) : (r.segs || []).map((seg) => ({ seg, near: false })) })).filter((x) => x.items.length);
    };
    // Coordinates of a segment's two ends [[lon, lat, name], ...] or the source's drawn line for Paul
    const ends = (r, seg) => {
      if (r.kind === 'lines') return r.lines[seg.line].map(([lo, la]) => [lo, la]);
      return [seg.from, seg.to].map((id) => byId.get(id)).filter(Boolean).map((p) => [p.lon, p.lat]);
    };
    const nameOf = (r, x) => (r.kind === 'lines' ? x : byId.get(x)?.name) || tr('a place not on this map');
    // A derived route pairs places in the order the text mentions them: do not word it as a journey from one to the other.
    const segText = (r, seg) => (r.derived ? tr('{0}, then {1}', nameOf(r, seg.from), nameOf(r, seg.to)) : tr('{0} to {1}', nameOf(r, seg.from), nameOf(r, seg.to)));
    const runText = (rs) => {
      const [a, z] = (rs[0] || '').split('-');
      return a ? fmtRef(parseOsis(a)) + (z ? `–${fmtRef(parseOsis(z))}` : '') + (rs.length > 1 ? ` +${rs.length - 1}` : '') : '';
    };
    const bbox = (pts) => pts.reduce((b, [lo, la]) => [Math.min(b[0], la), Math.min(b[1], lo), Math.max(b[2], la), Math.max(b[3], lo)], [90, 180, -90, -180]);
    const fitTo = ([s0, w0, n0, e0]) => {
      const pw = Math.max((e0 - w0) * k * 1.3, full.w / 40);
      const ph = Math.max((n0 - s0) * 1.3, full.h / 40);
      const sc = Math.min(1, Math.max(pw / full.w, ph / full.h));
      vb = { x: X((w0 + e0) / 2) - (full.w * sc) / 2, y: Y((s0 + n0) / 2) - (full.h * sc) / 2, w: full.w * sc, h: full.h * sc };
    };
    const focusOn = (d) => {
      if (!d?.ids?.length) return;
      foc = { ids: new Set(d.ids), ref: d.ref, scope: d.scope || (d.ref && d.ref.v === undefined ? { b: d.ref.b, c: d.ref.c } : null) };
      q = '';
      sel = null;
      described = undefined;
      const ps = places.filter((p) => foc.ids.has(p.id));
      const pts = ps.map((p) => [p.lon, p.lat]);
      for (const { r, items } of active()) for (const { seg, near } of items) if (!near) pts.push(...ends(r, seg));
      if (pts.length) fitTo(bbox(pts));
      if (showRegions) loadRegions().then(draw);
      draw();
    };
    const regionToggle = el('label', { class: 'tog', hidden: true }, el('input', { type: 'checkbox', onchange: async (e) => {
      showRegions = e.target.checked;
      if (showRegions) await loadRegions();
      described = undefined;
      draw();
    } }), tr('Region outlines'));
    const mentionToggle = el('label', { class: 'tog', hidden: true }, el('input', { type: 'checkbox', onchange: (e) => { showMention = e.target.checked; described = undefined; draw(); } }), tr('Order of mention'));
    const routeSel = el('select', { 'aria-label': tr('Show a journey'), onchange: (e) => {
      route = jr.routes.find((r) => r.id === e.target.value) || null;
      if (route) { const pts = route.segs.flatMap((sg) => ends(route, sg)); if (pts.length) fitTo(bbox(pts)); }
      described = undefined;
      draw();
    } }, el('option', { value: '' }, tr('No journey')));
    async function loadRegions() {
      const files = [...new Set(places.filter((p) => p.geo && (!foc || foc.ids.has(p.id))).map((p) => p.geo))].filter((f) => !regions.has(f));
      await Promise.all(files.slice(0, 40).map(async (f) => regions.set(f, await getRegion(it.id, f))));
    }

    const svg = s('svg', { class: 'map', role: 'img', 'aria-label': tr('Map: {0}', it.name) });
    const list = el('ul', { class: 'plist' });
    const info = el('div', { class: 'pinfo' });
    const count = el('p', { class: 'muted' });
    const zoom = (f, cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2) => {
      const w = Math.min(full.w, Math.max(full.w / 80, vb.w * f));
      const h = w * (full.h / full.w);
      vb = { x: Math.min(Math.max(cx - (cx - vb.x) * (w / vb.w), -full.w * 0.1), full.w * 1.1 - w), y: Math.min(Math.max(cy - (cy - vb.y) * (h / vb.h), -full.h * 0.1), full.h * 1.1 - h), w, h };
      draw();
    };
    bar.append(el('div', { class: 'searchbar' },
      el('input', { type: 'search', placeholder: tr('Find a place'), 'aria-label': tr('Find a place'), oninput: (e) => { q = e.target.value.toLowerCase(); draw(); } }),
      el('label', { class: 'tog' }, el('input', { type: 'checkbox', onchange: (e) => { here = e.target.checked; draw(); } }), tr('Only this chapter')),
      routeSel, regionToggle, mentionToggle,
      el('button', { class: 'btn', type: 'button', 'aria-label': tr('Zoom in'), onclick: () => zoom(0.6) }, '+'),
      el('button', { class: 'btn', type: 'button', 'aria-label': tr('Zoom out'), onclick: () => zoom(1.6) }, '−'),
      el('button', { class: 'btn', type: 'button', onclick: () => { vb = { ...full }; draw(); } }, tr('Reset'))));
    host.append(svg, el('p', { class: 'muted' }, tr('Hollow marker: uncertain position (score below 500, this site’s threshold, or a rough Theographic position).')), info, count, list);
    if (it.attribution) host.append(el('p', { class: 'muted' }, `${it.attribution} `, tr('Coastlines and lakes are modern and may differ from ancient ones.')));

    const inChapter = (p) => {
      const c = ctx.passage();
      return (p.refs || []).some((r) => r.startsWith(`${c.b}.${c.c}.`));
    };
    function pick(p) {
      sel = p;
      vb = { x: X(p.lon) - full.w / 16, y: Y(p.lat) - full.h / 16, w: full.w / 8, h: full.h / 8 };
      draw();
    }
    function draw() {
      const u = vb.w / 70;
      svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
      const shown = places.filter((p) => (!q || names(p).some((n) => n.toLowerCase().includes(q))) && (!here || inChapter(p)) && (!foc || foc.ids.has(p.id)));
      const parts = [];
      if (base) parts.push(base);
      else if (it.basemapUrl && !it.basemapUrl.split('?')[0].endsWith('.svg')) parts.push(s('image', { href: it.basemapUrl, x: 0, y: 0, width: full.w, height: full.h, preserveAspectRatio: 'none' }));
      for (let lon = Math.ceil(W / 5) * 5; lon <= E; lon += 5) {
        parts.push(s('line', { x1: X(lon), y1: 0, x2: X(lon), y2: full.h, class: 'grat' }), s('text', { x: X(lon) + u * 0.3, y: full.h - u * 0.5, class: 'glab', 'font-size': u * 1.1 }, `${lon}°E`));
      }
      for (let lat = Math.ceil(S / 5) * 5; lat <= N; lat += 5) {
        parts.push(s('line', { x1: 0, y1: Y(lat), x2: full.w, y2: Y(lat), class: 'grat' }), s('text', { x: u * 0.3, y: Y(lat) - u * 0.3, class: 'glab', 'font-size': u * 1.1 }, `${lat}°N`));
      }
      if (showRegions) {
        for (const p of places) {
          const g = p.geo && (!foc || foc.ids.has(p.id)) && regions.get(p.geo);
          if (!g) continue;
          for (const f of g.features || []) {
            const t = f.geometry?.type;
            const rings = t === 'Polygon' ? [f.geometry.coordinates] : t === 'MultiPolygon' ? f.geometry.coordinates : [];
            for (const poly of rings) {
              parts.push(s('path', { d: poly.map((ring) => `M${ring.map(([lo, la]) => `${X(lo)},${Y(la)}`).join('L')}Z`).join(''), class: 'area', style: 'fill:#8a5a00;stroke:#8a5a00;fill-opacity:.1', 'fill-rule': 'evenodd', 'stroke-width': u * 0.12 }, s('title', {}, tr('{0}: outline from OpenBible.info', p.name))));
            }
            if (t === 'LineString') parts.push(s('polyline', { points: f.geometry.coordinates.map(([lo, la]) => `${X(lo)},${Y(la)}`).join(' '), class: 'area', style: 'fill:none;stroke:#8a5a00', 'stroke-width': u * 0.2 }));
          }
        }
      }
      if (foc?.scope && showMention) {
        const mp = mentionOrder(places.filter((p) => foc.ids.has(p.id)), foc.scope, order);
        if (mp.length > 1) parts.push(s('polyline', { points: mp.map((p) => `${X(p.lon)},${Y(p.lat)}`).join(' '), class: 'route', style: 'stroke:#666', 'stroke-width': u * 0.2, 'stroke-dasharray': `${u * 0.3} ${u * 0.5}` }, s('title', {}, tr('Order of mention in the text, not a verified itinerary'))));
      }
      for (const { r, items } of active()) {
        const color = COLORS[r.id] || '#b3261e';
        const seen = new Set();
        items.forEach(({ seg, near }, i) => {
          const pts = ends(r, seg);
          if (pts.length < 2) return;
          parts.push(s('polyline', { points: pts.map(([lo, la]) => `${X(lo)},${Y(la)}`).join(' '), class: 'route', style: `stroke:${color};opacity:${near ? 0.4 : 1}`, 'stroke-width': u * 0.3, 'stroke-dasharray': r.derived ? `${u * 0.9} ${u * 0.5}` : '' }, s('title', {}, `${r.name}: ${segText(r, seg)} (${runText(seg.r)})`)));
          const [lo, la] = pts.at(-1);
          const [lo0, la0] = pts.at(-2);
          const ang = Math.atan2(-(la - la0), (lo - lo0) * k) * (180 / Math.PI); // an arrowhead at the end
          parts.push(s('path', { d: `M${-u * 0.9},${-u * 0.45}L0,0L${-u * 0.9},${u * 0.45}Z`, transform: `translate(${X(lo)},${Y(la)}) rotate(${ang})`, style: `fill:${color};opacity:${near ? 0.4 : 1}` }));
          if (!near) parts.push(s('text', { x: X(lo) + u * 0.5, y: Y(la) - u * 0.6, class: 'stl', 'font-size': u * 1, 'stroke-width': u * 0.35 }, String(i + 1)));
          seen.add(seg);
        });
        if (r.kind === 'lines') {
          const names = new Set(items.flatMap(({ seg }) => [seg.from, seg.to]));
          for (const st of r.stops.filter((x) => names.has(x.name))) parts.push(s('circle', { cx: X(st.lon), cy: Y(st.lat), r: u * 0.45, class: 'stop' }, s('title', {}, st.name)), s('text', { x: X(st.lon) + u * 0.7, y: Y(st.lat) - u * 0.4, class: 'stl', 'font-size': u * 1, 'stroke-width': u * 0.35 }, st.name));
        }
      }
      // The chosen place first, then this chapter's, then those the Bible names most often.
      const weight = (p) => (p === sel ? 2e6 : 0) + (inChapter(p) ? 1e6 : 0) + (p.refs?.length || 0);
      const ranked = [...shown].sort((a, b) => weight(b) - weight(a));
      const inView = ranked.map((p) => [p, X(p.lon), Y(p.lat)])
        .filter(([, x, y]) => x > vb.x - u * 8 && x < vb.x + vb.w && y > vb.y - u && y < vb.y + vb.h + u);
      const named = labelled(inView, u * 1.3);
      for (const [p, x, y] of inView.reverse()) { // drawn last is on top
        const cls = `pt${inChapter(p) ? ' here' : ''}${sel === p ? ' sel' : ''}${p.unsure ? ' unsure' : ''}`;
        parts.push(s('g', { class: cls, tabindex: named.has(p) ? 0 : -1, role: 'button', 'aria-label': hint(p), onclick: () => pick(p), onkeydown: (e) => { if (e.key === 'Enter') pick(p); } },
          s('title', {}, hint(p)), s('circle', { cx: x, cy: y, r: u * (named.has(p) ? 0.6 : 0.3) }),
          ...(named.has(p) ? [s('text', { x: x + u, y: y + u * 0.4, 'font-size': u * 1.4, 'stroke-width': u * 0.45 }, p.name)] : [])));
      }
      svg.replaceChildren(...parts);
      const listed = q || here ? shown : ranked.slice(0, LIST);
      list.replaceChildren(...listed.slice(0, LIST * 3).map((p) => el('li', {}, el('button', { class: `link${sel === p ? ' on' : ''}`, type: 'button', onclick: () => pick(p) }, p.name), p.unsure ? el('span', { class: 'badge' }, tr('uncertain')) : null, inChapter(p) ? el('span', { class: 'badge' }, tr('this chapter')) : null)));
      count.textContent = !shown.length ? (places.length ? tr('No place matches.') : '')
        : listed.length < shown.length || listed.length > LIST * 3 ? trn(shown.length, '{0} places; the most often named are listed. Search to find another.', '{0} places; the most often named are listed. Search to find another.', shown.length) : '';
      describe();
    }
    let described; // the place whose details are on screen, so that redrawing does not reload its verses
    function describe() {
      if (described === sel) return;
      described = sel;
      const note = [];
      if (foc) note.push(el('p', {}, tr('Showing the places named in {0}. ', foc.ref?.c ? fmtRef(foc.ref) : foc.ref ? (books().find((b) => b.id === foc.ref.b)?.name || foc.ref.b) : tr('the passage')), el('button', { class: 'link', type: 'button', onclick: () => { foc = null; vb = { ...full }; described = undefined; draw(); } }, tr('Show all places'))));
      const act = active();
      if (foc?.scope) {
        const where = (books().find((b) => b.id === foc.scope.b)?.name || foc.scope.b) + (foc.scope.c ? ` ${foc.scope.c}` : '');
        note.push(el('p', { class: 'muted' }, `${trn(foc.ids.size, '{0} places named in {1}.', '{0} places named in {1}.', foc.ids.size, where)} ${tr('Route segments in or near it are drawn in the order of the route; numbers follow that order; fainter lines are in the neighbouring chapters.')}`));
      }
      for (const { r, items } of act) {
        note.push(el('div', { class: 'legend' },
          el('p', {}, el('span', { class: 'swatch', style: `background:${COLORS[r.id] || '#b3261e'}` }), ' ', el('strong', {}, r.name), ` (${items.filter((x) => !x.near).length}${items.some((x) => x.near) ? ` + ${tr('{0} near', items.filter((x) => x.near).length)}` : ''})`),
          el('ol', {}, ...items.map(({ seg, near }) => el('li', { class: near ? 'muted' : '' }, `${segText(r, seg)} `, seg.r?.[0] ? el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(parseOsis(seg.r[0].split('-')[0])) }, runText(seg.r)) : null))),
          el('p', { class: 'muted' }, tr('Source: {0}. {1}', r.source, r.note))));
      }
      if (foc?.scope && showMention) note.push(el('p', { class: 'muted' }, tr('Dotted grey line: order of mention in the text, not a verified itinerary.')));
      if (showRegions) note.push(el('p', { class: 'muted' }, tr('Region outlines are OpenBible.info’s, shaded darker where more of its sources agree.')));
      if (!foc?.scope && !route) note.push(el('p', { class: 'muted' }, tr('Open the map from the Bible text (a verse’s menu: Map of this chapter or book) to see its places and the journey segments in it.')));
      if (!sel) {
        info.replaceChildren(...note, el('p', { class: 'muted' }, it.basemapUrl ? tr('Select a place.') : tr('Select a place. No basemap image is installed, so places are shown on a coordinate grid (see docs/ADMIN.md to add one).')));
        return;
      }
      const outside = sel.lon < W || sel.lon > E || sel.lat < S || sel.lat > N;
      const layer = (ownText(itemsOf('bible', 'translation')) || itemsOf('bible')[0])?.id;
      const refs = sel.refs || [];
      info.replaceChildren(...[...note, el('h3', {}, sel.name), el('p', textAttrs(), sel.desc || ''), ...proposalNotes(sel),
        el('p', {}, ...trx('Open in {0} · {1} (opens another site)', el('a', { href: googleMapsUrl(sel), target: '_blank', rel: 'noopener noreferrer' }, 'Google Maps'), el('a', { href: osmUrl(sel), target: '_blank', rel: 'noopener noreferrer' }, 'OpenStreetMap'))),
        sel.alt ? el('p', { class: 'muted' }, tr('Also called: {0}', sel.alt.join(', '))) : null,
        outside ? el('p', { class: 'muted' }, tr('This place lies beyond the edge of the map.')) : null,
        refs.length ? el('details', { open: refs.length <= 5 }, el('summary', {}, trn(refs.length, '{0} verse', '{0} verses', refs.length)),
          refList(refs, { layer: () => layer, onOpen: (r) => ctx.goto(r), page: 10 })) : null].filter(Boolean));
    }
    let drag = null;
    svg.addEventListener('pointerdown', (e) => {
      if (e.target.closest('.pt')) return; // let a click on a place select it (pointer capture would swallow the click)
      drag = { x: e.clientX, y: e.clientY, vb: { ...vb } };
      svg.setPointerCapture(e.pointerId);
    });
    svg.addEventListener('pointermove', (e) => {
      if (!drag) return;
      const r = svg.getBoundingClientRect();
      vb = { ...drag.vb, x: drag.vb.x - ((e.clientX - drag.x) * vb.w) / r.width, y: drag.vb.y - ((e.clientY - drag.y) * vb.h) / r.height };
      svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
    });
    svg.addEventListener('pointerup', () => { if (drag) { drag = null; draw(); } }); // names are placed again after a drag
    svg.addEventListener('wheel', (e) => {
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      zoom(e.deltaY < 0 ? 0.8 : 1.25, vb.x + ((e.clientX - r.left) / r.width) * vb.w, vb.y + ((e.clientY - r.top) / r.height) * vb.h);
    }, { passive: false });

    const basemap = it.basemapUrl?.split('?')[0].endsWith('.svg') ? shapes(it.basemapUrl) : Promise.resolve(null);
    basemap.then((found) => {
      if (found) base = s('g', { class: 'basemap', transform: `scale(${full.w / found.w} ${full.h / found.h})` }, ...found.parts);
      else if (it.basemapUrl) base = s('image', { href: it.basemapUrl, x: 0, y: 0, width: full.w, height: full.h, preserveAspectRatio: 'none' });
      if (places.length) draw();
    });
    Promise.all([getPlaces(it.id), getJourneys(it.id)]).then(async ([d, j]) => {
      places = d.places || [];
      for (const p of places) byId.set(p.id, p);
      jr = j;
      routeSel.append(...jr.routes.map((r) => el('option', { value: r.id }, r.name)));
      routeSel.hidden = !jr.routes.length;
      regionToggle.hidden = !places.some((p) => p.geo);
      mentionToggle.hidden = false;
      if (pending) { focusOn(pending); pending = null; } else draw();
    });
    const off = bus.on('mapFocus', (d) => (places.length ? focusOn(d) : (pending = d)));
    return { refresh: draw, destroy() { off(); } };
  },
};
