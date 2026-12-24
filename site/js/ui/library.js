import { el, MIME, icon } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { manifest, isText } from '../core/data.js';
import { BUILTIN } from '../viewers/index.js';
import { langName, languageGroups, badge, readerLang, baseLang, mineFirst, parseTag } from '../core/lang.js';
import { FIRST, LEVEL, LEAD, REPEATS, defaultText } from './versions.js';
import { tr, msg, msgs } from '../core/i18n.js';

// Order follows the original sketch; groups added since come after it.
const ofType = (t) => (i) => i.type === t;
// Topical study resources arrange passages by subject; dictionaries and lexicons explain words.
const TOPICAL = new Set(['torrey', 'find-help']);
const topical = (i) => TOPICAL.has(i.id);
const wordStudy = (i) => (i.type === 'lexicon' || i.type === 'lexica') && !topical(i);
// Early Christian writers and church history have their own section; the other background texts (Josephus) stay under Background.
const CHURCH = new Set(['apostolic-fathers', 'ccel-anf', 'ccel-npnf1', 'ccel-npnf2', 'ccel-demonstration',
  'ccel-schaff-history', 'ccel-robertson', 'ccel-bede', 'ccel-miller', 'ccel-bacon', 'ccel-baird', 'ccel-wace']);
const church = (i) => CHURCH.has(i.id);
const GROUPS = [
  ['bible', msg('Bible Versions'), ofType('bible'), true],
  ['word', msg('Word Study'), wordStudy, true],
  ['topic', msg('Topical Study'), topical, true],
  ['help', msg('Creeds and Reading'), (i) => i.type === 'guide' && !i.book && !topical(i)],
  ['books', msg('Books'), (i) => !!i.book],
  ['orig', msg('Hebrew and Greek'), ofType('original')],
  ['trans', msg('Older Translations'), ofType('translation')],
  ['geo', msg('Maps'), ofType('map')],
  ['who', msg('People and Family Trees'), ofType('people')],
  ['ms', msg('Manuscripts'), ofType('manuscript')],
  ['xref', msg('Cross References'), ofType('crossrefs')],
  ['comm', msg('Commentary'), ofType('commentary')],
  ['notes', msg('Study and Translation Notes'), ofType('notes')],
  ['serm', msg('Sermons'), ofType('sermon')],
  ['church', msg('Church Fathers and History (not Scripture)'), church],
  ['bg', msg('Background (not Scripture)'), (i) => i.type === 'background' && !church(i)],
  ['mine', msg('My Study'), ofType('builtin')],
  ['about', msg('Sources and Licenses'), ofType('about')],
];
// A line under the name where the name alone does not say what the thing is.
const HINT = msgs({ strongs: 'The Hebrew or Greek word behind the English.' });
// Other languages start collapsed so a long list stays short.
export const OPEN_LANGS = { bible: ['en'], word: ['en', 'he', 'grc'], topic: ['en'], serm: ['en'] };

export function buildLibrary(root, app) {
  let filter = '';
  const list = el('div', { class: 'groups' });
  const input = el('input', { type: 'search', placeholder: tr('Filter the library'), 'aria-label': tr('Filter the library'), oninput: (e) => { filter = e.target.value.toLowerCase(); draw(); } });
  const helpBtn = app.help ? el('button', { class: 'libhelp', type: 'button', onclick: () => app.help() }, tr('Help')) : null;
  const jump = el('select', { 'aria-label': tr('Go to a language'), class: 'langjump', onchange: (e) => goTo(e.target.value) });
  root.replaceChildren(el('div', { class: 'lhrow' }, ...[el('h2', { class: 'lh' }, tr('Library')), helpBtn].filter(Boolean)), input, jump, list);

  // Open one language of Bible Versions and bring it into view, so a long list needs no scrolling.
  function goTo(code) {
    if (!code) return;
    const S = app.S.settings;
    S.collapsed.bible = false;
    S.collapsed[`lang:${code}`] = false;
    filter = ''; input.value = '';
    app.save();
    draw();
    const b = [...list.querySelectorAll('button')].find((x) => x.dataset.k === `lang:${code}`);
    b?.scrollIntoView({ block: 'start' });
    b?.focus({ preventScroll: true });
    jump.value = '';
  }
  // Only worth showing when the list is long.
  function drawJump(bibles) {
    const groups = languageGroups(bibles);
    jump.hidden = groups.length < 6;
    jump.replaceChildren(el('option', { value: '' }, tr('Go to a language...')),
      ...groups.map(({ code, items }) => el('option', { value: code }, `${langName(code)} (${items.length})`)));
  }

  function row(i) {
    const text = isText(i);
    const b = badge(i);
    return el('li', {},
      el('button', {
        class: `it${app.isOpen(i.id) ? ' open' : ''}`, type: 'button', dataset: { k: `it:${i.id}` }, draggable: text ? 'true' : null,
        title: `${i.description || i.name}${i.license ? `\n${tr('License: {0}', i.license)}` : ''}${i.coverage && /^(Partial|New|Old)/.test(i.coverage) ? `\n${i.coverage}` : ''}${text ? `\n${tr('Drag onto a Bible to show it verse by verse with that text')}` : ''}`,
        ondragstart: (e) => { e.dataTransfer.setData(MIME, i.id); e.dataTransfer.effectAllowed = 'copy'; },
        onclick: () => app.open(i.id),
      }, el('span', { class: 'nm' }, i.name, i.id === defaultText(manifest().items.filter((t) => t.type === 'bible' || t.type === 'translation'))?.id ? el('span', { class: 'rec' }, tr('Default')) : null,
        LEVEL[i.id] || HINT[i.id] || i.category ? el('span', { class: 'lv' }, tr(LEVEL[i.id] || HINT[i.id] || i.category)) : null), b ? el('span', { class: 'bd' }, b) : (i.lang && !text ? el('span', { class: 'tg' }, i.lang) : null)),
      text ? el('button', { class: 'add', type: 'button', dataset: { k: `info:${i.id}` }, title: tr('Sources and license'), 'aria-label': tr('Sources and license of {0}', i.name), onclick: () => { app.open('sources'); bus.emit('source:focus', i.id); } }, icon('info')) : null,
      text ? el('button', { class: 'add', type: 'button', dataset: { k: `add:${i.id}` }, title: tr('Show it with the Bible you are reading'), 'aria-label': tr('Show {0} with the Bible you are reading', i.name), onclick: () => app.addToBible(i.id) }, icon('plus')) : null);
  }

  // The easiest places to start come first, and further copies of the same texts are folded away.
  function versions(code, its) {
    const own = parseTag(readerLang());
    const rank = (i) => {
      const n = FIRST.indexOf(i.id);
      if (n >= 0) return n;
      // the reader's script for Chinese, then the leading translation of their language
      if (own.script && i.script && i.script !== own.script) return FIRST.length + 2;
      return LEAD[own.base] === i.id ? -1 : FIRST.length;
    };
    const main = its.filter((i) => !REPEATS.has(i.id)).sort((a, b) => rank(a) - rank(b));
    const repeats = its.filter((i) => REPEATS.has(i.id));
    if (!repeats.length || !main.length) return (main.length ? main : its).map(row);
    const key = `more:${code}`;
    const closed = !filter && (app.S.settings.collapsed[key] ?? true);
    return [
      ...main.map(row),
      el('li', { class: 'lang' }, el('button', {
        class: 'lh2 more', type: 'button', dataset: { k: key }, 'aria-expanded': !closed,
        onclick: () => { app.S.settings.collapsed[key] = !closed; app.save(); },
      }, el('span', {}, tr('More editions of these texts')), el('span', { class: 'count' }, repeats.length))),
      ...(closed ? [] : repeats.map(row)),
    ];
  }

  // A section by language: English first, then A to Z by the language's English name. A work that covers more than one
  // language (Strong's: Hebrew and Greek) has none and stays at the top.
  function byLanguage(section, its) {
    const any = section === 'bible' ? [] : its.filter((i) => !i.lang);
    const groups = languageGroups(its.filter((x) => !any.includes(x)));
    const own = baseLang(readerLang());
    const out = groups.map(({ code, items }) => {
      const key = section === 'bible' ? `lang:${code}` : `lang:${section}:${code}`;
      const stored = app.S.settings.collapsed[key];
      const closed = !filter && (stored ?? !(code === own || OPEN_LANGS[section].includes(code)));
      return [
        el('li', { class: 'lang' }, el('button', {
          class: 'lh2', type: 'button', dataset: { k: key }, 'aria-expanded': !closed,
          onclick: () => { app.S.settings.collapsed[key] = !closed; app.save(); },
        }, el('span', {}, langName(code)), el('span', { class: 'count' }, items.length))),
        ...(closed ? [] : versions(code, items)),
      ];
    });
    // The reader's own language goes above works that cover several; English readers see those first, as before.
    const top = own !== 'en' && groups[0]?.code === own ? 1 : 0;
    return [...out.slice(0, top), [...any.map(row)], ...out.slice(top)].flat();
  }

  function draw() {
    const all = [...manifest().items, ...Object.values(BUILTIN)];
    // The list is rebuilt, so note which entry has the focus and give it back afterwards.
    const held = list.contains(document.activeElement) ? document.activeElement.dataset.k : null;
    const groups = GROUPS.map(([key, title, member, grouped]) => {
      const its = all.filter((i) => member(i) && (!filter || `${i.name} ${i.short} ${i.lang || ''} ${langName(i.lang)} ${i.license || ''} ${i.description || ''}`.toLowerCase().includes(filter)));
      if (!its.length) return null; // an empty group tells the reader nothing
      const closed = app.S.settings.collapsed[key] && !filter;
      return el('section', { class: 'group' },
        el('button', { class: 'gh', type: 'button', dataset: { k: key }, 'aria-expanded': !closed, onclick: () => { app.S.settings.collapsed[key] = !app.S.settings.collapsed[key]; app.save(); } },
          el('span', {}, tr(title)), el('span', { class: 'count' }, its.length)),
        closed ? null : el('ul', {}, ...(grouped || OPEN_LANGS[key] ? byLanguage(key, its) : mineFirst(its).map(row))));
    }).filter(Boolean);
    drawJump(all.filter(ofType('bible')));
    list.replaceChildren(...(groups.length ? groups : [el('p', { class: 'empty' }, tr('Nothing matches that.'))]));
    if (held) [...list.querySelectorAll('button')].find((b) => b.dataset.k === held)?.focus({ preventScroll: true });
  }
  draw();
  return { draw };
}
