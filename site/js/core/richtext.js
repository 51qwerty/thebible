import { el } from './dom.js';

// Text of a commentary or dictionary entry: *words* are emphasis, {Ps.46.5|Ps 46:5} is a reference that moves the passage.
// goto receives { b, c, v?, ve? }.
export function rich(goto, text) {
  return String(text).split(/\{([^|{}]+\|[^{}]*)\}|\*([^*]+)\*/).map((s, i) => {
    if (s === undefined) return '';
    if (i % 3 === 2) return el('em', {}, s);
    if (i % 3 === 0) return s;
    const [ref, label] = s.split('|');
    const [b, c, verses] = ref.split('.');
    const [v, ve] = (verses || '').split('-').map(Number);
    return el('button', { class: 'link', type: 'button', onclick: () => goto({ b, c: +c, ...(v ? { v } : {}), ...(ve ? { ve } : {}) }) }, label);
  });
}
