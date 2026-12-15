// Fuller lexicons (Brown-Driver-Briggs, Abbott-Smith, Dodson), folded away under a Strong's entry.
import { el } from '../core/dom.js';
import { itemsOf, getLexica } from '../core/data.js';
import { rich } from './markup.js';

export function lexicaFor(ctx, sid) {
  const lang = /^h/i.test(sid) ? 'he' : 'grc';
  return itemsOf('lexica').filter((d) => d.lang === lang).map((d) => {
    const body = el('div', {}, el('p', { class: 'muted' }, 'Loading…'));
    const box = el('details', { class: 'dict lexica' }, el('summary', {}, `More in ${d.short}`), body);
    let loaded = false;
    box.addEventListener('toggle', async () => {
      if (!box.open || loaded) return;
      loaded = true;
      try {
        const text = await getLexica(d.id, sid);
        body.replaceChildren(...(text ? text.split('\n').map((t) => el('p', {}, ...rich(ctx, t))) : [el('p', { class: 'muted' }, `${d.short} has no entry for ${sid}.`)]),
          el('p', { class: 'muted' }, `${d.name}. ${d.attribution || ''} ${d.license || ''}. ${d.description || ''}`));
      } catch {
        loaded = false;
        body.replaceChildren(el('p', { class: 'muted' }, `${d.name} could not be loaded.`));
      }
    });
    return box;
  });
}
