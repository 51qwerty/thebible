import { tr, uiRtl } from './i18n.js';

export const MIME = 'text/x-thebible-item';
export const $ = (s, r = document) => r.querySelector(s);

export function el(tag, a, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(a || {})) {
    if (k.startsWith('aria-') && typeof v === 'boolean') { n.setAttribute(k, String(v)); continue; } // aria-expanded="false" must be present
    if (v == null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'dataset') Object.assign(n.dataset, v);
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  // Hebrew and Greek are never machine-translated by the browser's page translation. Scripture in other languages is
  // marked where it is shown (translate: 'no'). An explicit translate wins.
  if (a?.translate == null && ORIGINAL.test(a?.lang || '')) n.setAttribute('translate', 'no');
  n.append(...present(kids));
  return n;
}
const present = (kids) => kids.flat().filter((x) => x != null && x !== false);
// Replace what a node holds. The browser's own replaceChildren() and append() print a null as the word "null", so use
// this (or a child of el()) wherever a part may be missing: cond ? el(...) : null.
export const fill = (n, ...kids) => n.replaceChildren(...present(kids));
const ORIGINAL = /^(he|hbo|grc)(-|$)/;

// Case- and accent-insensitive form (also strips Hebrew points and Greek accents).
export const norm = (s) => String(s).normalize('NFD').replace(/(?![\u0900-\u109f\u1780-\u17ff])\p{M}/gu, '').replace(/[’‘]/g, "'").toLowerCase();

const ICONS = {
  link: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
  unlink: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1M4 4l16 16',
  wide: 'M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4',
  min: 'M5 12h14',
  close: 'M6 6l12 12M18 6L6 18',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-5-5',
  plus: 'M12 5v14M5 12h14',
  prev: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  gear: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM19 12l2-1-1-3-2 .5-1.5-1.5.5-2-3-1-1 2h-2l-1-2-3 1 .5 2L6.5 8.5 4.5 8l-1 3 2 1v2l-2 1 1 3 2-.5L8 19.5l-.5 2 3 1 1-2h2l1 2 3-1-.5-2 1.5-1.5 2 .5 1-3-2-1z',
  books: 'M5 4v16M9 4v16M13 6l4 14 3-1-4-14z',
  share: 'M4 12v7h16v-7M12 3v12M8 7l4-4 4 4',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 11v6M12 7.6v.4',
};
const MIRROR = { prev: 'next', next: 'prev' }; // arrows point the other way on a right-to-left page
export function icon(name, label) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('viewBox', '0 0 24 24');
  s.setAttribute('width', '16');
  s.setAttribute('height', '16');
  s.setAttribute('fill', 'none');
  s.setAttribute('stroke', 'currentColor');
  s.setAttribute('stroke-width', '2');
  s.setAttribute('stroke-linecap', 'round');
  s.setAttribute('stroke-linejoin', 'round');
  s.setAttribute('aria-hidden', 'true');
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  p.setAttribute('d', ICONS[(uiRtl() && MIRROR[name]) || name]);
  s.append(p);
  return s;
}

export function iconButton(name, label, onclick, cls = '') {
  return el('button', { class: `ib ${cls}`, type: 'button', title: label, 'aria-label': label, onclick }, icon(name));
}

export function toast(msg) {
  const t = el('div', { class: 'toast', role: 'status' }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), 2200);
}

export const copy = async (text, ok = tr('Copied')) => {
  try { await navigator.clipboard.writeText(text); toast(ok); } catch { toast(tr('Copy is not available in this browser')); }
};
