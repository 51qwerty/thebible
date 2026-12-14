// Workspace state: which panes are open, the shared passage, and settings. Saved locally and mirrored in the URL.
import { suffix } from './env.js';
export const KEY = `thebible:ws:v2${suffix}`;
// A link or saved state is input like any other: repeats are dropped and the number of panes and layers is limited.
const MAX_PANES = 20;
const MAX_LAYERS = 12;
const unique = (list, key, max) => {
  const seen = new Set();
  return list.filter((x) => !seen.has(key(x)) && seen.add(key(x))).slice(0, max);
};
function tidyPanes(panes) {
  if (!Array.isArray(panes)) return [];
  return unique(panes.filter((p) => p && typeof p.item === 'string'), (p) => p.item, MAX_PANES).map((p) => (
    Array.isArray(p.cfg?.layers) ? { ...p, cfg: { ...p.cfg, layers: unique(p.cfg.layers, (x) => x, MAX_LAYERS) } } : p));
}
const defaults = () => ({ passage: { b: 'John', c: 1, v: null }, panes: [], settings: { side: 'right', size: 1, collapsed: {} } });

export function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    return { ...defaults(), ...s, panes: tidyPanes(s?.panes), settings: { ...defaults().settings, ...(s && s.settings) } };
  } catch { return defaults(); }
}
export function save(s) {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* storage unavailable */ }
}

// #John.3.16-18&o=kjv+asv,strongs   (passage, then open panes; "+" adds extra text layers)
export function toHash(s, passage = s.passage) {
  const range = passage.v != null && passage.ve > passage.v ? `-${passage.ve}` : '';
  const ref = [passage.b, passage.c, passage.v].filter((x) => x != null).join('.') + range;
  const o = s.panes.map((p) => p.item + (p.cfg?.layers?.length > 1 ? `+${p.cfg.layers.filter((x) => x !== p.item).join('+')}` : '')).join(',');
  return `#${ref}${o ? `&o=${o}` : ''}`;
}
export function fromHash(h) {
  const [ref, ...rest] = h.replace(/^#/, '').split('&');
  const [b, c, v] = ref.split('.');
  const [from, to] = (v || '').split('-').map(Number);
  const o = rest.find((x) => x.startsWith('o='));
  return {
    passage: b ? { b, c: +c || 1, v: from || null, ve: from && to > from ? to : undefined } : null,
    open: o ? unique(o.slice(2, 6000).split(',').filter(Boolean).map((x) => unique(x.split('+'), (y) => y, MAX_LAYERS)), (x) => x[0], MAX_PANES) : null,
  };
}
