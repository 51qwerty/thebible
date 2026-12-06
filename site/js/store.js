// Personal data (highlights, chapter notes) lives in this browser's localStorage.
const KEY = 'thebible:v1';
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
  getNote: (ref) => read().notes[ref] || '',
  setNote(ref, text) {
    const s = read();
    if (text) s.notes[ref] = text; else delete s.notes[ref];
    write(s);
  },
  export: () => JSON.stringify({ app: 'thebible', version: 1, ...read() }, null, 2),
  import(text) {
    const d = JSON.parse(text);
    if (d.app !== 'thebible') throw new Error('this is not a thebible export');
    const s = read();
    Object.assign(s.highlights, d.highlights);
    Object.assign(s.notes, d.notes);
    write(s);
  },
};
