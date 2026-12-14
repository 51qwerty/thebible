// Personal data (highlights and notes) in this browser's localStorage, with export/import.
import { suffix } from './env.js';
const KEY = `thebible:v2${suffix}`;
const empty = () => ({ highlights: {}, notes: {} });
function read() {
  try { return { ...empty(), ...JSON.parse(localStorage.getItem(KEY)) }; } catch { return empty(); }
}
function write(s) {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* storage unavailable */ }
}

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
    if (text) s.notes[ref] = text; else delete s.notes[ref];
    write(s);
  },
  notesIn: (prefix) => Object.entries(read().notes).filter(([k]) => k === prefix || k.startsWith(`${prefix}.`)),
  export: () => JSON.stringify({ app: 'thebible', version: 2, ...read() }, null, 2),
  import(text) {
    const d = JSON.parse(text);
    if (d.app !== 'thebible') throw new Error('this is not a thebible export');
    const s = read();
    Object.assign(s.highlights, d.highlights);
    Object.assign(s.notes, d.notes);
    write(s);
  },
};
