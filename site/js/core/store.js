// Personal data (highlights and notes) in this browser's localStorage, with export/import.
// Stored as { highlights: { 'John.3.16': 1 }, notes: { 'John.3': '...', 'John.3.16': '...' } }.
import { suffix } from './env.js';
import { el } from './dom.js';
import * as bus from './bus.js';

const KEY = `thebible:v2${suffix}`;
const DAMAGED = `${KEY}:damaged`; // a copy of stored data that could not be read, kept before anything replaces it
const empty = () => ({ highlights: {}, notes: {} });
const isMap = (x) => !!x && typeof x === 'object' && !Array.isArray(x);
// Changes the browser refused to store (null = a removal). They stay in memory, so nothing on screen or in an export
// is lost, and they are written with the next save that works.
let pending = empty();
const unsaved = () => Object.keys(pending.notes).length + Object.keys(pending.highlights).length > 0;
let blocked = false; // the stored data is unreadable and could not be copied aside: do not overwrite it

function stored() {
  let raw = null;
  blocked = false;
  try {
    raw = localStorage.getItem(KEY);
    if (raw == null) return empty();
    const d = JSON.parse(raw);
    if (!isMap(d)) throw new Error('not an object');
    return { ...d, highlights: isMap(d.highlights) ? d.highlights : {}, notes: isMap(d.notes) ? d.notes : {} };
  } catch {
    if (raw != null) {
      try { localStorage.setItem(DAMAGED, raw); } catch { blocked = true; }
      warn('The notes saved in this browser could not be read. A copy of the damaged data has been kept.');
    }
    return empty();
  }
}
function apply(s, patch) {
  for (const part of ['highlights', 'notes']) {
    for (const [k, v] of Object.entries(patch[part] || {})) if (v == null) delete s[part][k]; else s[part][k] = v;
  }
  return s;
}
const read = () => apply(stored(), pending);

function save(patch) {
  Object.assign(pending.highlights, patch.highlights);
  Object.assign(pending.notes, patch.notes);
  const s = read();
  let ok = !blocked;
  if (ok) {
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { ok = false; }
  }
  if (ok) {
    pending = empty();
    document.querySelectorAll('.savefail').forEach((n) => n.remove());
  } else {
    warn('Not saved: this browser refused to store your notes or highlights (storage is full or blocked). Copy your text, or use “Export all” in the Notes pane, before closing this page.');
  }
  paint(s);
  return ok;
}

// A warning that stays until dismissed: a passing message is too easy to miss when work is at stake.
function warn(message) {
  document.querySelectorAll('.savefail').forEach((n) => n.remove());
  const box = el('div', { class: 'savefail', role: 'alert' }, el('span', {}, message),
    el('button', { class: 'btn', type: 'button', onclick: () => box.remove() }, 'Dismiss'));
  document.body.append(box);
}
globalThis.window?.addEventListener?.('beforeunload', (e) => { if (unsaved()) { e.preventDefault(); e.returnValue = ''; } });

// Keep the verses already on screen in step with what is stored.
function paint(s) {
  for (const row of document.querySelectorAll('.verse')) {
    const ref = row.dataset.ref;
    row.classList.toggle('hl', !!s.highlights[ref]);
    row.classList.toggle('noted', !!s.notes[ref]);
    const num = row.querySelector('.num');
    if (!num) continue;
    num.setAttribute('aria-pressed', String(!!s.highlights[ref]));
    if (s.notes[ref]) num.setAttribute('title', 'Has a note'); else num.removeAttribute?.('title');
  }
}

// ---- import: nothing already here is ever replaced by something different ----------------------------------------
const NOTE_KEY = /^[0-9A-Za-z]+\.\d+(\.\d+)?$/;
const VERSE_KEY = /^[0-9A-Za-z]+\.\d+\.\d+$/;
const tidy = (t) => String(t).replace(/\r\n?/g, '\n').trim();
// Whether `part` is already in `whole` as complete paragraphs.
const holds = (whole, part) => `\n\n${whole}\n\n`.includes(`\n\n${part}\n\n`);

export const store = {
  highlights: () => read().highlights,
  notes: () => read().notes,
  toggleHighlight(ref) {
    const on = !read().highlights[ref];
    save({ highlights: { [ref]: on ? 1 : null } });
    bus.emit('highlights', ref);
    return on;
  },
  note: (ref) => read().notes[ref] || '',
  setNote: (ref, text) => save({ notes: { [ref]: text || null } }),
  notesIn: (prefix) => Object.entries(read().notes).filter(([k]) => k === prefix || k.startsWith(`${prefix}.`)),
  export: () => JSON.stringify({ app: 'thebible', version: 2, ...read() }, null, 2),
  // Where a note differs from the one here, both are kept. Returns what happened.
  import(text) {
    const d = JSON.parse(text);
    if (d?.app !== 'thebible') throw new Error('this is not a thebible export');
    const s = read();
    const patch = empty();
    const out = { added: 0, same: 0, combined: [], highlights: 0, skipped: 0 };
    for (const [k, v] of Object.entries(isMap(d.notes) ? d.notes : {})) {
      if (!NOTE_KEY.test(k) || typeof v !== 'string') { out.skipped++; continue; }
      const theirs = tidy(v);
      const mine = tidy(s.notes[k] || '');
      if (!theirs) continue;
      if (!mine) { patch.notes[k] = theirs; out.added++; } else if (holds(mine, theirs)) out.same++;
      else {
        patch.notes[k] = holds(theirs, mine) ? theirs : `${mine}\n\n[From imported file]\n\n${theirs}`;
        out.combined.push(k);
      }
    }
    for (const [k, v] of Object.entries(isMap(d.highlights) ? d.highlights : {})) {
      if (!VERSE_KEY.test(k)) { out.skipped++; continue; }
      if (v && !s.highlights[k]) { patch.highlights[k] = 1; out.highlights++; }
    }
    out.saved = save(patch);
    return out;
  },
  // Removes every note and highlight from this browser. Returns false if the browser refused.
  erase() {
    pending = empty();
    let ok = true;
    try { localStorage.removeItem(KEY); localStorage.removeItem(DAMAGED); } catch { ok = false; }
    if (ok) document.querySelectorAll('.savefail').forEach((n) => n.remove());
    paint(read());
    return ok;
  },
};
