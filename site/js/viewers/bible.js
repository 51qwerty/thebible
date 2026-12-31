import { el, fill, iconButton, MIME, copy } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { isPhone } from '../core/phone.js';
import { item, itemsOf, isText, hasBook, hasZero, getChapter, getBook, getRed, getNative, getXrefs, getGlosses, getConcordance, parseStrongs, originalFor, syntaxOf, getSyntax } from '../core/data.js';
import { fmtRef, books, bookOf, step } from '../core/refs.js';
import { store } from '../core/store.js';
import { footnoteFor, showFootnote } from '../ui/footnote.js';
import { sermonsOn } from './sermons.js';
import { WORD, MAQAF, isTokens, plain, matcher, tokenRanges, quote, chapterOf } from '../core/text.js';
import { contextGlosses } from '../core/align.js';
import { meaning } from '../core/syntax.js';
import { showOutline } from '../ui/wordlinks.js';
import { htmlLang, isRtl, baseLang, mineFirst } from '../core/lang.js';
import { createScroller } from './scroller.js';
import { createSelection } from './select.js';
import * as study from './bible-study.js';
import { showList, showCited, citedIn, sermonSections, peopleIn, eventsOn, manuscriptsOf } from '../ui/connections.js';
import { loadPlaces, placesInVerse, placesInChapter, placesInBook, showOnMap } from '../core/placeindex.js';
import { tr, trn, msg, msgs, num, textAttrs, textDir } from '../core/i18n.js';

const LAYER_MIME = 'text/x-thebible-layer';
// Interlinear ("word by word") needs an original-language text. Other texts can carry Strong's numbers too
// (WEBBE, BSB, Spanish BES ...): their words are clickable, but they read as ordinary lines.
const isOrig = (it) => it?.type === 'original';
const hasTokens = (it) => !!it && (isOrig(it) || !!it.features?.tagged);
const xrefSet = () => itemsOf('crossrefs')[0]?.id;
const MODES = [['stack', msg('Stacked lines')], ['cols', msg('Side by side')], ['inter', msg('Word by word')]];
const PAGE = 100; // search results added at a time
const TESTAMENT = msgs({ OT: 'the Old Testament', NT: 'the New Testament', AP: 'the Apocrypha' });
const count = num;
const SCRIPTS = [[/\p{sc=Greek}/u, msg('Greek'), 'grc'], [/\p{sc=Hebrew}/u, msg('Hebrew'), 'he']];

// Words are not all tab stops: each chapter has one, and the arrow keys move it (a "roving" tabindex).
const WORDS = '.w, .cell';
function setStop(n, on) {
  if (n.classList.contains('cell')) n.setAttribute('tabindex', on ? '0' : '-1'); // a button either way
  else if (on) {
    n.setAttribute('tabindex', '0');
    n.setAttribute('role', 'button');
    n.setAttribute('aria-description', tr('Look up this word. Arrow keys move to other words.'));
  } else for (const a of ['tabindex', 'role', 'aria-description']) n.removeAttribute(a);
}
function rove(n) {
  for (const o of n.closest('.chapter').querySelectorAll(WORDS)) if (o !== n && o.getAttribute('tabindex') === '0') setStop(o, false);
  setStop(n, true);
}

// The verse menu that is open, if any (only one at a time, whichever pane it came from).
let menu = null; // { m, btn, outside }
const closer = () => closeMenu(); // what the phone's Back button calls
function closeMenu(refocus) {
  if (!menu) return;
  const { m, btn, outside } = menu;
  menu = null;
  bus.emit('overlay:done', closer);
  document.removeEventListener('click', outside);
  const had = m.contains(document.activeElement);
  m.remove();
  btn.setAttribute('aria-expanded', 'false');
  if (refocus || had) btn.focus({ preventScroll: true });
}
function menuKeys(e) {
  const all = [...menu.m.querySelectorAll('button:not([hidden])')];
  const i = all.indexOf(document.activeElement);
  const to = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: all.length - 1 }[e.key];
  if (to !== undefined) { e.preventDefault(); all[(to + all.length) % all.length].focus(); }
  else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeMenu(true); }
  else if (e.key === 'Tab') closeMenu(true); // Tab then carries on from the verse number
}

export default {
  mount(ctx) {
    const { pane, host, bar } = ctx;
    loadPlaces().catch(() => {}); // the verse menu's "Places in this verse"
    const cfg = (pane.cfg ??= {});
    cfg.layers ??= [ctx.item.id];
    cfg.mode ??= isOrig(ctx.item) ? 'inter' : 'stack';
    cfg.red ??= true;
    cfg.xref ??= false;
    cfg.heads ??= true; // the source's own headings, psalm titles and footnotes
    cfg.scroll ??= true; // continuous reading across chapters and books
    let searchSeq = 0;
    const views = new WeakMap(); // chapter section -> { p, rows }, for the verse menu and cross-reference buttons

    const chips = el('div', { class: 'chips' });
    const opts = el('div', { class: 'opts' });
    const searchBar = el('form', { class: 'searchbar', hidden: true });
    const results = el('div', { class: 'results', hidden: true });
    const text = el('div', { class: 'text' });
    bar.append(chips, opts, searchBar, results);
    host.append(text);
    host.tabIndex = 0; // so the keyboard can scroll the text

    // ---- toolbar ---------------------------------------------------------------------------------------------
    function buildBar() {
      const ids = cfg.layers.filter((id) => item(id));
      chips.replaceChildren(
        ...ids.map((id) => el('span', {
          class: 'chip',
          draggable: ids.length > 1 ? 'true' : null,
          title: `${item(id).name}${ids.length > 1 ? ` ${tr('(drag to reorder)')}` : ''}`,
          ondragstart: (e) => e.dataTransfer.setData(LAYER_MIME, id),
          ondragover: (e) => { if (e.dataTransfer.types.includes(LAYER_MIME)) e.preventDefault(); },
          ondrop: (e) => {
            const from = e.dataTransfer.getData(LAYER_MIME);
            if (!from || from === id) return;
            e.preventDefault();
            e.stopPropagation();
            cfg.layers = cfg.layers.filter((x) => x !== from);
            cfg.layers.splice(cfg.layers.indexOf(id), 0, from);
            changed();
          },
        }, item(id).short,
        ids.length > 1 ? el('button', { class: 'x', type: 'button', 'aria-label': tr('Remove {0}', item(id).name), onclick: () => removeLayer(id) }, '×') : null)),
        addSelect(),
      );
      const anyTokens = ids.some((id) => isOrig(item(id))) || itemsOf('original').length > 0;
      const anyRed = ids.some((id) => item(id).features?.red);
      const anyExtra = ids.some((id) => item(id).features?.extra);
      fill(opts,
        el('select', { 'aria-label': tr('Layout'), onchange: (e) => { cfg.mode = e.target.value; changed(false); } },
          ...MODES.map(([v, l]) => el('option', { value: v, selected: cfg.mode === v, disabled: v === 'inter' && !anyTokens }, tr(l)))),
        anyRed ? toggle(tr('Red letters'), 'red') : null,
        anyExtra ? toggle(tr('Headings and footnotes'), 'heads') : null,
        itemsOf('crossrefs').length ? toggle(tr('Cross references'), 'xref') : null,
        toggle(tr('Continuous scrolling'), 'scroll'),
        el('button', { class: 'btn', type: 'button', onclick: () => { searchBar.hidden = !searchBar.hidden; if (!searchBar.hidden) searchBar.querySelector('input').focus(); } }, tr('Search')),
      );
      if (!searchBar.children.length) {
        searchBar.append(
          el('input', { type: 'search', placeholder: tr('Words, "a phrase", or H430 / G26'), 'aria-label': tr('Search the texts in this pane') }),
          el('select', { 'aria-label': tr('Search scope') },
            el('option', { value: 'book' }, tr('This book')), el('option', { value: 'test' }, tr('This testament')), el('option', { value: 'all', selected: true }, tr('Whole Bible'))),
          el('label', { class: 'tog' }, el('input', { type: 'checkbox', checked: cfg.whole, onchange: (e) => { cfg.whole = e.target.checked; ctx.save(); } }), tr('Whole words')),
          el('button', { class: 'btn', type: 'submit' }, tr('Find')),
        );
        searchBar.addEventListener('submit', (e) => { e.preventDefault(); runSearch(searchBar.querySelector('input').value, searchBar.querySelector('select').value); });
      }
    }
    const toggle = (label, key) => el('label', { class: 'tog' }, el('input', { type: 'checkbox', checked: cfg[key], onchange: (e) => { cfg[key] = e.target.checked; changed(false); } }), label);

    function addSelect() {
      const groups = [['bible', tr('Bible versions')], ['translation', tr('Translations')], ['original', tr('Original languages')]];
      const sel = el('select', { class: 'addsel', 'aria-label': tr('Add a text to this view'), onchange: (e) => { addLayer(e.target.value); } },
        el('option', { value: '' }, tr('+ Add text')),
        ...groups.map(([t, label]) => {
          const list = mineFirst(itemsOf(t)).filter((i) => !cfg.layers.includes(i.id));
          return list.length ? el('optgroup', { label }, ...list.map((i) => el('option', { value: i.id }, i.name))) : null;
        }));
      return sel;
    }

    function changed(rebuild = true) {
      selection.clear();
      ctx.save();
      if (rebuild) buildBar();
      markScrolling();
      render(true);
    }
    function addLayer(id) {
      const it = item(id);
      if (!isText(it) || cfg.layers.includes(id)) return;
      cfg.layers.push(id);
      if (isOrig(it)) cfg.mode = 'inter';
      else if (cfg.layers.length === 2) cfg.mode = 'stack';
      changed();
    }
    function removeLayer(id) {
      if (cfg.layers.length < 2) return;
      cfg.layers = cfg.layers.filter((x) => x !== id);
      if (cfg.mode === 'inter' && !cfg.layers.some((x) => isOrig(item(x)))) cfg.mode = 'stack';
      changed();
    }

    // ---- rendering -------------------------------------------------------------------------------------------
    const heading = (p) => el('div', { class: 'chead' },
      iconButton('prev', tr('Previous chapter'), () => go(step(p, -1))),
      el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`),
      iconButton('next', tr('Next chapter'), () => go(step(p, 1))),
      iconButton('share', tr('Share this passage'), (e) => selection.shareChapter(e.currentTarget), 'sharebtn'));
    const go = (r) => r && ctx.goto(r);

    function words(v, r, red, supplied) {
      const f = document.createDocumentFragment();
      const isRed = (k) => red === 1 || (Array.isArray(red) && red.some(([a, z]) => k >= a && k < z));
      const mk = (t, k, s = '', extra = {}) => el('span', { class: `w${cfg.red && isRed(k) ? ' red' : ''}${supplied?.some(([a, z]) => k >= a && k < z) ? ' supplied' : ''}`, dataset: { l: r.id, s, ...extra } }, t);
      if (isTokens(v)) {
        v.forEach((t, k) => f.append(mk(t[0], k, t[2] || '', isOrig(r.it) ? study.wordData(t) : {}), (t[1] || '') + (t[1] && t[1].endsWith(MAQAF) ? '' : ' ')));
      } else { // every word can be tapped: with or without a dictionary, Word Study lists the verse's Hebrew or Greek
        let i = 0;
        v.split(WORD).forEach((s, j) => (j % 2 ? f.append(mk(s, i++)) : f.append(s)));
      }
      return f;
    }

    // Attribution stays in view under the text: who made it, under what license, and where it came from.
    function credits(its) {
      const lines = its.map((i) => el('p', {},
        el('strong', {}, i.short), ' · ', i.name, ' · ',
        i.license_url ? el('a', { href: i.license_url, target: '_blank', rel: 'noopener noreferrer' }, i.license || tr('license')) : (i.license || tr('license not recorded')),
        i.source_url ? [' · ', el('a', { href: i.source_url, target: '_blank', rel: 'noopener noreferrer' }, tr('source'))] : null,
        i.machine_translation ? ` · ${tr('machine translation')}` : null,
        i.extra_source ? ` · ${tr('italics and psalm titles from {0}', i.extra_source)}` : null,
        i.attribution ? el('span', { class: 'attr', ...textAttrs() }, ` ${i.attribution}`) : null));
      return el('details', { class: 'credits' },
        el('summary', {}, `${tr('Sources and licenses')}${its.length > 1 ? ` (${its.length})` : ''}`),
        ...lines,
        el('button', { class: 'link', type: 'button', onclick: () => ctx.open('sources') }, tr('All sources and licenses')));
    }

    // One chapter as its own section. `p` is { b, c }; the focused verse comes from the shared passage.
    async function buildChapter(p) {
      const cur = ctx.passage();
      const focused = cur.b === p.b && cur.c === p.c ? cur : {};
      const ids = cfg.layers.filter((id) => item(id));
      const load = async (id) => {
        // getBook returns null on a failed fetch, which must not read as "this text lacks the book".
        if (hasBook(id, p.b) && !(await getBook(id, p.b))) throw new Error(`could not load ${id} ${p.b}`);
        return getChapter(id, p.b, p.c);
      };
      const rows = await Promise.all(ids.map(async (id) => ({ id, it: item(id), v: await load(id) })));
      let tokenRow = cfg.mode === 'inter' ? rows.find((r) => isOrig(r.it) && r.v.some(isTokens)) : null;
      if (cfg.mode === 'inter' && !tokenRow) { // no Hebrew/Greek layer covers this book: use the matching original text automatically
        const o = originalFor(p.b);
        const v = o ? await load(o.id) : [];
        if (v.some(isTokens)) { tokenRow = { id: o.id, it: o, v }; rows.unshift(tokenRow); }
      }
      // Meanings in the word-by-word view follow the English verse beside it, or the KJV when none is open.
      const english = tokenRow && !rows.some((r) => r !== tokenRow && !isOrig(r.it) && baseLang(r.it.lang) === 'en' && r.v.length) && hasBook('kjv', p.b)
        ? await load('kjv') : [];
      const reds = Object.fromEntries(await Promise.all(rows.map(async (r) => [r.id, await getRed(r.id)])));
      const nat = Object.fromEntries(await Promise.all(rows.map(async (r) => [r.id, await getNative(r.id)])));
      const xr = cfg.xref && xrefSet() ? await getXrefs(xrefSet(), p.b) : {};
      const gl = tokenRow ? await getGlosses(tokenRow.it.lang === 'he' ? 'H' : 'G') : {};
      const extras = await study.loadExtras(rows, p.b);
      // published meanings of the words, where the text has them; the others are worked out from the English
      const made = tokenRow && syntaxOf(tokenRow.id, p.b);
      const said = made ? (await getSyntax(made.id, p.b, p.c).catch(() => null))?.w : null;

      const hl = store.highlights();
      const notes = store.notes();
      const marks = store.bookmarks();
      const live = rows.filter((r) => r.v.length);
      const missing = rows.filter((r) => !r.v.length && r !== tokenRow);
      const out = [heading(p)];
      if (missing.length) {
        out.push(el('p', { class: 'note' }, trn(missing.length, '{0} does not include {1}.', '{0} do not include {1}.', missing.map((r) => r.it.short).join(', '), p.c === 0 ? tr('a chapter 0 of {0}', bookOf(p.b)?.name || p.b) : bookOf(p.b)?.name || p.b)));
      }
      const count = Math.max(0, ...live.map((r) => r.v.length));
      if (!count) out.push(el('p', { class: 'note' }, tr('There is nothing to show for this passage in the selected texts.')));

      if (cfg.mode === 'cols' && live.length > 1) {
        out.push(el('div', { class: 'colheads', 'aria-hidden': true }, el('span', {}),
          el('div', { class: 'mode-cols', style: `--cols:${live.length}` }, ...live.map((r) => el('strong', { title: r.it.name }, r.it.short)))));
      }

      for (let n = 1; n <= count; n++) {
        if (live.every((r) => r.v[n - 1] == null)) continue; // verse absent from every selected text
        const ref = `${p.b}.${p.c}.${n}`;
        const focus = focused.v && n >= focused.v && n <= (focused.ve || focused.v);
        out.push(...[study.endingHeading(p.b, p.c, n), ...(cfg.heads ? study.headingsFor(extras, live, p.c, n) : [])].filter(Boolean));
        const row = el('div', { class: `verse${hl[ref] ? ' hl' : ''}${focus ? ' focus' : ''}${notes[ref] ? ' noted' : ''}${marks[ref] ? ' marked' : ''}`, dataset: { ref } });
        row.append(el('button', { class: 'num', type: 'button', 'aria-haspopup': 'menu', 'aria-expanded': false, 'aria-label': tr(notes[ref] ? msg('{0}, has a note, options') : msg('{0}, options'), study.numberName(p.b, p.c, n)), 'aria-pressed': !!hl[ref], title: notes[ref] ? tr('Has a note') : null, dataset: { n } }, study.numberLabel(p.b, p.c, n)));
        if (xr[ref]?.length) row.append(el('button', { class: 'xr', type: 'button', title: trn(xr[ref].length, '{0} cross references', '{0} cross references', xr[ref].length), 'aria-label': tr('Cross references for verse {0}', n), dataset: { n } }, '↗'));
        const lines = el('div', { class: `lines mode-${cfg.mode}`, style: `--cols:${live.length}` });
        for (const r of live) {
          const v = r.v[n - 1];
          const own = nat[r.id][ref]; // this edition numbers the verse differently
          const ownTag = own && v != null ? el('span', { class: 'nat', title: tr('Numbered {0} in {1}', own, r.it.name) }, own) : null;
          if (r === tokenRow && isTokens(v)) {
            const eng = live.find((x) => x !== tokenRow && !isOrig(x.it) && baseLang(x.it.lang) === 'en' && x.v[n - 1] != null);
            const cg = contextGlosses(v, gl, plain((eng ? eng.v : english)[n - 1] || ''));
            const published = v.map((t, i) => meaning(said?.[n - 1]?.[i]));
            lines.append(el('div', { class: 'cells', lang: htmlLang(r.it), translate: 'yes', dir: isRtl(r.it.lang, r.it.script) ? 'rtl' : 'ltr' },
              ownTag,
              study.aramaicTag(v, r.it.lang),
              ...v.map((t, i) => el('button', { class: `cell${study.aramaicClass(t, r.it.lang)}`, type: 'button', title: study.cellTitle(t, r.it.lang), dataset: { l: r.id, s: t[2] || '', t: t[0], ...study.wordData(t) } },
                el('span', { class: 'orig', translate: 'no' }, t[0]),
                published[i] ? el('span', { class: 'gl', title: tr('Published meaning, from {0}', made.short) }, published[i])
                  : el('span', { class: cg[i].ctx ? 'gl' : 'gl lex', title: cg[i].ctx ? tr('How this word is rendered in this verse') : tr('Dictionary meaning (no matching English word found in this verse)') }, cg[i].g),
                el('span', { class: 'sn' }, t[2] || '')))));
          } else {
            const line = el('p', { class: 'line', lang: htmlLang(r.it), dir: textDir(isRtl(r.it.lang, r.it.script)) });
            if (live.length > 1) line.append(el('span', { class: 'tag' }, r.it.short));
            if (ownTag) line.append(ownTag);
            const arc = isOrig(r.it) && study.aramaicTag(v, r.it.lang);
            if (arc) line.append(arc);
            if (v == null) line.append(el('span', { class: 'muted' }, '—'));
            else line.append(el('span', { translate: 'no' }, words(v, r, reds[r.id][ref], study.suppliedWords(extras, r.id, p.c, n))));
            if (cfg.heads) line.append(...study.footnotes(extras, r.id, p.c, n));
            lines.append(line);
          }
        }
        row.append(lines);
        out.push(row);
      }
      if (live.length) out.push(...[study.signsLegend(live), credits([...live.map((r) => r.it), ...(said ? [made] : [])])].filter(Boolean));
      const section = el('section', { class: 'chapter', 'aria-label': `${bookOf(p.b)?.name || p.b} ${p.c}` }, ...out);
      views.set(section, { p, rows: live, natives: nat });
      selection.paint(section);
      section.querySelectorAll('.cell').forEach((c) => setStop(c, false));
      const stop = ((focused.v && section.querySelector(`[data-ref="${p.b}.${p.c}.${focused.v}"]`)) || section).querySelector(WORDS);
      if (stop) setStop(stop, true);
      return section;
    }

    // ---- scrolling -------------------------------------------------------------------------------------------
    // Books that none of this pane's texts include are passed over while scrolling.
    const covered = (b, c) => cfg.layers.some((id) => hasBook(id, b) && (c !== 0 || hasZero(id, b)));
    const scroller = createScroller({
      host, container: text,
      build: buildChapter,
      step: (p, dir) => step(p, dir, covered),
      enabled: () => cfg.scroll,
      limit: () => (cfg.mode === 'inter' ? 3 : 5),
      onRead: (p) => { closeMenu(); ctx.scrolled(p); },
      errorNode: (retry) => el('p', { class: 'note' }, tr('This chapter could not be loaded. '), el('button', { class: 'link', type: 'button', onclick: retry }, tr('Try again'))),
    });
    const markScrolling = () => host.closest('.pane')?.classList.toggle('continuous', cfg.scroll);
    const render = (keep = false) => scroller.show(ctx.passage(), { keep });

    // ---- interaction -----------------------------------------------------------------------------------------
    const viewOf = (node) => views.get(node.closest('.chapter'));
    const selection = createSelection({ host, ctx, layers: () => cfg.layers, viewOf });
    function verseMenu(btn) {
      closeMenu();
      const { p, rows, natives } = viewOf(btn);
      const n = +btn.dataset.n;
      const ref = `${p.b}.${p.c}.${n}`;
      bus.emit('focusVerse', { b: p.b, c: p.c, v: n });
      const m = el('div', { class: 'menu', role: 'menu', 'aria-label': tr('Verse {0}', n), onkeydown: menuKeys });
      const item_ = (label, fn, props) => el('button', { type: 'button', role: 'menuitem', ...props, onclick: () => { closeMenu(true); fn(); } }, label);
      const add = (label, fn) => m.append(item_(label, fn));
      // further choices replace the menu's entries, with a way back
      const opener = (label, shown, entries) => el('button', { type: 'button', role: 'menuitem', 'aria-haspopup': 'menu', onclick: (e) => { e.stopPropagation(); submenu(m, btn, label, entries()); } }, `${shown}…`);
      const more = (label, entries) => m.append(opener(label, label, entries));
      // One row for every work of a kind. `list` is [[label, fn], ...].
      const group = (label, list) => { if (list.length) m.append(opener(label, `${label} (${num(list.length)})`, () => list)); };
      // A row that is filled in once its data has arrived: it stays hidden if there turns out to be nothing.
      const later = (load) => {
        const slot = el('button', { type: 'button', role: 'menuitem', hidden: true });
        m.append(slot);
        load.then((made) => {
          if (menu?.m !== m) return;
          if (made) slot.replaceWith(made);
          else slot.remove();
          if (made?.isConnected) placeMenu(m, btn);
        }, () => slot.remove());
      };

      // ---- what is done with the verse itself comes first
      // The pane's first text that has this verse, not the Hebrew or Greek added automatically for word-by-word view.
      const first = cfg.layers.map((id) => rows.find((r) => r.id === id)).find((r) => r?.v[n - 1] != null) || rows.find((r) => r.v[n - 1] != null);
      // A range chosen in the reference box or a link ("John 3:16-18") can be copied whole from any of its verses.
      const cur = ctx.passage();
      const range = cur.b === p.b && cur.c === p.c && cur.ve > cur.v && n >= cur.v && n <= cur.ve ? [cur.v, cur.ve] : null;
      const texts = cfg.layers.map((id) => rows.find((r) => r.id === id)).filter(Boolean);
      const quoted = (list, from, to) => list.map((r) => {
        const q = quote(r.v, from, to);
        return q && `“${q.text}” — ${study.quoteRef(natives[r.id], p, q.from, q.to)} (${r.it.short})`;
      }).filter(Boolean).join('\n\n');
      const copies = (one, every, from, to) => { // `every` is a message: {0} is the number of texts, {1} and {2} the verses
        if (!first) return;
        add(one, () => copy(quoted([first], from, to)));
        const all = texts.filter((r) => quote(r.v, from, to));
        if (all.length > 1) add(tr(every, all.length, from, to), () => copy(quoted(all, from, to)));
      };
      const picks = selection.entries({ p, rows, n, btn });
      copies(tr('Copy verse'), msg('Copy verse in all {0} texts'), n, n);
      if (picks.share) add(...picks.share);
      add(store.highlights()[ref] ? tr('Remove highlight') : tr('Highlight'), () => {
        const on = store.toggleHighlight(ref);
        btn.closest('.verse').classList.toggle('hl', on);
        btn.setAttribute('aria-pressed', on);
      });
      add(...picks.bookmark);
      add(tr('Add a note'), () => { ctx.open('notes'); bus.emit('noteAt', { b: p.b, c: p.c, v: n, layer: first?.id }); });
      add(...picks.select);
      if (range) copies(tr('Copy verses {0}–{1}', ...range), msg('Copy verses {1}–{2} in all {0} texts'), ...range);
      add(tr('Copy link'), () => copy(ctx.link({ ...p, v: n, ve: undefined })));
      if (range) add(tr('Copy link to verses {0}–{1}', range[0], range[1]), () => copy(ctx.link({ ...p, v: range[0], ve: range[1] })));
      if (first) {
        const cited = [first, ...texts.filter((r) => r !== first)];
        for (const [from, to] of [[n, n], range].filter(Boolean)) {
          more(from === to ? tr('Cite verse') : tr('Cite verses {0}–{1}', from, to), () => study.citeEntries({ p, from, to, texts: cited, natives, link: (r) => ctx.link(r) }));
        }
      }

      // ---- then what the library has on it
      m.append(el('hr', { role: 'separator' }));
      if (xrefSet()) add(tr('Cross references'), () => ctx.open(xrefSet()));
      // the Berean Standard Bible's own footnote, where it has one (ui/footnote.js)
      later(footnoteFor(p.b, p.c, n).then((notes) => notes && item_(tr('Footnote from the Berean Standard Bible'), () => showFootnote(p.b, notes))));
      group(tr('Commentary'), itemsOf('commentary').filter((c) => c.books.includes(p.b)).map((c) => [c.short || c.name, () => { ctx.open(c.id); bus.emit('commentaryAt', { id: c.id, b: p.b, c: p.c, v: n }); }]));
      // --- translators' and study notes (viewers/studynotes.js)
      group(tr('Notes'), itemsOf('notes').filter((c) => c.books?.includes(p.b)).map((c) => [c.short || c.name, () => { ctx.open(c.id); bus.emit('notesAt', { id: c.id, b: p.b, c: p.c, v: n }); }]));
      // --- sermons (viewers/sermons.js): only the collections with a sermon on this verse, else on this chapter
      const preached = itemsOf('sermon').filter((c) => c.features?.by?.includes(p.b));
      if (preached.length) later(sermonRow(preached, { b: p.b, c: p.c, v: n }, opener));
      // every collection's sermons in one list (ui/connections.js)
      if (preached.length > 1) later(sermonSections(ctx.open, [{ b: p.b, c: p.c, v: n }]).then((found) => found.length > 1 && item_(tr('All sermons on this verse, one list ({0})', num(found.reduce((sum, [, rows]) => sum + rows.length, 0))), () => showList(tr('Sermons on {0}', fmtRef({ b: p.b, c: p.c, v: n })), found))));
      // --- end sermons
      later(citedIn(p.b, p.c, n).then((hits) => hits && item_(tr('Cited in ({0})', num(hits.length)), () => showCited(ctx.open, { b: p.b, c: p.c, v: n }, hits))));
      later(peopleIn(p.b, p.c, n).then((x) => x && opener(tr('People in this verse'), `${tr('People in this verse')} (${num(x.found.length)})`, () => x.found.map(([name, id]) => [name, () => { ctx.open(x.it.id, { person: id }); bus.emit('person:show', { item: x.it.id, person: id }); }]))));
      later(eventsOn(p.b, p.c, n).then((x) => x && opener(tr('On the timeline'), `${tr('On the timeline')} (${num(x.found.length)})`, () => x.found.map((e) => [e.t, () => { ctx.open(x.it.id, { at: { id: e.i, y: e.y } }); bus.emit('timeline:show', { item: x.it.id, id: e.i }); }]))));
      later(manuscriptsOf(p.b, p.c, n).then((x) => x && opener(tr('Manuscripts'), `${tr('Manuscripts')} (${num(x.verse.length + x.chapter.length)})`, () => [
        ...x.verse.map((id) => [item(id).short || item(id).name, () => ctx.open(id)]),
        ...x.chapter.map((id) => [tr('{0} (pages of this chapter)', item(id).short || item(id).name), () => ctx.open(id)])])));
      const built = originalFor(p.b) && syntaxOf(originalFor(p.b).id, p.b);
      if (built) add(tr('How this sentence is built'), () => showOutline(ctx.open, built, { b: p.b, c: p.c, v: n }));
      if (study.interlinearEntries({ p, verse: n, range, rows })) more(tr('Interlinear'), () => study.interlinearEntries({ p, verse: n, range, rows }));
      const here = placesInVerse(p.b, p.c, n);
      if (here.length) add(tr('Places in this verse ({0})', here.length), () => showOnMap(ctx.open, here.map((x) => x.id), { b: p.b, c: p.c, v: n }));
      const inCh = placesInChapter(p.b, p.c);
      if (inCh.length) add(trn(inCh.length, 'Map of this chapter ({0} places)', 'Map of this chapter ({0} places)', inCh.length), () => showOnMap(ctx.open, inCh.map((x) => x.id), { b: p.b, c: p.c }, { b: p.b, c: p.c }));
      const inBk = placesInBook(p.b);
      if (inBk.length) add(trn(inBk.length, 'Map of this book ({0} places)', 'Map of this book ({0} places)', inBk.length), () => showOnMap(ctx.open, inBk.map((x) => x.id), { b: p.b }, { b: p.b }));
      // A screen reader takes the arrow keys for itself while reading, so the verse's words are offered here as well.
      const line = btn.closest('.verse').querySelector(WORDS)?.closest('.line, .cells');
      if (line) {
        m.append(el('button', { type: 'button', role: 'menuitem', onclick: (e) => { e.stopPropagation(); listWords(m, line, btn); } }, tr('Look up a word')));
      }
      document.body.append(m);
      const outside = (e) => { if (!m.contains(e.target)) closeMenu(); };
      menu = { m, btn, outside };
      btn.setAttribute('aria-expanded', 'true');
      if (isPhone()) bus.emit('overlay:open', closer);
      placeMenu(m, btn);
      m.querySelector('button').focus();
      setTimeout(() => { if (menu?.outside === outside) document.addEventListener('click', outside); });
    }
    // Words looked for from the top box (ui/find.js).
    const unSearch = bus.on('bibleSearch', ({ uid, q }) => {
      if (uid !== pane.uid) return;
      searchBar.hidden = false;
      searchBar.querySelector('input').value = q;
      runSearch(q, 'all');
    });
    function placeMenu(m, btn) {
      const r = btn.getBoundingClientRect();
      // Below the verse number when there is room, else moved up to stay on the screen, beside the number.
      const under = document.querySelector('.top').getBoundingClientRect().bottom + 4;
      const fits = r.bottom + 4 + m.offsetHeight <= window.innerHeight - 8;
      const top = fits ? r.bottom + 4 : Math.max(under, window.innerHeight - m.offsetHeight - 8);
      const left = fits ? r.left : r.right + 4;
      m.style.top = `${top + window.scrollY}px`;
      m.style.left = `${Math.max(8, Math.min(left + window.scrollX, window.innerWidth - m.offsetWidth - 8))}px`;
    }
    function submenu(m, btn, label, entries) {
      const before = [...m.childNodes];
      const name = m.getAttribute('aria-label');
      const back = el('button', { type: 'button', role: 'menuitem', class: 'back', onclick: (e) => {
        e.stopPropagation();
        m.setAttribute('aria-label', name);
        m.replaceChildren(...before);
        placeMenu(m, btn);
        m.querySelector('button')?.focus();
      } }, tr('← Back'));
      m.setAttribute('aria-label', label);
      m.replaceChildren(back, ...entries.map(([text, fn]) => el('button', { type: 'button', role: 'menuitem', onclick: () => { closeMenu(true); fn(); } }, text)));
      placeMenu(m, btn);
      (back.nextElementSibling || back).focus();
    }
    // The verse menu's row for sermons: one per verse, naming only the collections that have something to show.
    async function sermonRow(collections, at, opener) {
      const count = async (r) => (await Promise.all(mineFirst(collections).map(async (c) => {
        const found = await sermonsOn(c, r).then((ids) => ids.length, () => null); // null: could not be loaded
        return found === 0 ? null : { c, found };
      }))).filter(Boolean);
      let where = at;
      let label = tr('Sermons on this verse');
      let list = await count(where);
      if (!list.length) {
        where = { b: at.b, c: at.c };
        label = tr('Sermons on this chapter');
        list = await count(where);
      }
      if (!list.length) return null;
      const total = list.reduce((sum, x) => sum + (x.found || 0), 0);
      return opener(label, total ? `${label} (${num(total)})` : label, () => list.map(({ c, found }) => [
        found ? `${c.short || c.name} (${num(found)})` : c.short || c.name,
        () => { ctx.open(c.id); bus.emit('sermonsAt', { id: c.id, ...where }); },
      ]));
    }
    function listWords(m, line, btn) {
      m.classList.add('words');
      m.setAttribute('aria-label', tr('Look up a word'));
      m.replaceChildren(...[...line.querySelectorAll(WORDS)].map((w) => el('button', {
        type: 'button', role: 'menuitem', lang: line.getAttribute('lang'), translate: 'no',
        onclick: () => { closeMenu(true); select(w, true, btn); },
      }, w.querySelector('.orig') ? `${w.querySelector('.orig').textContent} ${w.querySelector('.gl').textContent}` : w.textContent)));
      placeMenu(m, btn);
      m.querySelector('button').focus();
    }

    // Look a word up. `keys` is set when the keyboard or a screen reader did it, so focus can follow to Word Study.
    function select(w, keys, from = w) {
      rove(w);
      host.querySelectorAll('.sel').forEach((s) => s.classList.remove('sel'));
      w.classList.add('sel');
      const lid = w.dataset.l;
      bus.emit('word', {
        text: w.dataset.t || w.textContent, ref: w.closest('.verse').dataset.ref, layer: lid,
        lang: item(lid)?.lang, strongs: w.dataset.s ? w.dataset.s.split(' ') : null,
        gloss: w.querySelector('.gl:not(.lex)')?.textContent || null, // the meaning shown for this verse
        at: [...w.closest('.line, .cells').querySelectorAll(WORDS)].indexOf(w), // which word of the verse it is
        ...study.wordDetail(w, item(lid)?.lang),
        keys, from,
      });
    }

    // Where an arrow, Home or End key leads from a word: undefined for other keys, null at either end.
    function neighbor(w, key) {
      const line = w.closest('.line, .cells');
      if (key === 'Home' || key === 'End') {
        const all = line.querySelectorAll(WORDS);
        return all[key === 'Home' ? 0 : all.length - 1];
      }
      if (key === 'ArrowUp' || key === 'ArrowDown') {
        const verses = [...text.querySelectorAll('.verse')];
        const dir = key === 'ArrowUp' ? -1 : 1;
        for (let i = verses.indexOf(w.closest('.verse')) + dir; i >= 0 && i < verses.length; i += dir) {
          const first = verses[i].querySelector(WORDS);
          if (first) return first;
        }
        return null;
      }
      if (key !== 'ArrowLeft' && key !== 'ArrowRight') return undefined;
      const all = [...text.querySelectorAll(WORDS)];
      const forward = (key === 'ArrowRight') !== (line.getAttribute('dir') === 'rtl');
      return all[all.indexOf(w) + (forward ? 1 : -1)] || null;
    }
    host.addEventListener('keydown', (e) => {
      const w = e.target.closest(WORDS);
      if (!w || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      // A cell is a real button; a word is a span and needs Enter and Space itself.
      if ((e.key === 'Enter' || e.key === ' ') && !w.classList.contains('cell')) { e.preventDefault(); select(w, true); return; }
      const next = neighbor(w, e.key);
      if (next === undefined) return;
      e.preventDefault();
      if (next) { rove(next); next.focus(); }
    });

    host.addEventListener('click', (e) => {
      if (selection.tap(e)) return;
      const num = e.target.closest('.num');
      if (num) return verseMenu(num);
      const x = e.target.closest('.xr');
      if (x) {
        const { p } = viewOf(x);
        bus.emit('focusVerse', { b: p.b, c: p.c, v: +x.dataset.n });
        return ctx.open(xrefSet());
      }
      const w = e.target.closest(WORDS);
      if (w) select(w, e.detail === 0); // a click with no pointer comes from the keyboard or a screen reader
    });

    // Drag a library item onto this pane to add it as another layer.
    host.addEventListener('dragover', (e) => { if (e.dataTransfer.types.includes(MIME)) { e.preventDefault(); host.classList.add('dropping'); } });
    host.addEventListener('dragleave', (e) => { if (e.target === host) host.classList.remove('dropping'); });
    host.addEventListener('drop', (e) => {
      host.classList.remove('dropping');
      const id = e.dataTransfer.getData(MIME);
      if (id) { e.preventDefault(); addLayer(id); }
    });

    // ---- search ----------------------------------------------------------------------------------------------
    // The texts on screen for a book: the pane's own, plus the Hebrew or Greek that word-by-word view adds by itself.
    function textsFor(b) {
      const its = cfg.layers.map((id) => item(id)).filter((i) => i && hasBook(i.id, b));
      const o = cfg.mode === 'inter' && !its.some(isOrig) && originalFor(b);
      return o ? [...its, o] : its;
    }

    // Start again with a wider search, from a button in the results.
    function widen(query, scope, whole) {
      searchBar.querySelector('select').value = scope;
      searchBar.querySelector('.tog input').checked = whole;
      cfg.whole = whole;
      ctx.save();
      runSearch(query, scope, true);
    }

    async function runSearch(query, scope, refocus = false) {
      query = query.trim();
      if (!query) return;
      const my = ++searchSeq;
      const p = ctx.passage();
      const sid = parseStrongs(query);
      const whole = !sid && !!cfg.whole;
      const match = matcher(query, whole);
      const testament = bookOf(p.b)?.t;
      const inScope = books().filter((b) => scope === 'all' || (scope === 'book' ? b.id === p.b : b.t === testament));
      const where = scope === 'all' ? tr('the whole Bible') : scope === 'book' ? bookOf(p.b)?.name || p.b : tr(TESTAMENT[testament] || msg('this testament'));
      const what = sid ? sid.id : `“${query.replace(/^["“](.+)["”]$/, '$1')}”`;
      // A Strong's number can be found only in word-tagged texts, and in an original only of its own language.
      const lang = sid && (sid.L === 'H' ? 'he' : 'grc');
      const canFind = (i) => !sid || (hasTokens(i) && (!isOrig(i) || i.lang === lang));
      const scoped = inScope.filter((b) => textsFor(b.id).some(canFind));
      const onScreen = [...new Set(inScope.flatMap((b) => textsFor(b.id)))];
      const searched = [...new Set(scoped.flatMap((b) => textsFor(b.id).filter(canFind)))];
      const names = (its) => its.map((i) => i.short).join(', ');

      const progress = el('p', { class: 'muted' }, tr('Searching…'));
      const summary = el('p', { class: 'summary', role: 'status', tabindex: -1 });
      const notesBox = el('div', {});
      const byBook = el('div', {});
      const list = el('ul', { class: 'hits' });
      const more = el('div', { class: 'row' });
      results.hidden = false;
      results.replaceChildren(
        el('div', { class: 'rhead' }, el('div', {}, progress, summary), el('button', { class: 'btn', type: 'button', onclick: () => { searchSeq++; results.hidden = true; } }, tr('Close results'))),
        notesBox, byBook, list, more);
      if (refocus) summary.focus();
      if (!sid && !match.terms.length) { progress.hidden = true; summary.textContent = tr('Type a word, a "phrase" or a Strong\'s number.'); return; }

      const hits = []; // { r, found: [{ it, v }] }, in Bible order
      const failed = new Set();
      const loose = new Set(); // texts in which whole words could not be told apart
      let only = null; // the one book chosen from the counts
      let shown = 0;
      const chosen = () => (only ? hits.filter((h) => h.r.b === only) : hits);

      function snippet({ it, v }) {
        const s = plain(v);
        const marks = sid ? (isTokens(v) ? tokenRanges(v, (t) => (t[2] || '').split(' ').includes(sid.id)) : []) : match.ranges(s);
        const out = el('span', { class: 'rt', translate: 'no', lang: htmlLang(it), dir: isRtl(it.lang, it.script) ? 'rtl' : 'ltr' });
        let end = 0;
        for (const [a, z] of marks) { out.append(s.slice(end, a), el('mark', {}, s.slice(a, z))); end = z; }
        out.append(s.slice(end));
        return out;
      }
      const natives = Object.fromEntries(await Promise.all(searched.map(async (i) => [i.id, await getNative(i.id)])));
      if (my !== searchSeq) return;
      const both = (f, r) => [study.hitNumber(natives, f.it.id, r), snippet(f)].filter(Boolean);
      const line = ({ r, found }) => el('li', {},
        el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ ...r }) }, study.hitLabel(r)), ' ',
        ...found.flatMap((f) => (searched.length > 1 ? [el('span', { class: 'hit' }, el('span', { class: 'tag' }, f.it.short), ...both(f, r))] : both(f, r))));
      function page(n) {
        const all = chosen();
        const added = all.slice(shown, shown + n).map(line);
        shown += added.length;
        list.append(...added);
        return added;
      }
      function paintMore() {
        const left = chosen().length - shown;
        const next = (n) => () => { const added = page(n); paintMore(); added[0]?.querySelector('button')?.focus(); };
        more.replaceChildren(...(left > 0 ? [
          el('button', { class: 'btn', type: 'button', onclick: next(PAGE) }, tr('Show {0} more', count(Math.min(PAGE, left)))),
          left > PAGE ? el('button', { class: 'btn', type: 'button', onclick: next(left) }, tr('Show all {0}', count(chosen().length))) : null,
        ].filter(Boolean) : []));
      }
      function paintBooks() {
        const per = new Map();
        for (const h of hits) per.set(h.r.b, (per.get(h.r.b) || 0) + 1);
        if (per.size < 2) return;
        const buttons = [];
        const pick = (id, label) => {
          const btn = el('button', { class: 'btn', type: 'button', 'aria-pressed': id === only, onclick: () => {
            only = id;
            buttons.forEach(([k, x]) => x.setAttribute('aria-pressed', String(k === only)));
            shown = 0;
            list.replaceChildren();
            page(PAGE);
            paintMore();
          } }, label);
          buttons.push([id, btn]);
          return btn;
        };
        byBook.replaceChildren(el('details', { class: 'bybook' }, el('summary', {}, trn(per.size, 'Verses by book ({0} books)', 'Verses by book ({0} books)', per.size)),
          el('div', { class: 'bookcounts' }, pick(null, 'All books'), ...[...per].map(([id, n]) => pick(id, `${bookOf(id)?.name || id} ${count(n)}`)))));
      }

      function finish(source) {
        progress.hidden = true;
        const n = hits.length;
        const sought = whole ? tr('{0} (whole words)', what) : what;
        const from = source || (searched.length ? ` ${tr('Searched: {0}.', names(searched))}` : '');
        const result = sid
          ? (n ? trn(n, '{0} verse in {1} uses {2}.', '{0} verses in {1} use {2}.', count(n), where, sought) : tr('No verses in {0} use {1}.', where, sought))
          : (n ? trn(n, '{0} verse in {1} matches {2}.', '{0} verses in {1} match {2}.', count(n), where, sought) : tr('No verses in {0} match {1}.', where, sought));
        summary.textContent = `${result}${from}`;
        const notes = [];
        if (!source && !searched.length) {
          notes.push(sid && onScreen.length
            ? tr('{0} cannot be searched for a Strong\'s number. Use the Word Study pane to find every use.', names(onScreen))
            : tr('The texts in this pane do not include {0}.', where));
        }
        const skipped = sid && !source && searched.length ? onScreen.filter((i) => !searched.includes(i)) : [];
        if (skipped.length) notes.push(tr('Not searched for {0}: {1}.', sid.id, names(skipped)));
        if (failed.size) notes.push(trn(failed.size, '{0} book could not be loaded, so results may be incomplete. Check your connection and search again.', '{0} books could not be loaded, so results may be incomplete. Check your connection and search again.', failed.size));
        if (whole && loose.size) notes.push(tr('Words are not separated in {0}, so parts of words match there.', [...loose].join(', ')));
        if (!n && !sid) {
          for (const [re, name, code] of SCRIPTS) {
            if (re.test(query) && !searched.some((i) => i.lang === code)) notes.push(tr('None of the texts searched is in {0}. Add a {0} text to this pane to search it.', tr(name)));
          }
          if (whole && /\p{sc=Hebrew}/u.test(query)) notes.push(tr('In Hebrew, “and”, “the” and other prefixes are written as part of the word.'));
        }
        const offers = [
          scope !== 'all' ? el('button', { class: 'btn', type: 'button', onclick: () => widen(query, 'all', !!cfg.whole) }, tr('Search the whole Bible')) : null,
          whole ? el('button', { class: 'btn', type: 'button', onclick: () => widen(query, scope, false) }, tr('Match parts of words too')) : null,
        ].filter(Boolean);
        notesBox.replaceChildren(...notes.map((t) => el('p', { class: 'muted' }, t)), offers.length ? el('div', { class: 'row' }, ...offers) : '');
        paintBooks();
        page(Math.max(0, PAGE - shown));
        paintMore();
      }

      // With no tagged text on screen, the original's own index still says where a Strong's number is used.
      if (sid && !searched.length) {
        const refs = await getConcordance(sid.id);
        if (my !== searchSeq) return;
        if (refs) {
          const wanted = new Set(inScope.map((b) => b.id));
          for (const s of refs) {
            const [b, c, v] = s.split('.');
            if (wanted.has(b)) hits.push({ r: { b, c: +c, v: +v }, found: [] });
          }
          return finish(` ${sid.L === 'H' ? tr('From the Hebrew text, as no text in this pane is word-tagged.') : tr('From the Greek text, as no text in this pane is word-tagged.')}`);
        }
      }

      const SIDE_BY_SIDE = 6; // books fetched at once
      for (let i = 0; i < scoped.length; i += SIDE_BY_SIDE) {
        const batch = await Promise.all(scoped.slice(i, i + SIDE_BY_SIDE).map(async (b) => ({
          b: b.id,
          texts: await Promise.all(textsFor(b.id).filter(canFind).map(async (it) => ({ it, book: await getBook(it.id, b.id) }))),
        })));
        if (my !== searchSeq) return;
        for (const { b, texts } of batch) {
          if (texts.some((t) => !t.book)) failed.add(b);
          const have = texts.filter((t) => t.book);
          const chapters = Math.max(0, ...have.map((t) => t.book.c.length));
          for (let c = have.some((t) => t.book.c0) ? -1 : 0; c < chapters; c++) { // -1 is chapter 0 (Sirach's Prologue)
            const verses = Math.max(0, ...have.map((t) => chapterOf(t.book, c + 1)?.length || 0));
            for (let v = 0; v < verses; v++) {
              const found = [];
              for (const { it, book } of have) {
                const verse = chapterOf(book, c + 1)?.[v];
                if (verse == null) continue;
                if (sid) {
                  if (isTokens(verse) && verse.some((t) => (t[2] || '').split(' ').includes(sid.id))) found.push({ it, v: verse });
                } else {
                  const s = plain(verse);
                  if (whole && match.unspaced(s)) loose.add(it.short);
                  if (match.test(s)) found.push({ it, v: verse });
                }
              }
              if (found.length) hits.push({ r: { b, c: c + 1, v: v + 1 }, found });
            }
          }
        }
        progress.textContent = tr('Searching {0}… {1} of {2} books, {3} found', where, Math.min(i + SIDE_BY_SIDE, scoped.length), scoped.length, count(hits.length));
        if (shown < PAGE) page(PAGE - shown);
      }
      finish();
    }

    buildBar();
    markScrolling();
    render();
    return {
      refresh: () => render(),
      follow: () => scroller.follow(ctx.passage()),
      addLayer,
      destroy() { closeMenu(); unSearch(); selection.destroy(); scroller.destroy(); },
    };
  },
};
