import { el } from '../core/dom.js';
import { getPlaces } from '../core/data.js';
import { parseOsis, fmtRef } from '../core/refs.js';

const NS = 'http://www.w3.org/2000/svg';
const s = (tag, a = {}, ...kids) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(a)) {
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
  }
  n.append(...kids);
  return n;
};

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

    const svg = s('svg', { class: 'map', role: 'img', 'aria-label': `Map: ${it.name}` });
    const list = el('ul', { class: 'plist' });
    const info = el('div', { class: 'pinfo' });
    const zoom = (f, cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2) => {
      const w = Math.min(full.w, Math.max(full.w / 40, vb.w * f));
      const h = w * (full.h / full.w);
      vb = { x: Math.min(Math.max(cx - (cx - vb.x) * (w / vb.w), -full.w * 0.1), full.w * 1.1 - w), y: Math.min(Math.max(cy - (cy - vb.y) * (h / vb.h), -full.h * 0.1), full.h * 1.1 - h), w, h };
      draw();
    };
    bar.append(el('div', { class: 'searchbar' },
      el('input', { type: 'search', placeholder: 'Find a place', 'aria-label': 'Find a place', oninput: (e) => { q = e.target.value.toLowerCase(); draw(); } }),
      el('label', { class: 'tog' }, el('input', { type: 'checkbox', onchange: (e) => { here = e.target.checked; draw(); } }), 'Only this chapter'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Zoom in', onclick: () => zoom(0.6) }, '+'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Zoom out', onclick: () => zoom(1.6) }, '−'),
      el('button', { class: 'btn', type: 'button', onclick: () => { vb = { ...full }; draw(); } }, 'Reset')));
    host.append(svg, info, list);
    if (it.attribution) host.append(el('p', { class: 'muted' }, `${it.attribution} Coastlines and lakes are modern and may differ from ancient ones.`));

    const inChapter = (p) => {
      const c = ctx.passage();
      return (p.refs || []).some((r) => r.startsWith(`${c.b}.${c.c}.`));
    };
    function pick(p) {
      sel = p;
      vb = { x: X(p.lon) - full.w / 8, y: Y(p.lat) - full.h / 8, w: full.w / 4, h: full.h / 4 };
      draw();
    }
    function draw() {
      const u = vb.w / 70;
      svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
      const shown = places.filter((p) => (!q || p.name.toLowerCase().includes(q)) && (!here || inChapter(p)));
      const parts = [];
      if (it.basemapUrl) parts.push(s('image', { href: it.basemapUrl, x: 0, y: 0, width: full.w, height: full.h, preserveAspectRatio: 'none' }));
      for (let lon = Math.ceil(W / 5) * 5; lon <= E; lon += 5) {
        parts.push(s('line', { x1: X(lon), y1: 0, x2: X(lon), y2: full.h, class: 'grat' }), s('text', { x: X(lon) + u * 0.3, y: full.h - u * 0.5, class: 'glab', 'font-size': u * 1.1 }, `${lon}°E`));
      }
      for (let lat = Math.ceil(S / 5) * 5; lat <= N; lat += 5) {
        parts.push(s('line', { x1: 0, y1: Y(lat), x2: full.w, y2: Y(lat), class: 'grat' }), s('text', { x: u * 0.3, y: Y(lat) - u * 0.3, class: 'glab', 'font-size': u * 1.1 }, `${lat}°N`));
      }
      for (const p of shown) {
        parts.push(s('g', { class: `pt${inChapter(p) ? ' here' : ''}${sel === p ? ' sel' : ''}`, tabindex: 0, role: 'button', 'aria-label': p.name, onclick: () => pick(p), onkeydown: (e) => { if (e.key === 'Enter') pick(p); } },
          s('circle', { cx: X(p.lon), cy: Y(p.lat), r: u * 0.7 }), s('text', { x: X(p.lon) + u, y: Y(p.lat) + u * 0.4, 'font-size': u * 1.5, 'stroke-width': u * 0.45 }, p.name)));
      }
      svg.replaceChildren(...parts);
      list.replaceChildren(...shown.map((p) => el('li', {}, el('button', { class: `link${sel === p ? ' on' : ''}`, type: 'button', onclick: () => pick(p) }, p.name), inChapter(p) ? el('span', { class: 'badge' }, 'this chapter') : null)));
      info.replaceChildren(...(sel ? [el('h3', {}, sel.name), el('p', {}, sel.desc || ''),
        el('p', {}, ...(sel.refs || []).flatMap((r) => [el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(parseOsis(r)) }, fmtRef(parseOsis(r))), ' ']))]
        : [el('p', { class: 'muted' }, it.basemapUrl ? 'Select a place.' : 'Select a place. No basemap image is installed, so places are shown on a coordinate grid (see docs/ADMIN.md to add one).')]));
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
    svg.addEventListener('pointerup', () => { drag = null; });
    svg.addEventListener('wheel', (e) => {
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      zoom(e.deltaY < 0 ? 0.8 : 1.25, vb.x + ((e.clientX - r.left) / r.width) * vb.w, vb.y + ((e.clientY - r.top) / r.height) * vb.h);
    }, { passive: false });

    getPlaces(it.id).then((d) => { places = d.places || []; draw(); });
    return { refresh: draw, destroy() {} };
  },
};
