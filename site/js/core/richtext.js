// Text of a dictionary entry: *words* are emphasis, {Ps.46.5|Ps 46:5} is a reference.
import { el } from './dom.js';

// The text in runs: { s: what a reader sees, em: true, ref: 'Ps.46.5' }.
export function runs(text) {
  return String(text).split(/\{([^|{}]+\|[^{}]*)\}|\*([^*]+)\*/).flatMap((s, i) => {
    if (!s) return [];
    if (i % 3 === 2) return [{ s, em: true }];
    if (i % 3 === 0) return [{ s }];
    const [ref, label] = s.split('|');
    return [{ s: label, ref }];
  });
}

// The first `max` characters a reader sees, cut after a whole word, so no mark is ever cut in half.
export function clipRuns(list, max) {
  if (list.reduce((n, r) => n + r.s.length, 0) <= max) return list;
  const out = [];
  let left = max;
  for (const r of list) {
    if (r.s.length <= left) { out.push(r); left -= r.s.length; continue; }
    const cut = r.s.slice(0, left).replace(/\s+\S*$/, '');
    out.push({ ...r, s: `${cut}…`, ref: undefined });
    break;
  }
  return out;
}

// Nodes for the runs. With `goto`, a reference is a button that moves the passage; without, it is its words.
export function runNodes(list, goto) {
  return list.map((r) => {
    if (r.em) return el('em', {}, r.s);
    if (!r.ref || !goto) return r.s;
    const [b, c, verses] = r.ref.split('.');
    const [v, ve] = (verses || '').split('-').map(Number);
    return el('button', { class: 'link', type: 'button', onclick: () => goto({ b, c: +c, ...(v ? { v } : {}), ...(ve ? { ve } : {}) }) }, r.s);
  });
}
