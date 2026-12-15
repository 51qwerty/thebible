// Personal data (highlights and notes) in this browser's localStorage, with export/import.
//
// Shape (version 2, unchanged for existing users): { highlights: {ref: 1}, notes: {key: text} }.
// Added later, all optional so old data and old exports keep working:
//   tags:    { key: ["word", ...] }     private: { key: 1 }     (a "private" note never leaves the browser)
// A note key is "Gen.1" (chapter), "Gen.1.1" (verse) or "Gen.1.1-3" / "Gen.1.30-2.2" (range, from the first verse).
// With a passcode, notes/tags/private are replaced in localStorage by { enc: {salt, iv, data} } and held in memory
// only after unlock(). Highlights stay readable (they carry no text).
import { suffix } from './env.js';
import * as crypt from '../viewers/crypt.js';

const KEY = `thebible:v2${suffix}`;
const empty = () => ({ highlights: {}, notes: {}, tags: {}, private: {} });
const SECRET = ['notes', 'tags', 'private'];
let mem = null;      // decrypted secrets while unlocked
let cryptoKey = null;
let salt = null;
const ls = () => globalThis.localStorage;

function raw() {
  try { return { ...empty(), ...JSON.parse(ls().getItem(KEY)) }; } catch { return empty(); }
}
function read() {
  const s = raw();
  if (s.enc) { const m = mem || {}; for (const k of SECRET) s[k] = m[k] || {}; }
  return s;
}
let pending = Promise.resolve();
function write(s) {
  if (s.enc && !cryptoKey) { // locked: only the highlights can change
    try { ls().setItem(KEY, JSON.stringify({ ...raw(), highlights: s.highlights })); } catch { /* storage unavailable */ }
    return;
  }
  if (s.enc || cryptoKey) {
    const secrets = Object.fromEntries(SECRET.map((k) => [k, s[k] || {}]));
    mem = secrets;
    const snapshot = { highlights: s.highlights, enc: s.enc };
    pending = pending.then(async () => {
      snapshot.enc = await crypt.seal(secrets, cryptoKey, salt);
      try { ls().setItem(KEY, JSON.stringify(snapshot)); } catch { /* storage unavailable */ }
    });
    return;
  }
  try { ls().setItem(KEY, JSON.stringify(s)); } catch { /* storage unavailable */ }
}
const clean = (o) => Object.fromEntries(Object.entries(o || {}).filter(([k, v]) => k && v));

export const store = {
  highlights: () => read().highlights,
  toggleHighlight(ref) {
    const s = read();
    if (s.highlights[ref]) delete s.highlights[ref]; else s.highlights[ref] = 1;
    write(s);
    return !!s.highlights[ref];
  },
  note: (ref) => read().notes[ref] || '',
  setNote(ref, text) {
    const s = read();
    if (store.locked()) return;
    if (text) s.notes[ref] = text; else { delete s.notes[ref]; delete s.tags[ref]; delete s.private[ref]; }
    write(s);
  },
  notesIn: (prefix) => Object.entries(read().notes).filter(([k]) => k === prefix || k.startsWith(`${prefix}.`)),
  allNotes: () => { const s = read(); return Object.entries(s.notes).map(([key, text]) => ({ key, text, tags: s.tags[key] || [], private: !!s.private[key] })); },
  tags: (ref) => read().tags[ref] || [],
  setTags(ref, list) {
    const s = read();
    const t = [...new Set(list.map((x) => x.trim().toLowerCase().replace(/^#/, '')).filter(Boolean))];
    if (t.length) s.tags[ref] = t; else delete s.tags[ref];
    write(s);
  },
  isPrivate: (ref) => !!read().private[ref],
  setPrivate(ref, on) {
    const s = read();
    if (on) s.private[ref] = 1; else delete s.private[ref];
    write(s);
  },
  // ---- passcode -------------------------------------------------------------------------------------------
  encrypted: () => !!raw().enc,
  locked: () => !!raw().enc && !mem,
  async enable(passcode) {
    if (!crypt.available()) throw new Error('this browser has no WebCrypto (needs https or localhost)');
    if (!passcode) throw new Error('choose a passcode');
    const s = read();
    salt = crypt.newSalt();
    cryptoKey = await crypt.deriveKey(passcode, salt);
    s.enc = {};
    write(s);
    await pending;
  },
  async unlock(passcode) {
    const r = raw();
    if (!r.enc) return true;
    const k = await crypt.keyFor(r.enc, passcode);
    try { mem = { ...empty(), ...(await crypt.open(r.enc, k)) }; } catch { return false; }
    cryptoKey = k; salt = Uint8Array.from(atob(r.enc.salt), (c) => c.charCodeAt(0));
    return true;
  },
  lock() { mem = null; cryptoKey = null; salt = null; },
  async disable() {           // needs to be unlocked; writes everything back in plain form
    if (store.locked()) throw new Error('unlock first');
    const s = read();
    delete s.enc; cryptoKey = null; mem = null; salt = null;
    await pending;
    ls().setItem(KEY, JSON.stringify(s));
  },
  flush: () => pending,
  // ---- export / import -------------------------------------------------------------------------------------
  // Private notes are never exported unless includePrivate is set (a backup for yourself, not a handout).
  export(includePrivate = true) {
    if (store.locked()) throw new Error('unlock first');
    const s = read();
    const keep = (k) => includePrivate || !s.private[k];
    const pick = (o) => Object.fromEntries(Object.entries(o).filter(([k]) => keep(k)));
    return JSON.stringify({ app: 'thebible', version: 2, highlights: s.highlights, notes: pick(s.notes), tags: pick(s.tags), private: includePrivate ? s.private : {} }, null, 2);
  },
  import(text) {
    const d = JSON.parse(text);
    if (d.app !== 'thebible') throw new Error('this is not a thebible export');
    if (store.locked()) throw new Error('unlock first');
    const s = read();
    Object.assign(s.highlights, d.highlights);
    Object.assign(s.notes, clean(d.notes));
    Object.assign(s.tags, d.tags || {});
    Object.assign(s.private, d.private || {});
    write(s);
  },
};
