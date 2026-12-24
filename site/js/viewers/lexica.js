// Fuller lexicons (Brown-Driver-Briggs, Abbott-Smith, Dodson), folded away under a Strong's entry.
import { el } from '../core/dom.js';
import { itemsOf, getLexica } from '../core/data.js';
import { rich } from './markup.js';
import { tr, textAttrs } from '../core/i18n.js';

export function lexicaFor(ctx, sid) {
  const lang = /^h/i.test(sid) ? 'he' : 'grc';
  return itemsOf('lexica').filter((d) => d.lang === lang).map((d) => {
    const body = el('div', {}, el('p', { class: 'muted' }, tr('Loading…')));
    const box = el('details', { class: 'dict lexica' }, el('summary', {}, tr('More in {0}', d.short)), body);
    let loaded = false;
    box.addEventListener('toggle', async () => {
      if (!box.open || loaded) return;
      loaded = true;
      try {
        const text = await getLexica(d.id, sid);
        body.replaceChildren(...(text ? text.split('\n').map((t) => el('p', textAttrs(), ...rich(ctx, t))) : [el('p', { class: 'muted' }, tr('{0} has no entry for {1}.', d.short, sid))]),
          el('p', { class: 'muted', ...textAttrs() }, `${d.name}. ${d.attribution || ''} ${d.license || ''}. ${d.description || ''}`));
      } catch {
        loaded = false;
        body.replaceChildren(el('p', { class: 'muted' }, tr('{0} could not be loaded.', d.name)));
      }
    });
    return box;
  });
}
