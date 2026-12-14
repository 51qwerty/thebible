// Workspace state: which panes are open, the shared passage, and settings. Saved locally and mirrored in the URL.
import { suffix } from './env.js';
export const KEY = `thebible:ws:v2${suffix}`;
const defaults = () => ({ passage: { b: 'John', c: 1, v: null }, panes: [], settings: { side: 'right', size: 1, collapsed: {} } });

export function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    return { ...defaults(), ...s, settings: { ...defaults().settings, ...(s && s.settings) } };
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
    open: o ? o.slice(2).split(',').filter(Boolean).map((x) => x.split('+')) : null,
  };
}
