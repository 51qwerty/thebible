import { el, MIME, icon } from '../core/dom.js';
import { manifest, isText } from '../core/data.js';
import { BUILTIN } from '../viewers/index.js';

// Order follows the original sketch; groups added since come after it.
const GROUPS = [
  ['bible', 'Bible Versions', ['bible']],
  ['word', 'Word Study', ['lexicon']],
  ['orig', 'Original Languages', ['original']],
  ['trans', 'Translations', ['translation']],
  ['geo', 'Geography', ['map']],
  ['ms', 'Original Manuscripts', ['manuscript']],
  ['xref', 'Cross References', ['crossrefs']],
  ['comm', 'Commentary', ['commentary']],
  ['mine', 'My Study', ['builtin']],
];

export function buildLibrary(root, app) {
  let filter = '';
  const list = el('div', { class: 'groups' });
  const input = el('input', { type: 'search', placeholder: 'Filter the library', 'aria-label': 'Filter the library', oninput: (e) => { filter = e.target.value.toLowerCase(); draw(); } });
  root.replaceChildren(el('h2', { class: 'lh' }, 'Library'), input, list);

  function row(i) {
    const text = isText(i);
    return el('li', {},
      el('button', {
        class: `it${app.isOpen(i.id) ? ' open' : ''}`, type: 'button', draggable: text ? 'true' : null,
        title: `${i.description || i.name}${i.license ? `\nLicense: ${i.license}` : ''}${text ? '\nDrag onto a Bible pane to add it as a layer' : ''}`,
        ondragstart: (e) => { e.dataTransfer.setData(MIME, i.id); e.dataTransfer.effectAllowed = 'copy'; },
        onclick: () => app.open(i.id),
      }, el('span', { class: 'nm' }, i.name), i.lang ? el('span', { class: 'tg' }, i.lang) : null),
      text ? el('button', { class: 'add', type: 'button', title: 'Add to the Bible pane you are using', 'aria-label': `Add ${i.name} to the current Bible pane`, onclick: () => app.addToBible(i.id) }, icon('plus')) : null);
  }

  function draw() {
    const all = [...manifest().items, ...Object.values(BUILTIN)];
    list.replaceChildren(...GROUPS.map(([key, title, types]) => {
      const its = all.filter((i) => types.includes(i.type) && (!filter || `${i.name} ${i.short} ${i.lang || ''} ${i.description || ''}`.toLowerCase().includes(filter)));
      const closed = app.S.settings.collapsed[key] && !filter;
      return el('section', { class: 'group' },
        el('button', { class: 'gh', type: 'button', 'aria-expanded': !closed, onclick: () => { app.S.settings.collapsed[key] = !app.S.settings.collapsed[key]; app.save(); } },
          el('span', {}, title), el('span', { class: 'count' }, its.length)),
        closed ? null : el('ul', {}, ...(its.length ? its.map(row) : [el('li', { class: 'muted empty' }, 'Nothing here yet')])));
    }));
  }
  draw();
  return { draw };
}
