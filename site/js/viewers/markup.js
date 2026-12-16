import { el } from '../core/dom.js';

// Text written by the content scripts: *words* are emphasis, {Ps.46.5|Ps 46:5} is a reference that moves the passage.
export function rich(ctx, text) {
  return text.split(/\{([^|{}]+\|[^{}]*)\}|\*([^*{}]+)\*/).map((s, i) => {
    if (s === undefined) return '';
    if (i % 3 === 2) return el('em', {}, s);
    if (i % 3 === 0) return s;
    const [ref, label] = s.split('|');
    const [b, c, verses] = ref.split('.');
    const [v, ve] = (verses || '').split('-').map(Number);
    return el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ b, c: +c, ...(v ? { v } : {}), ...(ve ? { ve } : {}) }) }, label);
  });
}

// The same text without its marks, for searching it.
export const unmarked = (text) => text.replace(/\{[^|{}]+\|([^{}]*)\}/g, '$1').replace(/\*/g, '');
