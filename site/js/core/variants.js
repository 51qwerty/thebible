// Notes on major textual variants, shown from the verse menu. Data: site/variants/variants.json (source and licence inside).
import { el } from './dom.js';
import { tr } from './i18n.js';

let data = [];
const ready = fetch('variants/variants.json').then((r) => (r.ok ? r.json() : null)).then((j) => { if (j) data = j.variants; }).catch(() => {});
export const loaded = () => ready;

// Variant notes whose range contains the verse b.c.v
export function at(b, c, v) {
  const n = c * 1000 + v;
  return data.filter((x) => x.b === b && n >= x.c * 1000 + x.from && n <= (x.ec || x.c) * 1000 + (x.ve || x.to));
}

export async function show(x) {
  await ready;
  const meta = (await fetch('variants/variants.json').then((r) => r.json())).meta;
  const d = el('dialog', { class: 'variant-note' },
    el('h3', {}, x.title),
    el('p', {}, x.summary),
    el('p', { class: 'muted' }, meta.review),
    el('p', { class: 'muted' }, tr('Source: {0} Licence: {1}.', meta.source, meta.license)),
    el('button', { class: 'btn', type: 'button', onclick: () => d.close() }, tr('Close')));
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
}
