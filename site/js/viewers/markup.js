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

// A reference in a book or a Father ("Book.ch.v" or a verse range) as a button that moves the passage.
export function refButton(ctx, ref, ...kids) {
  const [b, c, verses] = ref.split('.');
  const [v, ve] = (verses || '').split('-').map(Number);
  return el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ b, c: +c, ...(v ? { v } : {}), ...(ve ? { ve } : {}) }) }, ...kids);
}

// A book's words are printed as they are, so an asterisk or a brace in them is not a mark of ours. Only the exact
// shape of a reference, which the importer adds where the source marks one, is read.
const BOOK_REF = /\{((?:[1-3])?[A-Za-z]+\.\d+(?:\.\d+(?:-\d+)?)?)\|([^{}]*)\}/;
export function bookText(ctx, text) {
  const parts = text.split(BOOK_REF); // words, reference, label, words, ...
  return parts.flatMap((s, i) => {
    if (i % 3 === 1) return [];
    if (i % 3 === 2) return [refButton(ctx, parts[i - 1], s)];
    return s ? [s] : [];
  });
}

// The same text without its marks, for searching it.
export const unmarked = (text) => text.replace(/\{[^|{}]+\|([^{}]*)\}/g, '$1').replace(/\*/g, '');
