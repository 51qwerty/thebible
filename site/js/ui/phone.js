// The phone layout (core/phone.js): the reading on top, and every other panel as a tab of one study area below it, which
// is minimised, half the screen, or all of it. Panels stay where they are in the page; this module only marks them and
// css/phone.css places them, so nothing here has an effect on a tablet or a desktop.
import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { isPhone, phoneQuery } from '../core/phone.js';
import { tr } from '../core/i18n.js';

export const LEVELS = ['min', 'split', 'full'];
const DRAG = 8; // px before a press on the handle counts as a drag

let app = null; // what main.js lends: see initPhone
let bar = null;
let level = 1; // index into LEVELS
let active = null; // uid of the study panel shown
let reading = null; // uid of the Bible on top
let chrome = [];

const landscape = () => window.matchMedia('(orientation: landscape)').matches;
const panes = () => [...app.panes.querySelectorAll(':scope > .pane')];
const byUid = (uid) => panes().find((p) => p.dataset.uid === uid);
const primary = () => byUid(reading);
const tabbed = () => panes().filter((p) => p.dataset.uid !== reading);

export const phoneState = () => ({ study: level, ...(history.state?.raised ? { raised: true } : {}) });
export const phoneLevel = () => LEVELS[level];

// ---- the verse in hand stays visible ---------------------------------------------------------------------------------
export function keepVerse() {
  const body = primary()?.querySelector('.pbody');
  if (!body?.clientHeight) return;
  const verse = body.querySelector('.w.sel, .cell.sel')?.closest('.verse') || body.querySelector('.verse.focus');
  if (!verse) return;
  const box = body.getBoundingClientRect();
  const r = verse.getBoundingClientRect();
  if (r.top >= box.top && r.bottom <= box.bottom) return;
  body.scrollTop += r.top - box.top - Math.max(0, Math.min(box.height - r.height, box.height * 0.2));
}

// ---- levels, and Back ----------------------------------------------------------------------------------------------
// Raising the study area is a history entry, so Back (button or gesture) lowers it one step before it leaves a passage.
function paint() {
  const has = tabbed().length > 0;
  document.body.dataset.study = has ? LEVELS[level] : 'none';
  draw();
}
function show(n) {
  level = n;
  paint();
  requestAnimationFrame(keepVerse);
}
export function setLevel(name) {
  const n = LEVELS.indexOf(name);
  if (!isPhone() || n < 0) return;
  if (n === level) { paint(); return; }
  app.settled(() => {
    if (n > level) {
      app.push({ study: n, raised: true }); // before showing it, so the entry left behind keeps the lower level
      show(n);
    } else if (history.state?.raised && history.state.study === level) {
      app.goBack(() => setLevel(name)); // give back the entry that raised it, then go on if that is not low enough
    } else {
      show(n);
      history.replaceState({ ...history.state, study: n }, '');
    }
  });
}
// Called by main.js when Back or Forward arrives at an entry.
export function restoreLevel(state) {
  if (!isPhone() || state.study === undefined || state.study === level) return;
  show(state.study);
}

// ---- tabs ----------------------------------------------------------------------------------------------------------
const label = (pane) => app.tabName(pane.dataset.uid);

function draw() {
  if (!bar) return;
  const tabs = tabbed();
  bar.hidden = !tabs.length;
  const row = bar.querySelector('.sb-tabs');
  row.replaceChildren(...tabs.map((p) => el('button', { type: 'button', role: 'tab', class: 'sb-tab', 'aria-selected': p.dataset.uid === active,
    onclick: () => { select(p.dataset.uid); if (level === 0) setLevel('split'); } }, label(p))));
  row.querySelector('[aria-selected=true]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  const link = byUid(active)?.querySelector('.phead .lk');
  const lk = bar.querySelector('.sb-link');
  lk.hidden = !link;
  if (link) {
    lk.replaceChildren(link.firstChild.cloneNode(true));
    lk.setAttribute('aria-label', link.getAttribute('aria-label'));
    lk.setAttribute('aria-pressed', link.getAttribute('aria-pressed'));
  }
  bar.querySelector('.sb-close').setAttribute('aria-label', byUid(active) ? tr('Close {0}', byUid(active).getAttribute('aria-label')) : tr('Close'));
}
function select(uid) {
  active = uid;
  for (const p of panes()) p.classList.toggle('active', p.dataset.uid === uid);
  draw();
}

// Which panel is the Bible on top, and which tab is showing, after panels come and go.
function sync() {
  if (!isPhone()) return;
  const all = panes();
  if (!byUid(reading) || byUid(reading).classList.contains('tool')) reading = all.find((p) => !p.classList.contains('tool'))?.dataset.uid ?? null;
  for (const p of all) p.classList.toggle('primary', p.dataset.uid === reading);
  if (!tabbed().some((p) => p.dataset.uid === active)) active = tabbed().at(-1)?.dataset.uid ?? null;
  document.body.classList.toggle('no-bible', !reading);
  select(active);
  paint();
  paintVersion();
}

// A panel was opened or asked for: show it.
export function reveal(uid) {
  const none = document.body.dataset.study === 'none'; // no study panel was showing
  sync();
  closeOptions();
  if (uid === reading) {
    if (level === 2) setLevel('split');
    return;
  }
  select(uid);
  if (none) level = 0;
  if (level === 0) setLevel('split');
  else { paint(); requestAnimationFrame(keepVerse); }
}

function closeTab() {
  if (!active) return;
  app.close(active);
  sync();
  // The last one: give back the history entry that raised the study area.
  if (!tabbed().length && history.state?.raised) app.goBack(() => {});
}

// ---- the handle ----------------------------------------------------------------------------------------------------
function handle() {
  const h = el('button', { type: 'button', class: 'sb-handle', 'aria-label': tr('Resize the study panel') }, el('span', {}));
  let start = null;
  let moved = false;
  h.addEventListener('pointerdown', (e) => {
    if (e.button > 0) return;
    start = { y: e.clientY, h: app.panes.clientHeight - bar.getBoundingClientRect().top + app.panes.getBoundingClientRect().top };
    moved = false;
    h.setPointerCapture?.(e.pointerId);
  });
  h.addEventListener('pointermove', (e) => {
    if (!start || (!moved && Math.abs(e.clientY - start.y) < DRAG)) return;
    moved = true;
    const height = Math.max(bar.offsetHeight, Math.min(app.panes.clientHeight, start.h + start.y - e.clientY));
    app.panes.style.setProperty('--study', `${height}px`);
    document.body.classList.add('dragging-study');
  });
  const end = (e) => {
    if (!start) return;
    const from = start;
    start = null;
    if (!moved) return;
    const height = from.h + from.y - e.clientY;
    const area = app.panes.clientHeight;
    const stops = [bar.offsetHeight, area * 0.49, area];
    const near = stops.map((s, i) => [Math.abs(s - height), i]).sort((a, b) => a[0] - b[0])[0][1];
    document.body.classList.remove('dragging-study');
    app.panes.style.removeProperty('--study');
    setLevel(LEVELS[near]);
  };
  h.addEventListener('pointerup', end);
  h.addEventListener('pointercancel', end);
  h.addEventListener('click', () => { // a tap (or Enter) steps through the three heights
    if (moved) { moved = false; return; }
    setLevel(LEVELS[level === 0 ? 1 : level === 1 ? 2 : 0]);
  });
  return h;
}

function studyBar() {
  return el('div', { class: 'studybar', hidden: true },
    handle(),
    el('div', { class: 'sb-row' },
      el('div', { class: 'sb-tabs', role: 'tablist', 'aria-label': tr('Study panels') }),
      el('button', { type: 'button', class: 'sb-btn sb-link', onclick: () => { byUid(active)?.querySelector('.phead .lk')?.click(); draw(); } }),
      el('button', { type: 'button', class: 'sb-btn sb-min', 'aria-label': tr('Minimise the study panel'), onclick: () => setLevel(level === 0 ? 'split' : 'min') }, '▾'),
      el('button', { type: 'button', class: 'sb-btn sb-close', onclick: closeTab }, '×'),
      el('button', { type: 'button', class: 'sb-btn sb-add', 'aria-label': tr('Add a reference from the Library'), onclick: () => app.library() }, '+')));
}

// ---- the Bible's own options, behind the version button -------------------------------------------------------------
let options = false;
function closeOptions() {
  if (!options) return;
  options = false;
  document.body.classList.remove('options-on');
  $('#verbtn')?.setAttribute('aria-expanded', 'false');
  app.overlayDone(closeOptions);
}
function openOptions() {
  if (options) return app.closeOverlay();
  if (!primary()) return;
  options = true;
  document.body.classList.add('options-on');
  $('#verbtn').setAttribute('aria-expanded', 'true');
  app.openOverlay(closeOptions);
}
const $ = (s) => document.querySelector(s);
// Something asked for the Bible's options (a search from the top box shows its results there).
bus.on('bibleOptions', () => { if (isPhone() && !options) openOptions(); });
function paintVersion() {
  const b = $('#verbtn');
  if (!b) return;
  const chips = [...(primary()?.querySelectorAll('.pbar .chip') || [])].map((c) => c.firstChild?.textContent || '');
  b.textContent = `${chips[0] || tr('Bible')}${chips.length > 1 ? ` +${chips.length - 1}` : ''} ▾`;
  b.disabled = !primary();
}

// ---- the top bar ---------------------------------------------------------------------------------------------------
let more = null;
function closeMore() {
  if (!more) return;
  const m = more;
  more = null;
  m.remove();
  app.overlayDone(closeMore);
}
function openMore() {
  if (more) return app.closeOverlay();
  const item = (text, fn) => el('button', { type: 'button', role: 'menuitem', onclick: (e) => { e.stopPropagation(); app.closeOverlay(); app.settled(fn); } }, text);
  more = el('div', { class: 'menu moremenu', role: 'menu', 'aria-label': tr('More') },
    $('#backbtn').hidden ? null : item(tr('Back'), () => history.back()),
    item(tr('Copy link'), () => $('#share').click()),
    item(tr('Settings'), () => $('#setbtn').click()),
    item(tr('Help'), () => app.help()));
  document.body.append(more);
  app.openOverlay(closeMore);
}

function buildChrome() {
  if (chrome.length) return;
  const btn = (id, attrs, text) => el('button', { id, type: 'button', class: 'btn phone-only', ...attrs }, text);
  const ref = btn('refbtn', { 'aria-haspopup': 'dialog', onclick: () => app.books() }, '');
  const ver = btn('verbtn', { 'aria-haspopup': 'dialog', 'aria-expanded': false, 'aria-label': tr('Bible version and display options'), onclick: openOptions }, `${tr('Bible')} ▾`);
  const dots = btn('morebtn', { 'aria-haspopup': 'menu', 'aria-label': tr('More: back, copy link, settings, help'), onclick: (e) => { e.stopPropagation(); openMore(); } }, '⋯');
  $('#prev').after(ref);
  $('.tools').prepend(ver);
  $('.tools').append(dots);
  chrome = [ref, ver, dots];
}
export function paintReference(text) {
  const b = $('#refbtn');
  if (b) b.textContent = `${text} ▾`;
}

// ---- the keyboard ----------------------------------------------------------------------------------------------------
// The page is as tall as what is visible, so a field in the study area is not hidden behind the keyboard.
function fitViewport() {
  const v = window.visualViewport;
  if (!isPhone()) document.body.style.removeProperty('--app-h');
  else if (v && Math.abs(v.scale - 1) < 0.01) document.body.style.setProperty('--app-h', `${Math.round(v.height)}px`);
}

function apply() {
  const on = isPhone();
  document.body.classList.toggle('is-phone', on);
  document.body.classList.toggle('side-by-side', on && landscape());
  fitViewport();
  if (on) {
    buildChrome();
    app.panes.append(bar);
    sync();
    app.reference();
  } else {
    closeOptions();
    closeMore();
    bar?.remove();
    for (const p of panes()) p.classList.remove('primary', 'active');
    delete document.body.dataset.study;
    document.body.classList.remove('no-bible');
    app.relayout();
  }
}

// `lent`: { panes, tabName(uid), close(uid), library(), books(), help(), reference(), relayout(), push(state), settled(fn),
//           goBack(then), openOverlay(close), closeOverlay(), overlayDone(close) }
export function initPhone(lent) {
  app = lent;
  bar = studyBar();
  new MutationObserver(sync).observe(app.panes, { childList: true });
  phoneQuery()?.addEventListener?.('change', apply);
  window.matchMedia('(orientation: landscape)').addEventListener?.('change', apply);
  window.visualViewport?.addEventListener('resize', () => { fitViewport(); if (isPhone()) requestAnimationFrame(keepVerse); });
  // Typing in a study panel needs the whole screen while the keyboard is up.
  app.panes.addEventListener('focusin', (e) => {
    if (isPhone() && !landscape() && e.target.matches('input:not([type=checkbox]):not([type=radio]), textarea') && e.target.closest('.pane.active')) setLevel('full');
  });
  bus.on('passage', () => closeOptions());
  apply();
}
