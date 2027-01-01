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
// shapes the importer writes are read: a reference it found marked in the source, and, in a book whose pictures and
// raised letters carry meaning (Swete), {img|picture}, {^|raised} and {_|lowered}. A picture may stand inside the other two.
const BOOK_REF = /\{((?:[1-3])?[A-Za-z]+\.\d+(?:\.\d+(?:-\d+)?)?)\|([^{}]*)\}/;
const PICTURE = /\{img\|(data:image\/png;base64,[A-Za-z0-9+/]+=*)\}/;
// A whole mark, kept by split(): a reference, a picture, or raised or lowered words.
const BOOK_MARK = /(\{(?:[1-3])?[A-Za-z]+\.\d+(?:\.\d+(?:-\d+)?)?\|[^{}]*\}|\{img\|data:image\/png;base64,[A-Za-z0-9+/]+=*\}|\{[\^_]\|(?:[^{}]|\{img\|[^{}]*\})*\})/;

// A small picture of a symbol or of lettering, as tall beside the words as it was made to be.
const picture = (src) => el('img', { class: 'glyph', src, alt: '\u25a1', onload: (e) => { e.target.style.height = `${e.target.naturalHeight / 15}em`; } });

export function bookText(ctx, text) {
  return text.split(BOOK_MARK).flatMap((s, i) => {
    if (i % 2 === 0) return s ? [s] : [];
    if (s.startsWith('{img|')) return [picture(PICTURE.exec(s)[1])];
    if (s[1] === '^' || s[1] === '_') return [el(s[1] === '^' ? 'sup' : 'sub', null, ...bookText(ctx, s.slice(3, -1)))];
    const [, ref, label] = BOOK_REF.exec(s);
    return [refButton(ctx, ref, label)];
  });
}

// The same text without its marks, for searching it.
export const unmarked = (text) => text.replace(/\{[^|{}]+\|([^{}]*)\}/g, '$1').replace(/\*/g, '');
