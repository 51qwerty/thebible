import { $, el, iconButton, copy, toast } from './core/dom.js';
import * as bus from './core/bus.js';
import { loadManifest, item as dataItem, itemsOf, lexicon, isText } from './core/data.js';
import { setBooks, books, parseRef, fmtRef, step } from './core/refs.js';
import { load, save, toHash, fromHash, KEY as WS_KEY } from './core/state.js';
import { IS_STAGE, buildInfo } from './core/env.js';
import { buildLibrary } from './ui/library.js';
import { viewerFor, BUILTIN } from './viewers/index.js';

const APP_VERSION = '3.0';
const S = load();
const live = new Map(); // uid -> { pane, root, inst }
let lib;
let lastBible = null;
const panesEl = $('#panes');
const itemOf = (id) => dataItem(id) || BUILTIN[id];
const uid = () => `p${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`;

function persist() {
  save(S);
  history.replaceState(null, '', toHash(S));
  lib?.draw();
}

// ---- passage -----------------------------------------------------------------------------------------------
// A reference tapped in a study pane shows a Bible, which on a phone may be far off screen, and offers the way back.
let back = null; // { uid, passage }
const STUDY = ['lexicon', 'crossrefs', 'map', 'builtin']; // builtin: links in My notes

function dropBack() {
  back = null;
  $('#back')?.remove();
}
function showPassage(from) {
  const reads = (x) => x && x.pane.linked && isText(itemOf(x.pane.item));
  let target = reads(live.get(lastBible)) ? live.get(lastBible) : [...live.values()].find(reads);
  if (!target) {
    const first = itemsOf('bible')[0] || itemsOf('translation')[0];
    const p = first && open(first.id);
    target = p && live.get(p.uid);
  }
  if (target) flash(target.pane.uid);
  $('#back')?.remove();
  const name = itemOf(live.get(back.uid)?.pane.item)?.short || itemOf(live.get(back.uid)?.pane.item)?.name || 'study';
  document.body.append(el('div', { id: 'back', class: 'backbar' },
    el('button', { class: 'btn', type: 'button', onclick: () => {
      const { uid: u, passage } = back;
      dropBack();
      setPassage(passage);
      flash(u);
    } }, `← Back to ${name}`),
    el('button', { class: 'x', type: 'button', 'aria-label': 'Dismiss', onclick: dropBack }, '×')));
}

function setPassage(r, from) {
  const study = from && from.linked && STUDY.includes(itemOf(from.item)?.type);
  if (study && back?.uid !== from.uid) back = { uid: from.uid, passage: { ...S.passage } };
  if (!from) dropBack(); // the reader has moved on by other means
  // a range that ends in a later chapter (r.ec) marks only its first verse: its end is not a verse of this chapter
  const next = { b: r.b, c: r.c, v: r.v ?? null, ve: r.ec ? undefined : r.ve };
  if (from && !from.linked) {
    from.local = next;
    live.get(from.uid)?.inst.refresh?.();
    persist();
    return;
  }
  S.passage = next;
  $('#ref').value = fmtRef(next);
  for (const x of live.values()) if (x.pane.linked) x.inst.refresh?.();
  persist();
  bus.emit('passage', next);
  if (study) showPassage(from);
}

// A pane was scrolled into another chapter: update the reference and bring the other linked panes along, without
// reloading the pane being read (or redrawing the library, which persist() would do).
function readTo(r, from) {
  const next = { b: r.b, c: r.c, v: null };
  if (!from.linked) from.local = next;
  else {
    if (S.passage.b === next.b && S.passage.c === next.c) return;
    S.passage = next;
    if (document.activeElement !== $('#ref')) $('#ref').value = fmtRef(next);
    for (const x of live.values()) if (x.pane.linked && x.pane !== from) (x.inst.follow || x.inst.refresh)?.();
  }
  save(S);
  history.replaceState(null, '', toHash(S));
}

// ---- free-form layout: each pane has a rectangle that can be moved and resized ----------------------------------
const GAP = 16;
const MIN = { w: 300, h: 160 };
let zTop = 10;
const narrow = () => window.matchMedia('(max-width: 56rem)').matches;
const snap = (v) => Math.round(v / 8) * 8;

function place(p) { // first free spot: the column whose last pane ends highest
  const W = panesEl.clientWidth || 900;
  const w = Math.min(p.rect?.w ?? 560, W - 2 * GAP);
  const h = p.rect?.h ?? 540;
  const cols = Math.max(1, Math.floor((W - GAP) / (w + GAP)));
  let best = null;
  for (let k = 0; k < cols; k++) {
    const x = GAP + k * (w + GAP);
    const y = Math.max(GAP, ...S.panes.filter((q) => q !== p && q.rect && x < q.rect.x + q.rect.w && x + w > q.rect.x).map((q) => q.rect.y + q.rect.h + GAP));
    if (!best || y < best.y) best = { x, y };
  }
  p.rect = { x: best.x, y: best.y, w, h };
}
function applyRect(p) {
  const root = live.get(p.uid)?.root;
  if (!root || !p.rect) return;
  Object.assign(root.style, { left: `${p.rect.x}px`, top: `${p.rect.y}px`, width: `${p.rect.w}px`, height: `${p.rect.h}px` });
}
function fit() { // let the workspace grow to hold the lowest pane
  const bottom = Math.max(0, ...S.panes.filter((p) => p.rect).map((p) => p.rect.y + (p.min ? 44 : p.rect.h)));
  panesEl.style.minHeight = `${Math.max(bottom + GAP, window.innerHeight * 0.6)}px`;
}
function tidy() {
  for (const p of S.panes) p.rect = { x: -9999, y: -9999, w: p.rect?.w ?? 560, h: p.rect?.h ?? 540 };
  for (const p of S.panes) { place(p); applyRect(p); }
  fit();
  persist();
}
// Pointer-driven move (header) and resize (corner grip). Listeners sit on the window rather than using
// pointer capture, which behaves differently across browsers.
function drag(handle, p, mode) {
  handle.addEventListener('pointerdown', (e) => {
    if (narrow() || e.button > 0 || e.target.closest('button, select, input, label')) return;
    e.preventDefault();
    const root = live.get(p.uid).root;
    const start = { x: e.clientX, y: e.clientY, r: { ...p.rect } };
    const W = panesEl.clientWidth;
    root.classList.add('dragging');
    document.body.classList.add('no-select');
    root.style.zIndex = ++zTop;
    const move = (ev) => {
      const dx = ev.clientX - start.x;
      const dy = ev.clientY - start.y;
      if (mode === 'move') p.rect = { ...start.r, x: Math.max(0, Math.min(snap(start.r.x + dx), W - 120)), y: Math.max(0, snap(start.r.y + dy)) };
      else p.rect = { ...start.r, w: Math.max(MIN.w, snap(start.r.w + dx)), h: Math.max(MIN.h, snap(start.r.h + dy)) };
      applyRect(p);
      fit();
    };
    const up = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      root.classList.remove('dragging');
      document.body.classList.remove('no-select');
      persist();
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
  });
}

// ---- panes -------------------------------------------------------------------------------------------------
function mountPane(p) {
  const it = itemOf(p.item);
  const viewer = it && viewerFor(it);
  if (!viewer) return false;
  const passageAware = !['lexicon', 'about'].includes(it.type);
  const bar = el('div', { class: 'pbar' });
  const body = el('div', { class: 'pbody' });
  const linkBtn = iconButton(p.linked ? 'link' : 'unlink', '', () => {
    p.linked = !p.linked;
    if (!p.linked) p.local = { ...S.passage };
    else { delete p.local; live.get(p.uid).inst.refresh?.(); }
    paintLink();
    persist();
  }, 'lk');
  const paintLink = () => {
    const label = p.linked ? 'Following the shared passage. Select to browse on its own.' : 'Browsing on its own. Select to follow the shared passage again.';
    linkBtn.title = label;
    linkBtn.setAttribute('aria-label', label);
    linkBtn.setAttribute('aria-pressed', !p.linked);
    linkBtn.replaceChildren(iconButton(p.linked ? 'link' : 'unlink', '', () => {}).firstChild);
  };
  paintLink();
  const SIZES = [[420, 420], [560, 540], [760, 680], [0, 680]]; // the last one fills the workspace width
  const cycleSize = () => {
    const W = panesEl.clientWidth;
    const i = SIZES.findIndex(([sw, sh]) => Math.abs((sw || W - 2 * GAP) - p.rect.w) < 12 && Math.abs(sh - p.rect.h) < 12);
    const [nw, nh] = SIZES[(i + 1) % SIZES.length];
    p.rect = { ...p.rect, w: nw || W - 2 * GAP, h: nh };
    if (!nw) p.rect.x = GAP; else p.rect.x = Math.max(0, Math.min(p.rect.x, W - p.rect.w));
    applyRect(p);
    fit();
    persist();
  };
  const head = el('header', { class: 'phead', title: 'Drag to move' }, el('h2', {}, it.name), passageAware ? linkBtn : null,
    iconButton('wide', 'Change size: small, medium, large, full width', cycleSize),
    iconButton('min', 'Collapse or expand', () => { p.min = !p.min; root.classList.toggle('min', !!p.min); fit(); persist(); }),
    iconButton('close', `Close ${it.name}`, () => close(p.uid)));
  const grip = el('div', { class: 'grip', title: 'Drag to resize' });
  const root = el('section', { class: `pane t-${it.type}${p.min ? ' min' : ''}`, dataset: { uid: p.uid }, 'aria-label': it.name }, head, bar, body, grip);
  root.addEventListener('pointerdown', () => { root.style.zIndex = ++zTop; if (isText(it)) lastBible = p.uid; });
  root.addEventListener('keydown', (e) => {
    const from = live.get(p.uid)?.from;
    if (e.key !== 'Escape' || !from?.isConnected) return;
    e.stopPropagation();
    live.get(p.uid).from = null;
    from.focus();
  });
  panesEl.querySelector('.welcome')?.remove();
  panesEl.append(root);
  live.set(p.uid, { pane: p, root, inst: null });
  if (!p.rect) place(p);
  applyRect(p);
  drag(head, p, 'move');
  drag(grip, p, 'size');
  fit();

  const ctx = {
    pane: p, item: it, host: body, bar,
    passage: () => (p.linked || !p.local ? S.passage : p.local),
    goto: (r) => setPassage(r, p),
    scrolled: (r) => readTo(r, p),
    save: persist,
    open: (id, cfg) => open(id, cfg),
    link: (r) => `${location.origin}${location.pathname}${toHash(S, r)}`,
  };
  live.get(p.uid).inst = viewer.mount(ctx);
  if (isText(it)) lastBible = p.uid;
  return true;
}

// Move keyboard and screen-reader focus to a pane; Escape there goes back to `from`.
function focusPane(uidv, from) {
  const x = live.get(uidv);
  if (!x) return;
  x.from = from;
  x.root.tabIndex = -1;
  x.root.focus({ preventScroll: true }); // flash() does the scrolling
}

function flash(uidv) {
  const x = live.get(uidv);
  if (!x) return;
  const covered = narrow() && $('#library').contains(document.activeElement); // the Library is about to be hidden
  x.root.classList.remove('min');
  x.pane.min = false;
  document.body.classList.remove('lib-open'); // on a phone the Library covers the panes
  if (covered) focusPane(uidv);
  x.root.scrollIntoView({ block: narrow() ? 'start' : 'nearest', behavior: 'smooth' });
  x.root.classList.add('flash');
  setTimeout(() => x.root.classList.remove('flash'), 900);
}

function open(id, cfg = {}) {
  const it = itemOf(id);
  if (!it) return null;
  const existing = S.panes.find((x) => x.item === id);
  if (existing) { flash(existing.uid); return existing; }
  const p = { uid: uid(), item: id, linked: true, cfg };
  S.panes.push(p);
  if (!mountPane(p)) { S.panes.pop(); return null; }
  persist();
  flash(p.uid);
  return p;
}

function close(id) {
  const x = live.get(id);
  x?.inst.destroy?.();
  x?.root.remove();
  live.delete(id);
  S.panes = S.panes.filter((p) => p.uid !== id);
  fit();
  if (!S.panes.length) welcome();
  persist();
}

function addToBible(id) {
  const x = live.get(lastBible) || [...live.values()].reverse().find((v) => isText(itemOf(v.pane.item)));
  if (!x) return open(id);
  x.inst.addLayer?.(id);
  return flash(x.pane.uid);
}

function welcome() {
  const bibles = itemsOf('bible');
  panesEl.append(el('section', { class: 'welcome' },
    el('h2', {}, 'Welcome'),
    el('p', {}, 'Open anything from the Library to start. Each item opens in its own pane, and panes can sit side by side.'),
    el('div', { class: 'row' },
      bibles[0] ? el('button', { class: 'btn', type: 'button', onclick: () => open(bibles[0].id) }, `Read the ${bibles[0].name}`) : null,
      lexicon('strongs') ? el('button', { class: 'btn', type: 'button', onclick: () => open(lexicon('strongs').id) }, 'Study a word') : null,
      bibles[1] ? el('button', { class: 'btn', type: 'button', onclick: () => open(bibles[0].id, { layers: [bibles[0].id, bibles[1].id], mode: 'stack' }) }, 'Compare two translations') : null),
    el('p', { class: 'muted' }, 'Tip: drag a version from the Library onto a Bible pane to stack it line by line under the text.')));
}

// ---- chrome ------------------------------------------------------------------------------------------------
function applySettings() {
  document.body.dataset.side = S.settings.side;
  document.documentElement.style.setProperty('--size', S.settings.size);
}
function buildSettings() {
  const panel = $('#settings-panel');
  const side = (v, label) => el('label', {}, el('input', { type: 'radio', name: 'side', value: v, checked: S.settings.side === v, onchange: () => { S.settings.side = v; applySettings(); persist(); } }), ` ${label}`);
  panel.replaceChildren(
    el('h2', {}, 'Settings'),
    el('p', { class: 'muted', id: 'about-build' }, `App version ${APP_VERSION}`),
    el('fieldset', {}, el('legend', {}, 'Library position'), side('right', 'Right'), side('left', 'Left')),
    el('div', { class: 'row' }, el('span', {}, 'Text size'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Smaller text', onclick: () => { S.settings.size = Math.max(0.8, +(S.settings.size - 0.1).toFixed(1)); applySettings(); persist(); } }, 'A−'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Larger text', onclick: () => { S.settings.size = Math.min(1.8, +(S.settings.size + 0.1).toFixed(1)); applySettings(); persist(); } }, 'A+')),
    el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: () => { tidy(); $('#settings-panel').hidden = true; } }, 'Arrange panes')),
    el('button', { class: 'btn', type: 'button', onclick: () => {
      if (!window.confirm('Reset the workspace? This closes every pane and goes back to the starting passage and settings.\n\nYour notes and highlights are kept.')) return;
      localStorage.removeItem(WS_KEY);
      location.hash = '';
      location.reload();
    } }, 'Reset workspace'));
}

function wire() {
  $('#goto').addEventListener('submit', (e) => {
    e.preventDefault();
    const r = parseRef($('#ref').value);
    if (r) setPassage(r);
    else {
      $('#ref').setAttribute('aria-invalid', 'true');
      toast(`Could not find “${$('#ref').value.trim()}”. Try a form like John 3:16.`);
    }
  });
  $('#ref').addEventListener('input', (e) => e.target.removeAttribute('aria-invalid'));
  $('#prev').onclick = () => { const r = step(S.passage, -1); if (r) setPassage(r); };
  $('#next').onclick = () => { const r = step(S.passage, 1); if (r) setPassage(r); };
  $('#share').onclick = () => copy(location.href, 'Link to this workspace copied');
  $('#libbtn').onclick = (e) => {
    const shown = document.body.classList.toggle('lib-open') || !narrow(); // wide screens always show it
    if (e.detail === 0 && shown) $('#library input').focus(); // it comes after the whole chapter in tab order
  };
  $('#setbtn').onclick = () => { const p = $('#settings-panel'); p.hidden = !p.hidden; };
  document.addEventListener('click', (e) => { if (!e.target.closest('#settings-panel, #setbtn')) $('#settings-panel').hidden = true; });
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !/input|textarea|select/i.test(e.target.tagName)) { e.preventDefault(); $('#ref').focus(); $('#ref').select(); }
    if (e.key === 'Escape') {
      // Hiding what holds the focus would drop it, so hand it back to the button that opens it.
      if ($('#settings-panel').contains(document.activeElement)) $('#setbtn').focus();
      else if ($('#library').contains(document.activeElement)) $('#libbtn').focus();
      $('#settings-panel').hidden = true;
      document.body.classList.remove('lib-open');
    }
  });
  bus.on('word', (w) => {
    const lex = lexicon('strongs');
    const p = lex && open(lex.id); // opens it, or brings the open one into view
    if (p && w.keys) focusPane(p.uid, w.from);
  });
  window.addEventListener('hashchange', () => {
    const h = fromHash(location.hash);
    const have = toHash(S).split('&o=')[1] || '';
    // A pasted workspace link with a different set of panes: reload so it is rebuilt from the link.
    if (h.open && h.open.map((a) => a.join('+')).join(',') !== have) { location.reload(); return; }
    if (h.passage && books().some((b) => b.id === h.passage.b)) setPassage(h.passage);
  });
}

// Stage and production are separate deployments of the same code (see docs/DEPLOY.md). Say which one this is.
async function showEnvironment() {
  const b = await buildInfo();
  const stage = IS_STAGE || b.env === 'stage';
  const detail = [b.tag, b.sha && b.sha.slice(0, 7), b.built].filter(Boolean).join(' · ');
  const other = new URL(IS_STAGE ? '../' : 'staging/', location.href).href;
  const about = $('#about-build');
  if (about) about.replaceChildren(`App version ${APP_VERSION} · ${stage ? 'stage' : b.env || 'local'} build${detail ? ` (${detail})` : ''} · `, el('a', { href: other }, stage ? 'open production' : 'open stage'));
  if (!stage) return;
  document.title = `[STAGE] ${document.title}`;
  document.body.append(el('div', { class: 'envtag', role: 'note', title: 'This is the stage deployment, not the production site.' },
    el('strong', {}, 'STAGE'), detail ? ` ${detail}` : '', ' · ', el('a', { href: other }, 'production')));
}

// ---- start -------------------------------------------------------------------------------------------------
(async () => {
  const M = await loadManifest();
  if (!Array.isArray(M.items) || !Array.isArray(M.books)) throw new Error('site/data was made by an older build');
  if (!M.books.length) throw new Error('the last build found no Bible text');
  setBooks(M.books);
  $('#booklist').replaceChildren(...M.books.map((b) => el('option', { value: b.name })));
  const h = fromHash(location.hash);
  if (h.passage && M.books.some((b) => b.id === h.passage.b)) S.passage = h.passage;
  if (!M.books.some((b) => b.id === S.passage.b)) S.passage = { b: M.books[0].id, c: 1, v: null };
  if (h.open) {
    // A workspace link lists the panes; keep this browser's saved size and position for any pane it already had.
    const saved = new Map(S.panes.map((p) => [p.item, p]));
    S.panes = h.open.filter(([id]) => itemOf(id)).map(([id, ...extra]) => {
      const old = saved.get(id);
      const cfg = extra.length ? { ...(old?.cfg || {}), layers: [id, ...extra] } : (old?.cfg || {});
      return old ? { ...old, cfg } : { uid: uid(), item: id, linked: true, cfg };
    });
  }

  console.info(`The Bible, app version ${APP_VERSION}`);
  panesEl.replaceChildren();
  applySettings();
  buildSettings();
  lib = buildLibrary($('#library'), { S, save: persist, open, addToBible, isOpen: (id) => S.panes.some((p) => p.item === id) });
  S.panes = S.panes.filter((p) => mountPane(p));
  if (!S.panes.length) {
    const first = itemsOf('bible')[0] || itemsOf('translation')[0];
    if (first) open(first.id); else welcome();
  }
  $('#ref').value = fmtRef(S.passage);
  wire();
  window.addEventListener('resize', () => {
    const W = panesEl.clientWidth;
    for (const p of S.panes) if (p.rect) { p.rect.x = Math.max(0, Math.min(p.rect.x, W - 120)); applyRect(p); }
    fit();
  });
  persist();
  showEnvironment();
  // The first visit reads its data before the worker is in control, so hand it the addresses to store (see sw.js).
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready).then((reg) => {
    new PerformanceObserver((list) => reg.active.postMessage({ keep: list.getEntries().map((e) => e.name) })).observe({ type: 'resource', buffered: true });
  }).catch(() => {});
})().catch((err) => {
  console.error(err);
  const developer = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
  panesEl.replaceChildren(el('section', { class: 'welcome', role: 'alert' },
    el('h2', {}, 'Could not load, check your connection'),
    el('button', { class: 'btn', type: 'button', onclick: () => location.reload() }, 'Retry'),
    developer ? el('p', { class: 'muted' }, `Developer: ${err.message}. If site/data/ is missing or old, run python3 scripts/build.py.`) : null));
});
