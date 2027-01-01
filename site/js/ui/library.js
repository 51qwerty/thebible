import { el, MIME, icon } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { manifest, isText } from '../core/data.js';
import { BUILTIN } from '../viewers/index.js';
import { langName, languageGroups, badge, readerLang, baseLang, mineFirst, parseTag } from '../core/lang.js';
import { FIRST, LEVEL, LEAD, REPEATS, defaultText } from './versions.js';
import { tr, msg, msgs } from '../core/i18n.js';
import { bookOf } from '../core/refs.js';

// Order follows the original sketch; groups added since come after it.
const ofType = (t) => (i) => i.type === t;
// Topical study resources arrange passages by subject; dictionaries and lexicons explain words.
const TOPICAL = new Set(['torrey', 'nave', 'find-help']);
const topical = (i) => TOPICAL.has(i.id);
const wordStudy = (i) => (i.type === 'lexicon' || i.type === 'lexica') && !topical(i);
// Early Christian writers and church history have their own section; the other background texts (Josephus) stay under Background.
const CHURCH = new Set(['apostolic-fathers', 'ccel-anf', 'ccel-npnf1', 'ccel-npnf2', 'ccel-demonstration',
  'ccel-schaff-history', 'ccel-robertson', 'ccel-bede', 'ccel-miller', 'ccel-bacon', 'ccel-baird', 'ccel-wace']);
// Church histories imported like books (scripts/books.py, category "Church history") are listed there too.
const church = (i) => CHURCH.has(i.id) || i.category === 'Church history';
// Apocryphal and other books outside some or all canons, in groups by who receives them. A group holds books that stand
// inside some Bibles (opened there; no Bible's text changes) or works of their own. The note says who counts it as Scripture.
const APOCRYPHA = [
  { id: 'deutero', title: msg('Deuterocanon (Apocrypha)'),
    note: msg('Scripture in the Roman Catholic and Orthodox churches. Protestants generally call these books the Apocrypha and do not count them as Scripture.'),
    books: ['Tob', 'Jdt', 'AddEsth', 'EsthGr', 'Wis', 'Sir', 'Bar', 'EpJer', 'PrAzar', 'Sus', 'Bel', 'DanGr', '1Macc', '2Macc'] },
  { id: 'orthodox', title: msg('Also in Orthodox Bibles'),
    note: msg('In Greek and Russian Orthodox Bibles, not in the Roman Catholic canon.'),
    books: ['1Esd', 'PrMan', 'Ps151', '3Macc'] },
  { id: 'appendix', title: msg('Books printed in appendices'),
    note: msg('2 Esdras is in the Slavonic Bible and in an appendix to the Latin Vulgate. 4 Maccabees is in an appendix to the Greek Bible.'),
    books: ['2Esd', '4Macc'] },
  { id: 'otp', title: msg('Old Testament pseudepigrapha'),
    note: msg('1 Enoch is Scripture in the Ethiopian Orthodox Tewahedo and Eritrean Orthodox Tewahedo churches, and Jude 14-15 quotes it. The Testaments of the Twelve Patriarchs, handed down by Christians, are in the Armenian Bible printed in 1666. Most churches and Jewish communities do not receive these books.'),
    items: ['enoch'],
    // A work printed inside a larger book on the site: opened at its own division there.
    parts: [{ item: 'ccel-anf', work: 'anf08', label: 'The Testaments of the Twelve Patriarchs.', title: msg('Testaments of the Twelve Patriarchs') }] },
  { id: 'nta', title: msg('New Testament apocrypha'),
    note: msg('Found in many Latin Bible manuscripts and in the Wycliffe Bible. It is not one of the books of the New Testament.'),
    books: ['EpLao'] },
];
// Creeds, confessions, catechisms and theology stand together, whether they were imported as a guide or as a book.
const CATECHISMS = new Set(['book-baltimore-catechism-1', 'book-baltimore-catechism-2', 'book-luther-catechism-ja']);
const doctrine = (i) => (i.type === 'guide' && !i.book && !i.daily && !topical(i)) || CATECHISMS.has(i.id) || i.category === 'Theology';
const APART = new Set(APOCRYPHA.flatMap((g) => g.items || []));
const apart = (i) => APART.has(i.id);
// Ancient histories are imported like books (scripts/books.py) and listed with the background texts.
const history = (i) => i.category === 'Ancient history';
const GROUPS = [
  ['bible', msg('Bible Versions'), ofType('bible'), true],
  ['word', msg('Word Study'), wordStudy, true],
  ['topic', msg('Topical Study'), topical, true],
  ['help', msg('Creeds, Catechisms and Theology'), doctrine],
  ['daily', msg('Daily Readings'), (i) => i.type === 'guide' && !i.book && !!i.daily],
  ['books', msg('Books'), (i) => !!i.book && !history(i) && !church(i) && !doctrine(i)],
  ['orig', msg('Hebrew and Greek'), (i) => i.type === 'original' || i.type === 'syntax'],
  ['trans', msg('Older Translations'), ofType('translation')],
  ['geo', msg('Maps'), ofType('map')],
  ['who', msg('People and Family Trees'), ofType('people')],
  ['time', msg('Timeline'), ofType('timeline')],
  ['ms', msg('Manuscripts'), ofType('manuscript')],
  ['xref', msg('Cross References'), ofType('crossrefs')],
  ['comm', msg('Commentary'), ofType('commentary')],
  ['notes', msg('Study and Translation Notes'), ofType('notes')],
  ['serm', msg('Sermons'), ofType('sermon')],
  ['apoc', msg('Apocrypha and Non-Canonical Books'), apart],
  ['church', msg('Church Fathers and History (not Scripture)'), church],
  ['bg', msg('Background (not Scripture)'), (i) => (i.type === 'background' && !church(i) && !apart(i)) || history(i)],
  ['mine', msg('My Study'), ofType('builtin')],
  ['about', msg('Sources and Licenses'), ofType('about')],
];
// A line under the name where the name alone does not say what the thing is.
const HINT = msgs({ strongs: 'The Hebrew or Greek word behind the English.' });
// Which sections are grouped by language. Every language group starts collapsed, see byLanguage.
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
      const closed = !filter && (stored ?? true); // every language starts minimized until opened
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

  // The apocrypha section: each group's books (in whichever Bible has them) and works. Returns null when nothing is left.
  function apocrypha(title, all) {
    const held = new Set(all.filter(isText).flatMap((i) => i.books || []));
    const hit = (...words) => !filter || words.join(' ').toLowerCase().includes(filter);
    let count = 0;
    const parts = APOCRYPHA.flatMap((g) => {
      const whole = hit(tr(title), tr(g.title));
      const books = (g.books || []).filter((b) => held.has(b) && (whole || hit(bookOf(b)?.name || b)));
      const works = all.filter((i) => g.items?.includes(i.id) && (whole || hit(i.name, i.short, i.description || '')));
      const inner = (g.parts || []).filter((p) => all.some((i) => i.id === p.item) && (whole || hit(tr(p.title))));
      if (!books.length && !works.length && !inner.length) return [];
      count += books.length + works.length + inner.length;
      return [
        el('li', { class: 'lang kind' }, el('strong', {}, tr(g.title)), el('p', {}, tr(g.note))),
        ...books.map((b) => el('li', {}, el('button', { class: 'it', type: 'button', dataset: { k: `book:${b}` }, onclick: () => app.readBook(b) },
          el('span', { class: 'nm' }, bookOf(b)?.name || b)))),
        ...works.map(row),
        ...inner.map((p) => el('li', {}, el('button', { class: 'it', type: 'button', dataset: { k: `part:${p.label}` }, onclick: () => app.readPart(p.item, p.work, p.label) },
          el('span', { class: 'nm' }, tr(p.title), el('span', { class: 'lv' }, all.find((i) => i.id === p.item).name))))),
      ];
    });
    if (!count) return null;
    const closed = !filter && (app.S.settings.collapsed.apoc ?? true); // a long list: closed until asked for
    return el('section', { class: 'group' },
      el('button', { class: 'gh', type: 'button', dataset: { k: 'apoc' }, 'aria-expanded': !closed, onclick: () => { app.S.settings.collapsed.apoc = !closed; app.save(); } },
        el('span', {}, tr(title)), el('span', { class: 'count' }, count)),
      closed ? null : el('ul', {}, ...parts));
  }

  // Everything a work can be found by: its names, language, license, description, author or credit, subject and volumes.
  const sought = (i) => [i.name, i.short, i.lang || '', langName(i.lang), i.license || '', i.description || '', i.attribution || '', i.category || '',
    ...[i.works, i.volumes].flatMap((x) => (Array.isArray(x) ? x : [])) // the timeline's volumes are {number: address}
      .map((w) => (typeof w === 'string' ? w : [w.name, w.title].filter(Boolean).join(' ')))].join(' ').toLowerCase();

  function draw() {
    const all = [...manifest().items, ...Object.values(BUILTIN)];
    // The list is rebuilt, so note which entry has the focus and give it back afterwards.
    const held = list.contains(document.activeElement) ? document.activeElement.dataset.k : null;
    const groups = GROUPS.map(([key, title, member, grouped]) => {
      if (key === 'apoc') return apocrypha(title, all);
      const its = all.filter((i) => member(i) && (!filter || sought(i).includes(filter)));
      if (!its.length) return null; // an empty group tells the reader nothing
      const closed = (app.S.settings.collapsed[key] ?? true) && !filter; // every section starts minimized until opened
      return el('section', { class: 'group' },
        el('button', { class: 'gh', type: 'button', dataset: { k: key }, 'aria-expanded': !closed, onclick: () => { app.S.settings.collapsed[key] = !closed; app.save(); } },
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
