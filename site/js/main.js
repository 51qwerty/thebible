import { $, el, iconButton, copy, toast } from './core/dom.js';
import * as bus from './core/bus.js';
import { loadManifest, item as dataItem, itemsOf, lexicon, isText, hasZero, getBook, getBackground, getGuide } from './core/data.js';
import { setBooks, setBookNames, books, parseRef, fmtRef, step, validChapter } from './core/refs.js';
import { load, save, hasSaved, toHash, fromHash, KEY as WS_KEY } from './core/state.js';
import { sameChapter, samePassage, remember, topVerse, scrollToVerse } from './core/place.js';
import { IS_STAGE, buildInfo, otherCopy } from './core/env.js';
import { buildLibrary } from './ui/library.js';
import { viewerFor, BUILTIN, translateBuiltin } from './viewers/index.js';
import { sheet } from './ui/sheet.js';
import { picker } from './ui/picker.js';
import { help } from './ui/help.js';
import { start } from './ui/start.js';
import { NAMES } from './ui/books.js';
import { defaultText, setDefault } from './ui/versions.js';
import { bibleLanguages, detectLanguage, setReaderLang, readerLang, mineFirst, isMine, baseLang, parseTag, languageLabel, englishName, langName, setNameLanguage } from './core/lang.js';
import { findTopic } from './viewers/reader.js';
import { findPanel } from './ui/find.js';
// phone bottom sheet for study tools, word popup, offline download, renumbering notice (app shell block)
import { decorate as toolDecorate, showTool, closeTools, isTool, initTools } from './ui/tools.js';
import { showWordPop } from './ui/wordpop.js';
import { initHoldLookup } from './ui/holdlookup.js';
import { offlineSection } from './ui/offline.js';
import { renumberNotice } from './ui/notice.js';
import { isPhone } from './core/phone.js';
import { initPhone, phoneState, restoreLevel, reveal, paintReference } from './ui/phone.js';
import { tr, uiRtl, uiLang, loadStrings, translatePage, bookNames, bookAbbreviations } from './core/i18n.js';

const APP_VERSION = '3.0';
const S = load();
setDefault(S.settings.bible);
const live = new Map(); // uid -> { pane, root, inst }
let lib;
let lastBible = null;
const panesEl = $('#panes');
const itemOf = (id) => dataItem(id) || BUILTIN[id];
const uid = () => `p${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`;

const reading = () => defaultText(itemsOf('bible', 'translation'));

// ---- what is saved, and the browser's history ----------------------------------------------------------------
// Someone who arrives by a link sees what it points to, but their own layout and place stay saved: the layout until
// they choose to keep the link's, the place until they read on or go elsewhere.
let visit = null; // { panes?, passage?, place?, moved }
function store() {
  const out = { ...S };
  if (visit?.panes) out.panes = visit.panes;
  if (visit?.passage && !visit.moved) Object.assign(out, { passage: visit.passage, place: visit.place });
  save(out);
}
function movedOn() {
  if (!visit || visit.moved) return;
  visit.moved = true;
  if (visit.passage) S.recent = remember(S.recent, visit.place || visit.passage);
}

// Each jump to another passage is a history entry, so Back (also the phone's) returns instead of leaving the site.
// An open Library or dialog on a phone is one more entry ("over"), so Back closes it.
let depth = 0; // entries of ours behind this one
let overlay = null; // closes what is open over the page
const address = () => (S.panes.length ? toHash(S) : `${location.pathname}${location.search || ''}`);
const snapshot = () => ({
  tb: 1, n: depth, at: S.passage, top: S.place, visit: !!visit, over: !!history.state?.over,
  loc: Object.fromEntries(S.panes.filter((p) => !p.linked && p.local).map((p) => [p.uid, p.local])),
  ...(isPhone() ? phoneState() : {}),
});
const stamp = () => history.replaceState(snapshot(), '', address());
function pushEntry() {
  noteTop();
  stamp();
  depth++;
  if (history.state?.over) history.replaceState({ ...history.state, over: false, raised: false }, ''); // takes the place of the overlay
  else history.pushState({ ...history.state, raised: false }, '', address());
}
function openOverlay(close) {
  const old = overlay;
  overlay = close;
  if (old) return old(); // its history entry serves the new one
  stamp();
  history.pushState({ ...snapshot(), over: true }, '', address());
}
function closeOverlay() {
  const close = overlay;
  if (!close) return;
  overlay = null;
  close();
  if (history.state?.over) { leaving = true; history.back(); }
}
const goBack = (fn) => { leaving = true; waiting.push(fn); history.back(); };
// Back is not immediate: what must follow an overlay's history entry waits for it to be gone.
let leaving = false;
const waiting = [];
const settled = (fn) => (leaving ? waiting.push(fn) : fn());
// An overlay that closed by itself (a menu item was chosen, a tap outside) gives its history entry back.
function overlayDone(close) { if (overlay === close) closeOverlay(); }
function push(extra) {
  stamp();
  history.pushState({ ...snapshot(), raised: false, ...extra, over: false }, '', address());
  depth++;
  history.replaceState({ ...history.state, n: depth }, '');
  paintChrome();
}

function persist() {
  store();
  stamp();
  lib?.draw();
  paintChrome();
}

// ---- the verse at the top of the screen ------------------------------------------------------------------------
let touched = false; // only what the reader scrolled to counts, not where the program put them
let topTimer = 0;
const headerHeight = () => $('.top')?.getBoundingClientRect().bottom || 0;
function readingPane() {
  const reads = (x) => x && x.pane.linked && !x.pane.min && isText(itemOf(x.pane.item));
  return reads(live.get(lastBible)) ? live.get(lastBible) : [...live.values()].find(reads);
}
function noteTop() {
  clearTimeout(topTimer);
  topTimer = 0;
  if (!touched) return;
  const x = readingPane();
  const at = x && topVerse(x.root.querySelector('.pbody'), headerHeight());
  if (!at) return;
  S.place = at;
  S.recent = remember(S.recent, at, !visit || visit.moved); // a mere visit does not push out the reader's own entry
  store();
  stamp();
}
function watchTop() {
  const user = () => { touched = true; };
  for (const e of ['wheel', 'touchstart', 'pointerdown', 'keydown']) panesEl.addEventListener(e, user, { capture: true, passive: true });
  const later = () => { if (touched && !topTimer) topTimer = setTimeout(noteTop, 400); };
  panesEl.addEventListener('scroll', later, { capture: true, passive: true }); // scroll does not bubble
  window.addEventListener('scroll', later, { passive: true });
  window.addEventListener('pagehide', noteTop);
}
const restoreTop = (at) => {
  const x = at && readingPane();
  if (x) scrollToVerse(x.root.querySelector('.pbody'), at, headerHeight());
};

// ---- passage -----------------------------------------------------------------------------------------------
// A reference tapped in a study pane shows a Bible, which on a phone may be far off screen, and offers the way back.
let back = null; // { uid, passage }
const STUDY = ['lexicon', 'crossrefs', 'map', 'guide', 'background', 'builtin', 'people', 'timeline']; // builtin: links in My notes

function dropBack() {
  back = null;
  $('#back')?.remove();
}
function showPassage(from) {
  const reads = (x) => x && x.pane.linked && isText(itemOf(x.pane.item));
  let target = reads(live.get(lastBible)) ? live.get(lastBible) : [...live.values()].find(reads);
  if (!target) {
    const first = reading();
    const p = first && open(first.id);
    target = p && live.get(p.uid);
  }
  if (target) flash(target.pane.uid);
  $('#back')?.remove();
  const name = itemOf(live.get(back.uid)?.pane.item)?.short || itemOf(live.get(back.uid)?.pane.item)?.name || tr('study##the panel to go back to');
  document.body.append(el('div', { id: 'back', class: 'backbar' },
    el('button', { class: 'btn', type: 'button', onclick: () => {
      const { uid: u, passage } = back;
      dropBack();
      setPassage(passage);
      flash(u);
    } }, tr('← Back to {0}', name)),
    el('button', { class: 'x', type: 'button', 'aria-label': tr('Dismiss'), onclick: dropBack }, '×')));
}

// Make sure a passage chosen by name can be seen: a linked Bible must be open, and (unless only stepping on) one
// that has the book. The Apocrypha is in few texts.
function ensureReading(b, needBook, c) {
  const open_ = [...live.values()].filter((x) => x.pane.linked && isText(itemOf(x.pane.item)));
  // chapter 0 (Sirach's Prologue) is only in the texts that have it
  const holds = (id) => itemOf(id)?.books?.includes(b) && (c !== 0 || hasZero(id, b));
  const has = (x) => (x.pane.cfg?.layers || [x.pane.item]).some(holds);
  const fits = open_.find((x) => x.pane.uid === lastBible && has(x)) || open_.find(has);
  if (fits) return fits.pane.uid;
  if (open_.length && !needBook) return null;
  const all = itemsOf('bible', 'translation');
  // a chosen default first; otherwise every text in the reader's language (one may hold only one Testament); then the
  // usual default, English, and the editions with the Apocrypha
  const first = reading();
  const own = S.settings.bible ? [] : mineFirst(all).filter(isMine);
  const texts = [...(S.settings.bible || isMine(first) ? [first] : []), ...own, first, ...['kjv', 'asv', 'web-ob', 'kjv-ob', 'webbe', 'dra'].map(dataItem), ...all];
  const it = texts.find((i) => i && holds(i.id));
  return it ? open(it.id)?.uid : null;
}

function setPassage(r, from, { needBook = true } = {}) {
  const study = from && from.linked && STUDY.includes(itemOf(from.item)?.type);
  if (study && back?.uid !== from.uid) back = { uid: from.uid, passage: { ...S.passage } };
  if (!from) dropBack(); // the reader has moved on by other means
  // a range that ends in a later chapter (r.ec) marks only its first verse: its end is not a verse of this chapter
  const next = { b: r.b, c: r.c, v: r.v ?? null, ve: r.ec ? undefined : r.ve };
  const at = from && !from.linked ? from.local || S.passage : S.passage;
  if (!samePassage(at, next)) pushEntry();
  touched = false;
  if (from && !from.linked) {
    from.local = next;
    live.get(from.uid)?.inst.refresh?.();
    persist();
    return;
  }
  movedOn();
  S.passage = next;
  S.place = null;
  S.recent = remember(S.recent, next);
  $('#ref').value = fmtRef(next);
  for (const x of live.values()) if (x.pane.linked) x.inst.refresh?.();
  persist();
  bus.emit('passage', next);
  if (study) showPassage(from);
  else if (!from) return ensureReading(next.b, needBook, next.c);
}

// Open a book by name, as the Library's apocrypha list does: in a Bible that has it, at its first chapter with text
// (Psalm 151 is chapter 151 in some Bibles and 1 in others).
async function readBook(b) {
  const at = setPassage({ b, c: 1 });
  const pane = live.get(at)?.pane;
  if (!pane) return;
  flash(at);
  const id = (pane.cfg?.layers || [pane.item]).find((x) => itemOf(x)?.books?.includes(b));
  const chapters = (await getBook(id, b))?.c;
  const c = chapters ? chapters.findIndex((ch) => ch?.some(Boolean)) + 1 : 0;
  if (c > 1 && S.passage.b === b && S.passage.c === 1) setPassage({ b, c });
}

// Open a work that is one division of a background item (the Testaments, inside the Ante-Nicene Fathers) at that division.
async function readPart(id, work, label) {
  const index = await getBackground(id, 'index').catch(() => null);
  const b = index?.works.find((w) => w.id === work)?.langs.en.books.findIndex(([, name]) => name === label) ?? -1;
  const shown = S.panes.find((x) => x.item === id);
  if (shown) close(shown.uid); // a pane already open keeps its own place, so it is opened afresh
  open(id, b < 0 ? {} : { at: { w: work, l: 'en', b } });
}

// A pane was scrolled into another chapter: update the reference and bring the other linked panes along, without
// reloading the pane being read (or redrawing the library, which persist() would do).
function readTo(r, from) {
  const next = { b: r.b, c: r.c, v: null };
  if (!from.linked) from.local = next;
  else {
    if (S.passage.b === next.b && S.passage.c === next.c) return;
    movedOn();
    S.passage = next;
    if (document.activeElement !== $('#ref')) $('#ref').value = fmtRef(next);
    paintReference(fmtRef(next));
    for (const x of live.values()) if (x.pane.linked && x.pane !== from) (x.inst.follow || x.inst.refresh)?.();
  }
  store();
  stamp();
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
    const x = uiRtl() ? Math.max(0, W - (k + 1) * (w + GAP)) : GAP + k * (w + GAP); // the first column is where reading starts
    const y = Math.max(GAP, ...S.panes.filter((q) => q !== p && q.rect && x < q.rect.x + q.rect.w && x + w > q.rect.x).map((q) => q.rect.y + q.rect.h + GAP));
    if (!best || y < best.y) best = { x, y };
  }
  p.rect = { x: best.x, y: best.y, w, h };
}
function widen(p) { // a new pane that is read from side to side (the timeline) takes the free room beside it
  const r = p.rect;
  r.h = 680;
  if (uiRtl()) return;
  const beside = S.panes.filter((q) => q !== p && q.rect && q.rect.x > r.x && q.rect.y < r.y + r.h && q.rect.y + q.rect.h > r.y).map((q) => q.rect.x);
  r.w = Math.max(r.w, Math.min(panesEl.clientWidth, ...beside) - GAP - r.x);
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
    if (narrow() || isPhone() || e.button > 0 || e.target.closest('button, select, input, label')) return;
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
  const passageAware = !['lexicon', 'guide', 'background', 'about'].includes(it.type);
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
    const label = p.linked ? tr('Moves along with your reading. Select to keep this panel where it is.') : tr('Staying where it is. Select to move along with your reading again.');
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
  const head = el('header', { class: 'phead', title: tr('Drag to move') }, el('h2', {}, it.name), passageAware ? linkBtn : null,
    iconButton('wide', tr('Change size: small, medium, large, full width'), cycleSize, 'sizebtn'),
    iconButton('min', tr('Collapse or expand'), () => { p.min = !p.min; root.classList.toggle('min', !!p.min); fit(); persist(); }, 'minbtn'),
    iconButton('close', tr('Close {0}', it.name), () => close(p.uid)));
  const grip = el('div', { class: 'grip', title: tr('Drag to resize') });
  const root = el('section', { class: `pane t-${it.type}${isText(it) ? '' : ' tool'}${p.min ? ' min' : ''}`, dataset: { uid: p.uid }, 'aria-label': it.name }, head, bar, body, grip);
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
  toolDecorate(root);
  live.set(p.uid, { pane: p, root, inst: null });
  if (!p.rect) { place(p); if (viewer.wide) widen(p); }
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
  hideLibrary(); // on a phone the Library covers the panes
  if (covered) focusPane(uidv);
  if (isPhone()) settled(() => reveal(uidv)); // phone: the reading stays on top, the panel is a tab under it
  else if (narrow() && isTool(x.root)) showTool(x.root); // narrow: study tools slide up over the reading
  else {
    if (narrow()) closeTools();
    x.root.scrollIntoView({ block: narrow() ? 'start' : 'nearest', behavior: 'smooth' });
  }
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
  const version = reading();
  const opener = (it) => (it ? () => open(it.id) : null);
  panesEl.append(start({
    version,
    onGospel: () => {
      const uidv = setPassage({ b: 'John', c: 1 }) || open(version.id)?.uid;
      if (uidv) focusPane(uidv);
    },
    onFind: showBooks,
    onNew: dataItem('find-help') ? showNewReader : null,
    onSmaller: () => resize(-0.1),
    onBigger: () => resize(0.1),
    onHelp: showHelp,
    onPlan: BUILTIN.plans ? () => open('plans') : null,
    onTopics: opener(dataItem('find-help')),
    onDaily: opener(dataItem('daily-light')),
    onSermons: opener(dataItem('spurgeon')),
    onMaps: opener(itemsOf('map')[0]),
  }));
}

// "New to the Bible?": the topic page "Coming to Christ", John, Open Bible Stories and the gospel books of the Library.
async function showNewReader() {
  const done = (fn) => () => { closeOverlay(); settled(fn); };
  const help = itemsOf('guide').find((i) => i.help);
  const topic = help && (await getGuide(help.id).catch(() => null))?.pages.find((p) => p.title === 'Coming to Christ');
  const all = itemsOf('guide').filter((i) => i.id.startsWith('book-obs-'));
  const stories = mineFirst(all).find(isMine) || all.find((i) => i.id === 'book-obs-en');
  const gospel = ['ccel-spurgeon-all-of-grace', 'book-spurgeon-wicket-gate', 'ccel-bonar-way-of-peace', 'ccel-baxter-unconverted'].map((id) => itemsOf('guide').find((i) => i.id === id)).filter(Boolean);
  const row = (label, fn) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: done(fn) }, label));
  noteTop();
  showSheet(tr('New to the Bible?'), el('ul', { class: 'plist' },
    topic ? row(topic.title, () => { if (open(help.id)) bus.emit('guide:open', { item: help.id, page: topic.id }); }) : null,
    row(tr('Read a Gospel'), () => { const uidv = setPassage({ b: 'John', c: 1 }) || readingPane()?.pane.uid; if (uidv) focusPane(uidv); }),
    stories ? row(stories.name, () => open(stories.id)) : null,
    ...gospel.map((i) => row(i.name, () => open(i.id)))));
}

// ---- dialogs -----------------------------------------------------------------------------------------------
function showSheet(title, body) {
  if ($('#settings-panel').contains(document.activeElement)) $('#setbtn').focus(); // where focus returns to
  setSettings(false);
  const d = sheet(title, body, closeOverlay);
  openOverlay(d.remove);
}
const showHelp = () => showSheet(tr('Help'), help());
function showBooks() {
  noteTop(); // so the list of recent passages is up to date
  const typed = el('input', { type: 'text', list: 'booklist', placeholder: tr('Go to a passage, e.g. John 3:16'), 'aria-label': tr('Go to a passage'), autocomplete: 'off' });
  const goTo = isPhone() ? el('form', { class: 'picker-goto', onsubmit: (e) => {
    e.preventDefault();
    closeOverlay();
    settled(() => { $('#ref').value = typed.value; $('#goto').requestSubmit(); });
  } }, typed, el('button', { class: 'btn', type: 'submit' }, tr('Go'))) : null;
  const books_ = picker({
    passage: S.passage,
    recent: S.recent,
    onPick: (r, resume) => {
      const opened = setPassage({ b: r.b, c: r.c, v: null });
      closeOverlay();
      const uidv = opened || readingPane()?.pane.uid;
      if (!uidv) return;
      flash(uidv);
      focusPane(uidv);
      if (resume && r.v > 1) restoreTop(r);
    },
  });
  showSheet(tr('Books of the Bible'), goTo ? el('div', {}, goTo, books_) : books_);
}

// Words in the top box that are not a passage: offer what the site has on them (ui/find.js).
async function showFound(typed) {
  noteTop();
  const done = (fn) => () => { closeOverlay(); settled(fn); };
  showSheet(tr('Find “{0}”', typed), await findPanel(typed, {
    bible: (q) => done(() => {
      const uidv = readingPane()?.pane.uid || ensureReading(S.passage.b, true, S.passage.c);
      if (!uidv) return;
      flash(uidv);
      bus.emit('bibleSearch', { uid: uidv, q });
      if (isPhone()) bus.emit('bibleOptions');
    }),
    topic: (t) => done(() => { if (open(t.item)) bus.emit('guide:open', t); }),
    passage: (r) => done(() => setPassage(r)),
    entry: (d) => done(() => { if (open(d.item)) bus.emit('dictAt', d); }),
    work: (id) => done(() => open(id)),
  }));
}

// ---- chrome ------------------------------------------------------------------------------------------------
function applySettings() {
  document.body.dataset.side = S.settings.side;
  document.documentElement.style.setProperty('--size', S.settings.size);
}
function resize(by) {
  S.settings.size = Math.max(0.8, Math.min(1.8, +(S.settings.size + by).toFixed(1)));
  applySettings();
  persist();
}
function setSettings(open_) {
  $('#settings-panel').hidden = !open_;
  paintChrome();
}
function hideLibrary() {
  const shown = document.body.classList.contains('lib-open');
  document.body.classList.remove('lib-open');
  if (shown && overlay === hideLibrary) closeOverlay();
  paintChrome();
}
function paintChrome() {
  paintReference(fmtRef(S.passage));
  $('#backbtn').hidden = depth <= 0;
  $('#setbtn').setAttribute('aria-expanded', String(!$('#settings-panel').hidden));
  // wide screens always show the Library
  $('#libbtn').setAttribute('aria-expanded', String(!narrow() || document.body.classList.contains('lib-open')));
}

// Shown under the top bar after arriving by a link: the way back to the reader's own place and layout.
function linkBar() {
  $('#linkbar')?.remove();
  if (!visit?.panes && !visit?.passage) return;
  const bar = el('div', { id: 'linkbar', class: 'linkbar', role: 'region', 'aria-label': tr('You opened a link') });
  const btn = (label, fn) => el('button', { class: 'btn', type: 'button', onclick: fn }, label);
  const mine = visit.passage && (visit.place || visit.passage);
  const resume = mine && btn(tr('Continue where you left off: {0}', fmtRef(mine)), () => {
    if (visit.panes) resume.remove();
    else bar.remove();
    const uidv = setPassage({ b: mine.b, c: mine.c, v: null }) || readingPane()?.pane.uid;
    delete visit.passage; // taken up
    if (uidv) flash(uidv);
    if (mine.v > 1) restoreTop(mine);
  });
  const parts = [el('span', {}, visit.panes ? tr('This link arranged the screen its own way. Your own layout is kept for next time.') : tr('You opened a link.')), resume];
  if (visit.panes) {
    parts.push(
      btn(tr('Use my layout now'), () => {
        store();
        history.replaceState(null, '', `${location.pathname}${location.search || ''}`);
        location.reload();
      }),
      btn(tr('Keep this layout'), () => { delete visit.panes; persist(); linkBar(); }));
  }
  bar.append(...parts.filter(Boolean), el('button', { class: 'x', type: 'button', 'aria-label': tr('Dismiss'), onclick: () => bar.remove() }, '×'));
  $('.top')?.after?.(bar);
}

// ---- the reader's language ---------------------------------------------------------------------------------
const preferred = () => (navigator.languages?.length ? [...navigator.languages] : [navigator.language]).filter(Boolean);
let linkArranged = false; // the panes came from someone's link, so a change of language leaves them alone

// Settles settings.lang once, before anything is drawn. A first visit takes the browser's language and asks about it;
// a reader who was here before this setting existed stays in English, as they were.
function initLanguage(items, returning) {
  const available = bibleLanguages(items);
  if (!S.settings.lang && !returning) S.settings.langAsk = true;
  if (!available.includes(S.settings.lang)) S.settings.lang = (S.settings.langAsk && detectLanguage(preferred(), available)) || 'en';
  setReaderLang(S.settings.lang, preferred());
}

// A reload redraws every list in the new order. Saved panes and place are kept.
function chooseLanguage(lang) {
  delete S.settings.langAsk;
  if (lang === S.settings.lang) { persist(); return; }
  const before = reading()?.id;
  S.settings.lang = lang;
  setReaderLang(lang, preferred());
  // a default Bible chosen in another language would override the new one
  if (S.settings.bible && baseLang(dataItem(S.settings.bible)?.lang) !== parseTag(lang).base) { delete S.settings.bible; setDefault(null); }
  // on a first visit, the Bible the program opened by itself follows the choice
  const only = S.panes.length === 1 ? S.panes[0] : null;
  const next = reading()?.id;
  if (only && !linkArranged && only.item === before && next !== before && dataItem(next)?.books?.includes(S.passage.b)) { only.item = next; delete only.cfg.layers; }
  store();
  history.replaceState(null, '', address());
  location.reload();
}

const languageSelect = (props) => el('select', props,
  ...bibleLanguages(itemsOf('bible', 'translation')).map((t) => el('option', { value: t, selected: t === readerLang() }, languageLabel(t))));

// A language's name for a sentence of ours, in the language of the labels.
const nameHere = (tag) => (uiLang() === 'en' ? englishName(tag) : langName(tag));

// First visit: say which language was found and let the reader change it.
function languageBar() {
  $('#langbar')?.remove();
  if (!S.settings.langAsk) return;
  const lang = readerLang();
  const texts = itemsOf('bible', 'translation').filter(isMine);
  const wanted = parseTag(preferred()[0]).base;
  let note = tr('Choose the language of your Bible.');
  if (wanted && parseTag(lang).base !== wanted) note = tr('There is no Bible in {0} here yet, so {1} is shown.', nameHere(wanted), nameHere(lang));
  else if (lang !== 'en' && !texts.some((t) => t.books?.includes('John'))) note = tr('The {0} text here has no New Testament, so that opens in English.', nameHere(lang));
  const select = languageSelect({ id: 'langpick' });
  const bar = el('div', { id: 'langbar', class: 'linkbar', role: 'region', 'aria-label': tr('Your language') },
    el('label', { for: 'langpick' }, note), select,
    el('button', { class: 'btn', type: 'button', onclick: () => { const v = select.value; bar.remove(); chooseLanguage(v); } }, tr('Use this language')),
    el('span', { class: 'muted' }, tr('You can change it later in Settings.')));
  $('.top')?.after?.(bar);
}

function buildSettings() {
  const panel = $('#settings-panel');
  const side = (v, label) => el('label', {}, el('input', { type: 'radio', name: 'side', value: v, checked: S.settings.side === v, onchange: () => { S.settings.side = v; applySettings(); persist(); } }), ` ${label}`);
  panel.replaceChildren(
    el('h2', {}, tr('Settings')),
    el('label', { class: 'row' }, tr('Language'), languageSelect({ onchange: (e) => chooseLanguage(e.target.value) })),
    el('label', { class: 'row' }, tr('Default Bible'), el('select', { onchange: (e) => { S.settings.bible = e.target.value; setDefault(S.settings.bible); persist(); } },
      ...mineFirst(itemsOf('bible', 'translation')).filter((i) => i.books?.includes('John')).map((i) => el('option', { value: i.id, selected: i.id === reading()?.id }, i.name)))),
    el('label', { class: 'row' }, el('input', { type: 'checkbox', checked: S.settings.hold !== false, onchange: (e) => { S.settings.hold = e.target.checked; persist(); } }), tr(' Press and hold a word to define it')),
    offlineSection(),
    el('fieldset', {}, el('legend', {}, tr('Library position')), side('right', tr('Right')), side('left', tr('Left'))),
    el('div', { class: 'row' }, el('span', {}, tr('Text size')),
      el('button', { class: 'btn', type: 'button', 'aria-label': tr('Smaller text'), onclick: () => resize(-0.1) }, 'A−'),
      el('button', { class: 'btn', type: 'button', 'aria-label': tr('Larger text'), onclick: () => resize(0.1) }, 'A+')),
    el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: () => { tidy(); setSettings(false); } }, tr('Tidy up the panels')),
      el('button', { class: 'btn', type: 'button', onclick: showHelp }, tr('Help'))),
    el('button', { class: 'btn', type: 'button', onclick: () => {
      if (!window.confirm(tr('Start over? This closes every panel, forgets your place and recent passages, and goes back to the first screen and settings.\n\nYour notes and highlights are kept.'))) return;
      localStorage.removeItem(WS_KEY);
      history.replaceState(null, '', `${location.pathname}${location.search || ''}`);
      location.reload();
    } }, tr('Start over')),
    el('p', { class: 'muted', id: 'about-build', hidden: true }));
}

function wire() {
  $('#goto').addEventListener('submit', (e) => {
    e.preventDefault();
    const r = parseRef($('#ref').value);
    if (r) setPassage(r);
    else {
      const typed = $('#ref').value.trim();
      findTopic(typed).then((t) => { // "worry", "grief": open that Bible topic
        if (t && open(t.item)) { bus.emit('guide:open', t); return; }
        $('#ref').setAttribute('aria-invalid', 'true');
        if (typed) showFound(typed);
      });
    }
  });
  $('#ref').addEventListener('input', (e) => e.target.removeAttribute('aria-invalid'));
  const stepBy = (dir) => { const r = step(S.passage, dir); if (r) setPassage(r, null, { needBook: false }); };
  $('#prev').onclick = () => stepBy(-1);
  $('#next').onclick = () => stepBy(1);
  $('#share').onclick = () => copy(location.href, tr('Link to what you see copied'));
  $('#booksbtn').onclick = showBooks;
  $('#backbtn').onclick = () => history.back();
  $('#libbtn').onclick = (e) => {
    const shown = document.body.classList.toggle('lib-open') || !narrow(); // wide screens always show it
    if (narrow()) {
      if (shown) openOverlay(hideLibrary);
      else if (overlay === hideLibrary) closeOverlay();
    }
    if (e.detail === 0 && shown) $('#library input').focus(); // it comes after the whole chapter in tab order
    paintChrome();
  };
  $('#setbtn').onclick = () => setSettings($('#settings-panel').hidden);
  document.addEventListener('click', (e) => { if (!e.target.closest('#settings-panel, #setbtn')) setSettings(false); });
  $('.skip')?.addEventListener('click', (e) => { e.preventDefault(); panesEl.tabIndex = -1; panesEl.focus(); }); // no history entry
  document.addEventListener('keydown', (e) => {
    const dialog = e.target.closest?.('dialog');
    if (e.key === '/' && !dialog && !/input|textarea|select/i.test(e.target.tagName)) { e.preventDefault(); $('#ref').focus(); $('#ref').select(); }
    if (e.key === 'Escape') {
      // a dialog that is not ours to close (a footnote) is left to the browser, which closes it
      if (dialog) { if (overlay) { e.preventDefault(); closeOverlay(); } return; }
      // Hiding what holds the focus would drop it, so hand it back to the button that opens it.
      if ($('#settings-panel').contains(document.activeElement)) $('#setbtn').focus();
      else if ($('#library').contains(document.activeElement)) $('#libbtn').focus();
      setSettings(false);
      hideLibrary();
    }
  });
  window.addEventListener('popstate', (e) => {
    const s = e.state;
    leaving = false;
    if (!s?.tb) return; // an address typed or followed: hashchange sees to it
    const close = overlay;
    overlay = null;
    close?.();
    touched = false;
    depth = s.n;
    const moved = books().some((b) => b.id === s.at?.b) && !samePassage(s.at, S.passage);
    let panesMoved = false;
    for (const p of S.panes) {
      const local = !p.linked && s.loc?.[p.uid];
      if (!local || samePassage(local, p.local)) continue;
      p.local = local;
      panesMoved = true;
      live.get(p.uid)?.inst.refresh?.();
    }
    if (moved) {
      movedOn();
      dropBack();
      S.passage = s.at;
      S.place = s.top;
      $('#ref').value = fmtRef(S.passage);
      for (const x of live.values()) if (x.pane.linked) x.inst.refresh?.();
      bus.emit('passage', S.passage);
    }
    history.replaceState({ ...s, over: false }, '');
    restoreLevel(s);
    persist();
    if ((moved || panesMoved) && sameChapter(s.top, S.passage)) restoreTop(s.top);
    for (const fn of waiting.splice(0)) fn();
  });
  bus.on('overlay:open', (close) => settled(() => openOverlay(close)));
  bus.on('overlay:done', overlayDone);
  bus.on('word', (w) => {
    const lex = lexicon('strongs');
    // A tap on a word first gives a small plain meaning; "Study the Hebrew or Greek" opens the full view.
    if (lex && !w.keys && !isPhone() && !S.panes.some((q) => q.item === lex.id)) { showWordPop(w, () => open(lex.id), { open, goto: (r) => setPassage(r) }); return; }
    const p = lex && open(lex.id); // opens it, or brings the open one into view
    if (p && w.keys) focusPane(p.uid, w.from);
  });
  window.addEventListener('hashchange', () => {
    if (history.state?.tb) return; // our own entry, reached by Back or Forward
    const h = fromHash(location.hash);
    const have = toHash(S).split('&o=')[1] || '';
    // A pasted workspace link with a different set of panes: reload so it is rebuilt from the link.
    if (h.open && h.open.map((a) => a.join('+')).join(',') !== have) { location.reload(); return; }
    if (!h.passage || !books().some((b) => b.id === h.passage.b) || (h.passage.c === 0 && !validChapter(h.passage))) return;
    history.replaceState({ ...snapshot(), over: false }, ''); // the new address is already an entry of its own
    depth++;
    movedOn();
    S.passage = h.passage;
    S.place = null;
    $('#ref').value = fmtRef(S.passage);
    for (const x of live.values()) if (x.pane.linked) x.inst.refresh?.();
    persist();
    bus.emit('passage', S.passage);
  });
}

// Stage and production are separate deployments of the same code (see docs/DEPLOY.md). Say which one this is.
async function showEnvironment() {
  const b = await buildInfo();
  const developer = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
  const stage = IS_STAGE || b.env === 'stage';
  const detail = [b.tag, b.sha && b.sha.slice(0, 7), b.built].filter(Boolean).join(' · ');
  const other = otherCopy();
  const about = $('#about-build');
  if (about && (stage || developer)) { // build details are for whoever works on the site, not for visitors
    about.hidden = false;
    about.replaceChildren(`App version ${APP_VERSION} · ${stage ? 'stage' : b.env || 'local'} build${detail ? ` (${detail})` : ''}`, ...(other ? [' · ', el('a', { href: other }, stage ? 'open production' : 'open stage')] : []));
  }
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
  for (const b of M.books) if (NAMES[b.id]) b.name = NAMES[b.id];
  setBooks(M.books);
  const known = (p) => !!p && M.books.some((b) => b.id === p.b) && (p.c !== 0 || validChapter(p));
  const h = fromHash(location.hash);
  const linked = known(h.passage) ? h.passage : null;
  const own = history.state?.tb ? history.state : null; // a reload, or a return through history
  const arriving = !own || own.visit; // by a link or a bookmark
  const returning = hasSaved();
  const mine = JSON.parse(JSON.stringify({ panes: S.panes, passage: S.passage, place: S.place }));
  initLanguage(M.items, returning);
  await loadStrings(readerLang()); // the reader's language, before anything is drawn
  if (uiLang() !== 'en') {
    setBookNames(bookNames(), bookAbbreviations());
    setNameLanguage(uiLang());
    translateBuiltin();
    translatePage();
  }
  $('#booklist').replaceChildren(...M.books.map((b) => el('option', { value: b.name })));
  if (history.scrollRestoration) history.scrollRestoration = 'manual';
  depth = own?.n || 0;
  if (known(own?.at)) S.passage = own.at;
  else if (linked) S.passage = linked;
  if (!known(S.passage)) S.passage = { b: M.books[0].id, c: 1, v: null };
  if (h.open) {
    // A link lists the panes; keep this browser's saved size and position for any pane it already had.
    const saved = new Map(S.panes.map((p) => [p.item, p]));
    S.panes = h.open.filter(([id]) => itemOf(id)).map(([id, ...extra]) => {
      const old = saved.get(id);
      const cfg = extra.length ? { ...(old?.cfg || {}), layers: [id, ...extra] } : { ...(old?.cfg || {}) };
      if (!extra.length) delete cfg.layers;
      return old ? { ...old, cfg } : { uid: uid(), item: id, linked: true, cfg };
    });
  }
  // What to scroll to: after a reload the verse that was at the top, after a link the verse it names.
  const samePlace = !linked || sameChapter(linked, mine.passage) || sameChapter(linked, mine.place);
  const top = own ? own.top : samePlace && !linked?.v ? mine.place : null;
  // The top verse can belong to the chapter before the one being reported.
  const near = known(top) && top.b === S.passage.b && Math.abs(top.c - S.passage.c) <= 1;
  if (near && !sameChapter(top, S.passage)) S.passage = { b: top.b, c: top.c, v: null };
  if (arriving && returning && (mine.panes.length || mine.place)) {
    const arrangement = (panes) => panes.map((p) => [p.item, ...(p.cfg?.layers || []).filter((x) => x !== p.item)].join('+')).join(',');
    const place = mine.place || mine.passage;
    const panes = h.open && mine.panes.length && arrangement(S.panes) !== arrangement(mine.panes) ? mine.panes : null;
    const elsewhere = !samePlace && known(place);
    if (panes || elsewhere) {
      visit = { panes, passage: elsewhere ? mine.passage : null, place: elsewhere ? mine.place : null, moved: false };
    }
  }

  linkArranged = !!visit?.panes || (!!h.open && !returning);
  console.info(`The Bible, app version ${APP_VERSION}`);
  panesEl.replaceChildren();
  applySettings();
  buildSettings();
  lib = buildLibrary($('#library'), { S, save: persist, open, addToBible, readBook, readPart, isOpen: (id) => S.panes.some((p) => p.item === id), help: showHelp });
  initPhone({
    panes: panesEl, close, push, settled, goBack, openOverlay, closeOverlay, overlayDone, books: showBooks, help: showHelp,
    tabName: (u) => { const it = itemOf(live.get(u)?.pane.item); return it === lexicon('strongs') ? tr('Word') : it?.short || it?.name || tr('Panel'); },
    library: () => $('#libbtn').click(),
    reference: () => paintReference(fmtRef(S.passage)),
    relayout: () => { for (const p of S.panes) applyRect(p); fit(); },
  });
  S.panes = S.panes.filter((p) => mountPane(p));
  if (!S.panes.length) {
    if (linked && arriving) ensureReading(S.passage.b, true, S.passage.c);
    else welcome();
  }
  $('#ref').value = fmtRef(S.passage);
  wire();
  watchTop();
  window.addEventListener('resize', () => {
    const W = panesEl.clientWidth;
    for (const p of S.panes) if (p.rect) { p.rect.x = Math.max(0, Math.min(p.rect.x, W - 120)); applyRect(p); }
    fit();
    paintChrome();
  });
  persist();
  linkBar();
  languageBar();
  if (near) {
    S.place = top;
    if (top.v > 1) restoreTop(top);
  }
  showEnvironment();
  initTools(panesEl);
  initHoldLookup(() => S.settings.hold !== false);
  bus.on('passage', () => { if (narrow()) closeTools(); }); // a verse chosen in a tool: show it in the reading
  renumberNotice();
  // The first visit reads its data before the worker is in control, so hand it the addresses to store (see sw.js).
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready).then((reg) => {
    new PerformanceObserver((list) => reg.active.postMessage({ keep: list.getEntries().map((e) => e.name) })).observe({ type: 'resource', buffered: true });
  }).catch(() => {});
})().catch(async (err) => {
  console.error(err);
  if (uiLang() === 'en') await loadStrings(S.settings.lang);
  const developer = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
  panesEl.replaceChildren(el('section', { class: 'welcome', role: 'alert' },
    el('h2', {}, tr('Could not load, check your connection')),
    el('button', { class: 'btn', type: 'button', onclick: () => location.reload() }, tr('Retry')),
    developer ? el('p', { class: 'muted' }, `Developer: ${err.message}. If site/data/ is missing or old, run python3 scripts/build.py.`) : null));
});
