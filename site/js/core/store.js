// Personal data in this browser's localStorage, with export/import.
// Stored as { highlights: { 'John.3.16': 1 }, notes: { 'John.3': '...', 'John.3.16': '...' },
//   bookmarks: { 'John.3': time }, private: { 'John.3.16': 1 }, plans: { 'year.start': 'YYYY-MM-DD', 'year.3': 1 },
//   handouts: { h1: { title, items } } }. Only highlights and notes are in older data; the rest is added as used.
// A key in `private` marks that note as left out of exports and copies.
import { suffix } from './env.js';
import { el } from './dom.js';
import * as bus from './bus.js';
import { tr } from './i18n.js';

const KEY = `thebible:v2${suffix}`;
const DAMAGED = `${KEY}:damaged`; // a copy of stored data that could not be read, kept before anything replaces it
const PARTS = ['highlights', 'notes', 'bookmarks', 'private', 'plans', 'handouts'];
const empty = () => Object.fromEntries(PARTS.map((p) => [p, {}]));
const BACKUP = `${KEY}:backup`; // when the data was last exported, and since when it has had changes that are not
const CURRENT = `${KEY}:handout`; // the handout that "Add to handout" goes into
const DAY = 864e5;
const isMap = (x) => !!x && typeof x === 'object' && !Array.isArray(x);
// Changes the browser refused to store (null = a removal). They stay in memory, so nothing on screen or in an export
// is lost, and they are written with the next save that works.
let pending = empty();
const unsaved = () => PARTS.some((p) => Object.keys(pending[p]).length > 0);
let blocked = false; // the stored data is unreadable and could not be copied aside: do not overwrite it

function stored() {
  let raw = null;
  blocked = false;
  try {
    raw = localStorage.getItem(KEY);
    if (raw == null) return empty();
    const d = JSON.parse(raw);
    if (!isMap(d)) throw new Error('not an object');
    return { ...d, ...Object.fromEntries(PARTS.map((p) => [p, isMap(d[p]) ? d[p] : {}])) };
  } catch {
    if (raw != null) {
      try { localStorage.setItem(DAMAGED, raw); } catch { blocked = true; }
      warn(tr('The notes saved in this browser could not be read. A copy of the damaged data has been kept.'));
    }
    return empty();
  }
}
function apply(s, patch) {
  for (const part of PARTS) {
    for (const [k, v] of Object.entries(patch[part] || {})) if (v == null) delete s[part][k]; else s[part][k] = v;
  }
  return s;
}
const read = () => apply(stored(), pending);

function save(patch) {
  for (const part of PARTS) Object.assign(pending[part], patch[part]);
  const s = read();
  let ok = !blocked;
  if (ok) {
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { ok = false; }
  }
  if (ok) {
    pending = empty();
    document.querySelectorAll('.savefail').forEach((n) => n.remove());
    changedSinceBackup(patch, s);
  } else {
    warn(tr('Not saved: this browser refused to store your notes or highlights (storage is full or blocked). Copy your text, or use “Save a backup file” in the Notes pane, before closing this page.'));
  }
  paint(s);
  return ok;
}

// A warning that stays until dismissed: a passing message is too easy to miss when work is at stake.
function warn(message) {
  document.querySelectorAll('.savefail').forEach((n) => n.remove());
  const box = el('div', { class: 'savefail', role: 'alert' }, el('span', {}, message),
    el('button', { class: 'btn', type: 'button', onclick: () => box.remove() }, tr('Dismiss')));
  document.body.append(box);
}
globalThis.window?.addEventListener?.('beforeunload', (e) => { if (unsaved()) { e.preventDefault(); e.returnValue = ''; } });

// Keep the verses already on screen in step with what is stored.
function paint(s) {
  for (const row of document.querySelectorAll('.verse')) {
    const ref = row.dataset.ref;
    row.classList.toggle('hl', !!s.highlights[ref]);
    row.classList.toggle('noted', !!s.notes[ref]);
    row.classList.toggle('marked', !!s.bookmarks[ref]);
    const num = row.querySelector('.num');
    if (!num) continue;
    num.setAttribute('aria-pressed', String(!!s.highlights[ref]));
    if (s.notes[ref]) num.setAttribute('title', tr('Has a note')); else num.removeAttribute?.('title');
  }
}

// ---- backups ----------------------------------------------------------------------------------------------------
const backupState = () => {
  try { const m = JSON.parse(localStorage.getItem(BACKUP)); return isMap(m) ? m : {}; } catch { return {}; }
};
const setBackupState = (m) => { try { localStorage.setItem(BACKUP, JSON.stringify(m)); } catch { /* only a reminder is lost */ } };
function changedSinceBackup(patch, s) {
  const m = backupState();
  const isPrivate = (k) => !!s.private[k];
  const secret = Object.keys(patch.private || {}).length || Object.keys(patch.notes || {}).some(isPrivate);
  const open = Object.keys(patch.notes || {}).some((k) => !isPrivate(k)) || Object.values(patch.private || {}).includes(null)
    || PARTS.some((p) => p !== 'notes' && p !== 'private' && Object.keys(patch[p] || {}).length);
  if (secret) m.privSince ||= Date.now();
  if (open) m.since ||= Date.now();
  setBackupState(m);
}
const privateNotes = (s) => Object.keys(s.private).filter((k) => s.notes[k]);
// Whether an export is overdue: never exported and a week has passed (at once for data from before this was recorded),
// or two weeks since the last one with changes since. Private notes are only covered by the passcode backup.
function backupDue(now = Date.now()) {
  const s = read();
  const m = backupState();
  if (m.snooze > now) return null;
  const overdue = (last, since) => (last ? !!since && now - last > 14 * DAY : !since || now - since > 7 * DAY);
  const secret = privateNotes(s).length;
  const open = Object.keys(s.notes).length - secret
    + ['highlights', 'bookmarks', 'plans', 'handouts'].reduce((n, p) => n + Object.keys(s[p]).length, 0);
  const due = { open: open > 0 && overdue(m.last, m.since), secret: secret > 0 && overdue(m.privLast, m.privSince) };
  return due.open || due.secret ? due : null;
}
export const today = (d = new Date()) => [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, '0')).join('-');
export function download(name, content, type) {
  const a = el('a', { href: URL.createObjectURL(new Blob([content], { type })), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function remind() {
  const due = backupDue();
  if (!due || document.querySelector('.savefail, .backupnote')) return;
  const later = () => { setBackupState({ ...backupState(), snooze: Date.now() + 7 * DAY }); box.remove(); };
  const message = due.open
    ? tr('Your notes are kept only in this browser, and clearing its data deletes them. Save a backup file somewhere safe.')
    : tr('Your private notes have no recent backup. Open Notes and choose “Back up with private notes”.');
  const box = el('div', { class: 'backupnote', role: 'status' }, el('span', {}, message),
    due.open ? el('button', { class: 'btn', type: 'button', onclick: () => { store.exportFile(); box.remove(); } }, tr('Save a backup now')) : null,
    el('button', { class: 'btn', type: 'button', onclick: later }, tr('Remind me later')));
  document.body.append(box);
}
if (globalThis.window && globalThis.document?.body) setTimeout(remind, 4000);

// ---- import: nothing already here is ever replaced by something different ----------------------------------------
const NOTE_KEY = /^[0-9A-Za-z]+\.\d+(\.\d+)?$/;
const VERSE_KEY = /^[0-9A-Za-z]+\.\d+\.\d+$/;
const tidy = (t) => String(t).replace(/\r\n?/g, '\n').trim();
// Whether `part` is already in `whole` as complete paragraphs.
const holds = (whole, part) => `\n\n${whole}\n\n`.includes(`\n\n${part}\n\n`);

const HANDOUT_ID = /^h[a-z0-9]+$/;
const PLAN_KEY = /^[a-z]+\.(start|\d+)$/;
// A handout from a file is input like any other: only the known kinds of item, with the expected types.
function cleanHandout(h) {
  if (!isMap(h) || !Array.isArray(h.items)) return null;
  const items = h.items.flatMap((x) => {
    if (x?.k === 'h' || x?.k === 'c') return [{ k: x.k, s: String(x.s ?? '') }];
    if (x?.k === 'q' && typeof x.s === 'string') return [{ k: 'q', s: x.s, from: String(x.from ?? ''), credit: String(x.credit ?? ''), lang: String(x.lang || 'en') }];
    if (x?.k === 'p' && typeof x.b === 'string' && typeof x.t === 'string' && x.c >= 0 && x.c !== '' && x.c !== null) {
      return [{ k: 'p', b: x.b, c: +x.c, from: +x.from || null, to: +x.to || null, t: x.t }];
    }
    return [];
  });
  return { title: String(h.title ?? ''), items };
}
const newId = (prefix) => `${prefix}${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

export const store = {
  highlights: () => read().highlights,
  notes: () => read().notes,
  toggleHighlight(ref) {
    const on = !read().highlights[ref];
    save({ highlights: { [ref]: on ? 1 : null } });
    bus.emit('highlights', ref);
    return on;
  },
  bookmarks: () => read().bookmarks,
  toggleBookmark(ref) {
    const on = !read().bookmarks[ref];
    save({ bookmarks: { [ref]: on ? Date.now() : null } });
    bus.emit('bookmarks', ref);
    return on;
  },
  note: (ref) => read().notes[ref] || '',
  setNote: (ref, text) => save({ notes: { [ref]: text || null } }),
  notesIn: (prefix) => Object.entries(read().notes).filter(([k]) => k === prefix || k.startsWith(`${prefix}.`)),
  isPrivate: (ref) => !!read().private[ref],
  setPrivate: (ref, on) => save({ private: { [ref]: on ? 1 : null } }),
  // The note as it may leave this browser: nothing if it is marked private.
  publicNote: (ref) => { const s = read(); return s.private[ref] ? '' : s.notes[ref] || ''; },
  privateCount: () => privateNotes(read()).length,

  plans: () => read().plans,
  setPlan: (patch) => save({ plans: patch }),

  handouts: () => read().handouts,
  currentHandout() {
    let id = null;
    try { id = localStorage.getItem(CURRENT); } catch { /* storage unavailable */ }
    const all = read().handouts;
    return all[id] ? id : Object.keys(all).at(-1) || null;
  },
  chooseHandout(id) { try { localStorage.setItem(CURRENT, id); } catch { /* the newest is used instead */ } },
  newHandout(title = '') {
    const id = newId('h');
    save({ handouts: { [id]: { title, items: [] } } });
    store.chooseHandout(id);
    return id;
  },
  saveHandout: (id, h) => save({ handouts: { [id]: h } }),
  addToHandout(entry) {
    const id = store.currentHandout() || store.newHandout();
    const h = read().handouts[id];
    const saved = save({ handouts: { [id]: { ...h, items: [...(h.items || []), entry] } } });
    bus.emit('handout', id);
    return { title: h.title || tr('Untitled handout'), saved };
  },

  // Private notes are left out unless `all` is asked for, which only the passcode backup does.
  export({ all = false } = {}) {
    const s = read();
    if (!all) {
      for (const k of Object.keys(s.private)) delete s.notes[k];
      delete s.private;
    }
    return JSON.stringify({ app: 'thebible', version: 2, ...s }, null, 2);
  },
  markExported({ all = false } = {}) {
    const m = backupState();
    m.last = Date.now();
    delete m.since;
    delete m.snooze;
    if (all) { m.privLast = m.last; delete m.privSince; }
    setBackupState(m);
    document.querySelector('.backupnote')?.remove();
  },
  exportFile() {
    download(`thebible-notes-${today()}.json`, store.export(), 'application/json');
    store.markExported();
  },
  lastExport: () => backupState().last || null,
  backupDue,
  // Where a note differs from the one here, both are kept. Returns what happened.
  import(text) {
    const d = JSON.parse(text);
    if (d?.app !== 'thebible') throw new Error(tr('this is not a thebible export'));
    const s = read();
    const patch = empty();
    const out = { added: 0, same: 0, combined: [], highlights: 0, bookmarks: 0, handouts: 0, skipped: 0 };
    const entries = (part) => Object.entries(isMap(d[part]) ? d[part] : {});
    for (const [k, v] of entries('notes')) {
      if (!NOTE_KEY.test(k) || typeof v !== 'string') { out.skipped++; continue; }
      const theirs = tidy(v);
      const mine = tidy(s.notes[k] || '');
      if (!theirs) continue;
      if (!mine) { patch.notes[k] = theirs; out.added++; } else if (holds(mine, theirs)) out.same++;
      else {
        patch.notes[k] = holds(theirs, mine) ? theirs : `${mine}\n\n${tr('[From imported file]')}\n\n${theirs}`;
        out.combined.push(k);
      }
    }
    // Private on either side stays private.
    for (const [k, v] of entries('private')) if (v && NOTE_KEY.test(k) && !s.private[k]) patch.private[k] = 1;
    for (const [k, v] of entries('highlights')) {
      if (!VERSE_KEY.test(k)) { out.skipped++; continue; }
      if (v && !s.highlights[k]) { patch.highlights[k] = 1; out.highlights++; }
    }
    for (const [k, v] of entries('bookmarks')) {
      if (!NOTE_KEY.test(k)) { out.skipped++; continue; }
      if (v && !s.bookmarks[k]) { patch.bookmarks[k] = +v || Date.now(); out.bookmarks++; }
    }
    // Reading ticks are added together; a start date already here is kept.
    for (const [k, v] of entries('plans')) if (PLAN_KEY.test(k) && v && !s.plans[k]) patch.plans[k] = v;
    for (const [k, v] of entries('handouts')) {
      const h = HANDOUT_ID.test(k) && cleanHandout(v);
      if (!h) { out.skipped++; continue; }
      const same = (x) => JSON.stringify(cleanHandout(x)) === JSON.stringify(h);
      if (Object.values(s.handouts).some(same)) continue;
      patch.handouts[s.handouts[k] ? newId('h') : k] = h; // a changed handout comes in beside the one here
      out.handouts++;
    }
    out.saved = save(patch);
    return out;
  },
  // Removes everything personal from this browser. Returns false if the browser refused.
  erase() {
    pending = empty();
    let ok = true;
    try { for (const k of [KEY, DAMAGED, BACKUP, CURRENT]) localStorage.removeItem(k); } catch { ok = false; }
    if (ok) document.querySelectorAll('.savefail, .backupnote').forEach((n) => n.remove());
    paint(read());
    return ok;
  },
};
