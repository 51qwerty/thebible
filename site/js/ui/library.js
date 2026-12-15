import { el, MIME, icon } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { manifest, isText } from '../core/data.js';
import { BUILTIN } from '../viewers/index.js';
import { baseLang, langName, badge } from '../core/lang.js';

// Order follows the original sketch; groups added since come after it.
const GROUPS = [
  ['bible', 'Bibles', ['bible'], true],
  ['word', 'Word meanings (Hebrew and Greek)', ['lexicon']],
  ['orig', 'Hebrew and Greek texts', ['original']],
  ['trans', 'Translations', ['translation']],
  ['geo', 'Geography', ['map']],
  ['ms', 'Original Manuscripts', ['manuscript']],
  ['xref', 'Cross References', ['crossrefs']],
  ['comm', 'Commentary', ['commentary']],
  ['mine', 'My Study', ['builtin']],
  ['about', 'Sources and Licenses', ['about']],
];
const OPEN_LANGS = new Set(['en']); // other languages start collapsed so a long list stays short

export function buildLibrary(root, app) {
  let filter = '';
  const list = el('div', { class: 'groups' });
  const input = el('input', { type: 'search', placeholder: 'Filter the library', 'aria-label': 'Filter the library', oninput: (e) => { filter = e.target.value.toLowerCase(); draw(); } });
  root.replaceChildren(el('h2', { class: 'lh' }, 'Library'), input, list);

  function row(i) {
    const text = isText(i);
    const b = badge(i);
    return el('li', {},
      el('button', {
        class: `it${app.isOpen(i.id) ? ' open' : ''}`, type: 'button', draggable: text ? 'true' : null,
        title: `${i.description || i.name}${i.license ? `\nLicense: ${i.license}` : ''}${i.coverage && /^(Partial|New|Old)/.test(i.coverage) ? `\n${i.coverage}` : ''}${text ? '\nDrag onto a Bible panel to show it under the text' : ''}`,
        ondragstart: (e) => { e.dataTransfer.setData(MIME, i.id); e.dataTransfer.effectAllowed = 'copy'; },
        onclick: () => app.open(i.id),
      }, el('span', { class: 'nm' }, i.name), b ? el('span', { class: 'bd' }, b) : (i.lang && !text ? el('span', { class: 'tg' }, i.lang) : null)),
      text ? el('button', { class: 'add', type: 'button', title: 'Sources and license', 'aria-label': `Sources and license of ${i.name}`, onclick: () => { app.open('sources'); bus.emit('source:focus', i.id); } }, icon('info')) : null,
      text ? el('button', { class: 'add', type: 'button', title: 'Add under the text in the Bible panel you are using', 'aria-label': `Add ${i.name} to the current Bible panel`, onclick: () => app.addToBible(i.id) }, icon('plus')) : null);
  }

  // Bible versions by language: English first, then A to Z by the language's own English name.
  function byLanguage(its) {
    const groups = new Map();
    for (const i of its) {
      const code = baseLang(i.lang) || 'und';
      if (!groups.has(code)) groups.set(code, []);
      groups.get(code).push(i);
    }
    const codes = [...groups.keys()].sort((a, b) => (a === 'en' ? -1 : b === 'en' ? 1 : langName(a).localeCompare(langName(b))));
    return codes.flatMap((code) => {
      const key = `lang:${code}`;
      const stored = app.S.settings.collapsed[key];
      const closed = !filter && (stored ?? !OPEN_LANGS.has(code));
      return [
        el('li', { class: 'lang' }, el('button', {
          class: 'lh2', type: 'button', 'aria-expanded': !closed,
          onclick: () => { app.S.settings.collapsed[key] = !closed; app.save(); },
        }, el('span', {}, langName(code)), el('span', { class: 'count' }, groups.get(code).length))),
        ...(closed ? [] : groups.get(code).map(row)),
      ];
    });
  }

  function draw() {
    const all = [...manifest().items, ...Object.values(BUILTIN)];
    list.replaceChildren(...GROUPS.map(([key, title, types, grouped]) => {
      const its = all.filter((i) => types.includes(i.type) && (!filter || `${i.name} ${i.short} ${i.lang || ''} ${langName(i.lang)} ${i.license || ''} ${i.description || ''}`.toLowerCase().includes(filter)));
      if (!its.length) return null; // no empty groups
      const closed = app.S.settings.collapsed[key] && !filter;
      return el('section', { class: 'group' },
        el('button', { class: 'gh', type: 'button', 'aria-expanded': !closed, onclick: () => { app.S.settings.collapsed[key] = !app.S.settings.collapsed[key]; app.save(); } },
          el('span', {}, title), el('span', { class: 'count' }, its.length)),
        closed ? null : el('ul', {}, ...(its.length ? (grouped ? byLanguage(its) : its.map(row)) : [el('li', { class: 'muted empty' }, 'Nothing here yet')])));
    }).filter(Boolean));
  }
  draw();
  return { draw };
}
