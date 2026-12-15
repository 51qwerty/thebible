import { el } from '../core/dom.js';
import { getPlaces, itemsOf } from '../core/data.js';
import { refList } from '../ui/reflist.js';
import * as bus from '../core/bus.js';
import { googleMapsUrl, osmUrl } from '../core/placeindex.js';
import { fmtRef, parseOsis } from '../core/refs.js';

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
const names = (p) => [p.name, ...(p.alt || [])];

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
    let areas = [];
    let routes = [];
    let showAreas = false;
    let route = null;
    let pending = null;
    const bbox = (pts) => pts.reduce((b, [lo, la]) => [Math.min(b[0], la), Math.min(b[1], lo), Math.max(b[2], la), Math.max(b[3], lo)], [90, 180, -90, -180]);
    const fitTo = ([s0, w0, n0, e0]) => {
      const pw = Math.max((e0 - w0) * k * 1.3, full.w / 40);
      const ph = Math.max((n0 - s0) * 1.3, full.h / 40);
      const sc = Math.min(1, Math.max(pw / full.w, ph / full.h));
      vb = { x: X((w0 + e0) / 2) - (full.w * sc) / 2, y: Y((s0 + n0) / 2) - (full.h * sc) / 2, w: full.w * sc, h: full.h * sc };
    };
    const focusOn = (d) => {
      if (!d?.ids?.length) return;
      foc = { ids: new Set(d.ids), ref: d.ref };
      q = '';
      sel = null;
      described = undefined;
      const ps = places.filter((p) => foc.ids.has(p.id));
      if (ps.length) fitTo(bbox(ps.map((p) => [p.lon, p.lat])));
      draw();
    };
    const showAreasToggle = el('label', { class: 'tog' }, el('input', { type: 'checkbox', onchange: (e) => { showAreas = e.target.checked; described = undefined; draw(); } }), 'Tribal areas');
    const routeSel = el('select', { 'aria-label': 'Show a journey route', onchange: (e) => {
      route = routes.find((r) => r.id === e.target.value) || null;
      if (route) fitTo(bbox(route.pts));
      described = undefined;
      draw();
    } }, el('option', { value: '' }, 'No route'));

    const svg = s('svg', { class: 'map', role: 'img', 'aria-label': `Map: ${it.name}` });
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
      el('input', { type: 'search', placeholder: 'Find a place', 'aria-label': 'Find a place', oninput: (e) => { q = e.target.value.toLowerCase(); draw(); } }),
      el('label', { class: 'tog' }, el('input', { type: 'checkbox', onchange: (e) => { here = e.target.checked; draw(); } }), 'Only this chapter'),
      showAreasToggle, routeSel,
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Zoom in', onclick: () => zoom(0.6) }, '+'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Zoom out', onclick: () => zoom(1.6) }, '−'),
      el('button', { class: 'btn', type: 'button', onclick: () => { vb = { ...full }; draw(); } }, 'Reset')));
    host.append(svg, info, count, list);
    if (it.attribution) host.append(el('p', { class: 'muted' }, `${it.attribution} Coastlines and lakes are modern and may differ from ancient ones.`));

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
      if (it.basemapUrl) parts.push(s('image', { href: it.basemapUrl, x: 0, y: 0, width: full.w, height: full.h, preserveAspectRatio: 'none' }));
      for (let lon = Math.ceil(W / 5) * 5; lon <= E; lon += 5) {
        parts.push(s('line', { x1: X(lon), y1: 0, x2: X(lon), y2: full.h, class: 'grat' }), s('text', { x: X(lon) + u * 0.3, y: full.h - u * 0.5, class: 'glab', 'font-size': u * 1.1 }, `${lon}°E`));
      }
      for (let lat = Math.ceil(S / 5) * 5; lat <= N; lat += 5) {
        parts.push(s('line', { x1: 0, y1: Y(lat), x2: full.w, y2: Y(lat), class: 'grat' }), s('text', { x: u * 0.3, y: Y(lat) - u * 0.3, class: 'glab', 'font-size': u * 1.1 }, `${lat}°N`));
      }
      if (showAreas) {
        for (const a of areas) {
          parts.push(s('polygon', { points: a.pts.map(([lo, la]) => `${X(lo)},${Y(la)}`).join(' '), class: 'area', style: `fill:${a.color};stroke:${a.color}`, 'stroke-width': u * 0.2 }, s('title', {}, `${a.name} (approximate)`)));
          const [cx, cy] = a.label || a.pts.reduce((m, [lo, la]) => [m[0] + lo / a.pts.length, m[1] + la / a.pts.length], [0, 0]);
          parts.push(s('text', { x: X(cx), y: Y(cy), class: 'alab', 'text-anchor': 'middle', 'font-size': u * 1.3 }, a.name));
        }
      }
      if (route) {
        parts.push(s('polyline', { points: route.pts.map(([lo, la]) => `${X(lo)},${Y(la)}`).join(' '), class: 'route', style: `stroke:${route.color || '#b3261e'}`, 'stroke-width': u * 0.35, 'stroke-dasharray': `${u * 0.9} ${u * 0.5}` }));
        for (const st of route.stops || []) {
          parts.push(s('circle', { cx: X(st[1]), cy: Y(st[2]), r: u * 0.5, class: 'stop' }, s('title', {}, st[0])), s('text', { x: X(st[1]) + u * 0.8, y: Y(st[2]) - u * 0.5, class: 'stl', 'font-size': u * 1.2, 'stroke-width': u * 0.4 }, st[0]));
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
        parts.push(s('g', { class: cls, tabindex: named.has(p) ? 0 : -1, role: 'button', 'aria-label': p.name, onclick: () => pick(p), onkeydown: (e) => { if (e.key === 'Enter') pick(p); } },
          s('title', {}, p.name), s('circle', { cx: x, cy: y, r: u * (named.has(p) ? 0.6 : 0.3) }),
          ...(named.has(p) ? [s('text', { x: x + u, y: y + u * 0.4, 'font-size': u * 1.4, 'stroke-width': u * 0.45 }, p.name)] : [])));
      }
      svg.replaceChildren(...parts);
      const listed = q || here ? shown : ranked.slice(0, LIST);
      list.replaceChildren(...listed.slice(0, LIST * 3).map((p) => el('li', {}, el('button', { class: `link${sel === p ? ' on' : ''}`, type: 'button', onclick: () => pick(p) }, p.name), inChapter(p) ? el('span', { class: 'badge' }, 'this chapter') : null)));
      count.textContent = !shown.length ? (places.length ? 'No place matches.' : '')
        : listed.length < shown.length || listed.length > LIST * 3 ? `${shown.length} places; the most often named are listed. Search to find another.` : '';
      describe();
    }
    let described; // the place whose details are on screen, so that redrawing does not reload its verses
    function describe() {
      if (described === sel) return;
      described = sel;
      const note = [];
      if (foc) note.push(el('p', {}, `Showing the places named in ${foc.ref ? fmtRef(foc.ref) : 'the passage'}. `, el('button', { class: 'link', type: 'button', onclick: () => { foc = null; vb = { ...full }; described = undefined; draw(); } }, 'Show all places')));
      if (showAreas) note.push(el('p', { class: 'muted' }, 'Tribal areas are hand-drawn approximations from the boundary lists in Joshua 13-19, not surveyed borders: ', ...areas.flatMap((a) => [el('button', { class: 'link', type: 'button', onclick: () => { fitTo(bbox(a.pts)); draw(); } }, a.name), ' '])));
      if (route) note.push(el('p', {}, el('strong', {}, route.name), ` ${route.note || ''} `, ...(route.refs || []).flatMap((r) => [el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(parseOsis(r)) }, fmtRef(parseOsis(r))), ' ']), el('span', { class: 'muted' }, ' The route is approximate.')));
      if (!sel) {
        info.replaceChildren(...note, el('p', { class: 'muted' }, it.basemapUrl ? 'Select a place.' : 'Select a place. No basemap image is installed, so places are shown on a coordinate grid (see docs/ADMIN.md to add one).'));
        return;
      }
      const outside = sel.lon < W || sel.lon > E || sel.lat < S || sel.lat > N;
      const layer = itemsOf('bible')[0]?.id;
      const refs = sel.refs || [];
      info.replaceChildren(...[...note, el('h3', {}, sel.name), el('p', {}, sel.desc || ''),
        el('p', {}, 'Open in ', el('a', { href: googleMapsUrl(sel), target: '_blank', rel: 'noopener noreferrer' }, 'Google Maps'), ' · ', el('a', { href: osmUrl(sel), target: '_blank', rel: 'noopener noreferrer' }, 'OpenStreetMap'), ' (opens another site)'),
        sel.alt ? el('p', { class: 'muted' }, `Also called: ${sel.alt.join(', ')}`) : null,
        outside ? el('p', { class: 'muted' }, 'This place lies beyond the edge of the map.') : null,
        refs.length ? el('details', { open: refs.length <= 5 }, el('summary', {}, refs.length === 1 ? '1 verse' : `${refs.length} verses`),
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

    getPlaces(it.id).then((d) => {
      places = d.places || [];
      areas = d.areas || [];
      routes = d.routes || [];
      routeSel.append(...routes.map((r) => el('option', { value: r.id }, r.name)));
      showAreasToggle.hidden = !areas.length;
      routeSel.hidden = !routes.length;
      if (pending) { focusOn(pending); pending = null; } else draw();
    });
    const off = bus.on('mapFocus', (d) => (places.length ? focusOn(d) : (pending = d)));
    return { refresh: draw, destroy() { off(); } };
  },
};
