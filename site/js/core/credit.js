// One place that decides how an item's credit reads, so no viewer can show a text without the link back to where it
// came from. An item may carry `via` (the site it was obtained through, for example "open.bible" or "Christian
// Classics Ethereal Library") with `via_url` (its page for this work), and optionally `publisher` with `publisher_url`
// (the original publisher). Items without these fields get exactly what each viewer printed before: the helpers
// return the caller's own text unchanged and add nothing.
import { el } from './dom.js';

const web = (u) => (/^https?:\/\//i.test(u || '') ? u : null);

// Plain description of the extra credit: [{ label, text, href }]. Empty for an item without `via` or `publisher`.
export function creditParts(item) {
  const parts = [];
  if (item?.publisher) parts.push({ label: 'Original publisher: ', text: item.publisher, href: web(item.publisher_url) });
  if (item?.via) parts.push({ label: 'Obtained through ', text: item.via, href: web(item.via_url) });
  return parts;
}

// DOM nodes for a credit line: `base` (what the viewer printed before) followed, only when the item has a `via`
// or `publisher`, by those parts with their links. `mk` is the element builder (a parameter so tests need no DOM).
export function creditNodes(item, base, mk = el) {
  const parts = creditParts(item);
  const out = [base];
  parts.forEach((p) => {
    out.push(' · ', p.label, p.href ? mk('a', { href: p.href, target: '_blank', rel: 'noopener noreferrer' }, p.text) : p.text);
  });
  return out;
}

// The parts alone, as the nodes of one paragraph ("Original publisher: X. Obtained through Y."), or null without any.
export function creditLine(item, mk = el) {
  const parts = creditParts(item);
  if (!parts.length) return null;
  return parts.flatMap((p, i) => [i ? ' ' : '', mk('strong', {}, p.label), p.href ? mk('a', { href: p.href, target: '_blank', rel: 'noopener noreferrer' }, p.text) : p.text, '.']);
}

// The same as text with the addresses spelled out, for the handout and print, where a link cannot be clicked.
export function creditText(item, base = '') {
  const parts = creditParts(item).map((p) => `${p.label}${p.text}${p.href ? ` (${p.href})` : ''}.`);
  return [base, ...parts].filter(Boolean).join(' ');
}
