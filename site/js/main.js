import { $, el, iconButton, copy } from './core/dom.js';
import * as bus from './core/bus.js';
import { loadManifest, item as dataItem, itemsOf, lexicon, isText } from './core/data.js';
import { setBooks, books, parseRef, fmtRef, step } from './core/refs.js';
import { load, save, toHash, fromHash } from './core/state.js';
import { buildLibrary } from './ui/library.js';
import { viewerFor, BUILTIN } from './viewers/index.js';

const PANE_MIME = 'text/x-thebible-pane';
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
function setPassage(r, from) {
  const next = { b: r.b, c: r.c, v: r.v ?? null, ve: r.ve };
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
}

// ---- panes -------------------------------------------------------------------------------------------------
function mountPane(p) {
  const it = itemOf(p.item);
  const viewer = it && viewerFor(it);
  if (!viewer) return false;
  const passageAware = it.type !== 'lexicon';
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
  const head = el('header', {
    class: 'phead', draggable: 'true', title: 'Drag to reorder',
    ondragstart: (e) => { e.dataTransfer.setData(PANE_MIME, p.uid); e.dataTransfer.effectAllowed = 'move'; },
  }, el('h2', {}, it.name), passageAware ? linkBtn : null,
  iconButton('wide', 'Make wider or narrower', () => { p.span = !p.span; root.classList.toggle('wide', !!p.span); persist(); }),
  iconButton('min', 'Collapse or expand', () => { p.min = !p.min; root.classList.toggle('min', !!p.min); persist(); }),
  iconButton('close', `Close ${it.name}`, () => close(p.uid)));
  const root = el('section', { class: `pane t-${it.type}${p.span ? ' wide' : ''}${p.min ? ' min' : ''}`, dataset: { uid: p.uid }, 'aria-label': it.name }, head, bar, body);
  root.addEventListener('pointerdown', () => { if (isText(it)) lastBible = p.uid; });
  panesEl.querySelector('.welcome')?.remove();
  panesEl.append(root);

  const ctx = {
    pane: p, item: it, host: body, bar,
    passage: () => (p.linked || !p.local ? S.passage : p.local),
    goto: (r) => setPassage(r, p),
    save: persist,
    open: (id, cfg) => open(id, cfg),
    link: (r) => `${location.origin}${location.pathname}${toHash(S, r)}`,
  };
  live.set(p.uid, { pane: p, root, inst: viewer.mount(ctx) });
  if (isText(it)) lastBible = p.uid;
  return true;
}

function flash(uidv) {
  const x = live.get(uidv);
  if (!x) return;
  x.root.classList.remove('min');
  x.pane.min = false;
  x.root.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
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

// Reorder panes by dragging their headers.
panesEl.addEventListener('dragover', (e) => { if (e.dataTransfer.types.includes(PANE_MIME)) e.preventDefault(); });
panesEl.addEventListener('drop', (e) => {
  const from = e.dataTransfer.getData(PANE_MIME);
  const target = e.target.closest('.pane');
  if (!from || !target || target.dataset.uid === from) return;
  e.preventDefault();
  const a = live.get(from).root;
  target.before(a);
  S.panes.sort((x, y) => [...panesEl.children].indexOf(live.get(x.uid).root) - [...panesEl.children].indexOf(live.get(y.uid).root));
  persist();
});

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
    el('fieldset', {}, el('legend', {}, 'Library position'), side('right', 'Right'), side('left', 'Left')),
    el('div', { class: 'row' }, el('span', {}, 'Text size'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Smaller text', onclick: () => { S.settings.size = Math.max(0.8, +(S.settings.size - 0.1).toFixed(1)); applySettings(); persist(); } }, 'A−'),
      el('button', { class: 'btn', type: 'button', 'aria-label': 'Larger text', onclick: () => { S.settings.size = Math.min(1.8, +(S.settings.size + 0.1).toFixed(1)); applySettings(); persist(); } }, 'A+')),
    el('button', { class: 'btn', type: 'button', onclick: () => { localStorage.removeItem('thebible:ws:v2'); location.hash = ''; location.reload(); } }, 'Reset workspace'));
}

function wire() {
  $('#goto').addEventListener('submit', (e) => {
    e.preventDefault();
    const r = parseRef($('#ref').value);
    if (r) setPassage(r); else $('#ref').setAttribute('aria-invalid', 'true');
  });
  $('#ref').addEventListener('input', (e) => e.target.removeAttribute('aria-invalid'));
  $('#prev').onclick = () => { const r = step(S.passage, -1); if (r) setPassage(r); };
  $('#next').onclick = () => { const r = step(S.passage, 1); if (r) setPassage(r); };
  $('#share').onclick = () => copy(location.href, 'Link to this workspace copied');
  $('#libbtn').onclick = () => document.body.classList.toggle('lib-open');
  $('#setbtn').onclick = () => { const p = $('#settings-panel'); p.hidden = !p.hidden; };
  document.addEventListener('click', (e) => { if (!e.target.closest('#settings-panel, #setbtn')) $('#settings-panel').hidden = true; });
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !/input|textarea|select/i.test(e.target.tagName)) { e.preventDefault(); $('#ref').focus(); $('#ref').select(); }
    if (e.key === 'Escape') { $('#settings-panel').hidden = true; document.body.classList.remove('lib-open'); }
  });
  bus.on('word', () => {
    const lex = lexicon('strongs');
    if (lex && !S.panes.some((p) => p.item === lex.id)) open(lex.id);
  });
  window.addEventListener('hashchange', () => {
    const h = fromHash(location.hash);
    const have = toHash(S).split('&o=')[1] || '';
    // A pasted workspace link with a different set of panes: reload so it is rebuilt from the link.
    if (h.open && h.open.map((a) => a.join('+')).join(',') !== have) { location.reload(); return; }
    if (h.passage && books().some((b) => b.id === h.passage.b)) setPassage(h.passage);
  });
}

// ---- start -------------------------------------------------------------------------------------------------
(async () => {
  const M = await loadManifest();
  setBooks(M.books);
  $('#booklist').replaceChildren(...M.books.map((b) => el('option', { value: b.name })));
  const h = fromHash(location.hash);
  if (h.passage && M.books.some((b) => b.id === h.passage.b)) S.passage = h.passage;
  if (!M.books.some((b) => b.id === S.passage.b)) S.passage = { b: M.books[0].id, c: 1, v: null };
  if (h.open) S.panes = h.open.filter(([id]) => itemOf(id)).map(([id, ...extra]) => ({ uid: uid(), item: id, linked: true, cfg: extra.length ? { layers: [id, ...extra] } : {} }));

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
  persist();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
})().catch((err) => {
  panesEl.replaceChildren(el('section', { class: 'welcome' }, el('h2', {}, 'No content found'),
    el('p', {}, `Could not load data/manifest.json (${err.message}). Run python3 scripts/build.py, then serve the site/ folder.`)));
});
