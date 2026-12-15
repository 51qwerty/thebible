import { el, iconButton, MIME, norm, copy } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { item, itemsOf, isText, hasBook, getChapter, getBook, getRed, getNative, getXrefs, getGlosses, getConcordance, parseStrongs, originalFor, wordDicts } from '../core/data.js';
import { books, bookOf, fmtRef, step } from '../core/refs.js';
import { store } from '../core/store.js';
import { WORD, MAQAF, isTokens, plain } from '../core/text.js';
import { contextGlosses } from '../core/align.js';
import { htmlLang, isRtl, baseLang } from '../core/lang.js';
import { createScroller } from './scroller.js';

const LAYER_MIME = 'text/x-thebible-layer';
// Interlinear ("word by word") needs an original-language text. Other texts can carry Strong's numbers too
// (WEBBE, BSB, Spanish BES ...): their words are clickable, but they read as ordinary lines.
const isOrig = (it) => it?.type === 'original';
const hasTokens = (it) => !!it && (isOrig(it) || !!it.features?.tagged);
const xrefSet = () => itemsOf('crossrefs')[0]?.id;
const MODES = [['stack', 'Stacked lines'], ['cols', 'Side by side'], ['inter', 'Word by word']];

export default {
  mount(ctx) {
    const { pane, host, bar } = ctx;
    const cfg = (pane.cfg ??= {});
    cfg.layers ??= [ctx.item.id];
    cfg.mode ??= isOrig(ctx.item) ? 'inter' : 'stack';
    cfg.red ??= true;
    cfg.xref ??= false;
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
          title: `${item(id).name}${ids.length > 1 ? ' (drag to reorder)' : ''}`,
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
        ids.length > 1 ? el('button', { class: 'x', type: 'button', 'aria-label': `Remove ${item(id).name}`, onclick: () => removeLayer(id) }, '×') : null)),
        addSelect(),
      );
      const anyTokens = ids.some((id) => isOrig(item(id))) || itemsOf('original').length > 0;
      const anyRed = ids.some((id) => item(id).features?.red);
      opts.replaceChildren(
        el('select', { 'aria-label': 'Layout', onchange: (e) => { cfg.mode = e.target.value; changed(false); } },
          ...MODES.map(([v, l]) => el('option', { value: v, selected: cfg.mode === v, disabled: v === 'inter' && !anyTokens }, l))),
        anyRed ? toggle('Red letters', 'red') : null,
        itemsOf('crossrefs').length ? toggle('Cross references', 'xref') : null,
        toggle('Continuous scrolling', 'scroll'),
        el('button', { class: 'btn', type: 'button', onclick: () => { searchBar.hidden = !searchBar.hidden; if (!searchBar.hidden) searchBar.querySelector('input').focus(); } }, 'Search'),
      );
      if (!searchBar.children.length) {
        searchBar.append(
          el('input', { type: 'search', placeholder: 'Words, "a phrase", or H430 / G26', 'aria-label': 'Search this text' }),
          el('select', { 'aria-label': 'Search scope' },
            el('option', { value: 'book' }, 'This book'), el('option', { value: 'test' }, 'This testament'), el('option', { value: 'all' }, 'Whole Bible')),
          el('button', { class: 'btn', type: 'submit' }, 'Find'),
        );
        searchBar.addEventListener('submit', (e) => { e.preventDefault(); runSearch(searchBar.querySelector('input').value, searchBar.querySelector('select').value); });
      }
    }
    const toggle = (label, key) => el('label', { class: 'tog' }, el('input', { type: 'checkbox', checked: cfg[key], onchange: (e) => { cfg[key] = e.target.checked; changed(false); } }), label);

    function addSelect() {
      const groups = [['bible', 'Bible versions'], ['translation', 'Translations'], ['original', 'Original languages']];
      const sel = el('select', { class: 'addsel', 'aria-label': 'Add a text to this view', onchange: (e) => { addLayer(e.target.value); } },
        el('option', { value: '' }, '+ Add text'),
        ...groups.map(([t, label]) => {
          const list = itemsOf(t).filter((i) => !cfg.layers.includes(i.id));
          return list.length ? el('optgroup', { label }, ...list.map((i) => el('option', { value: i.id }, i.name))) : null;
        }));
      return sel;
    }

    function changed(rebuild = true) {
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
      iconButton('prev', 'Previous chapter', () => go(step(p, -1))),
      el('h2', {}, `${bookOf(p.b)?.name || p.b} ${p.c}`),
      iconButton('next', 'Next chapter', () => go(step(p, 1))));
    const go = (r) => r && ctx.goto(r);

    // Plain words are worth clicking only where a dictionary can answer.
    const clickable = (it) => baseLang(it.lang) === 'en' || wordDicts(it.lang).length > 0;

    // OSHB marks Aramaic in the morphology code (first letter "A", Hebrew is "H"): Dan 2:4b-7:28, Ezra 4:8-6:18, 7:12-26, Jer 10:11, Gen 31:47.
    const aramaic = (t, it) => baseLang(it.lang) === 'he' && /^A/.test(t[3] || '');

    function words(v, r, red) {
      const f = document.createDocumentFragment();
      const isRed = (k) => red === 1 || (Array.isArray(red) && red.some(([a, z]) => k >= a && k < z));
      const mk = (t, k, s = '', arc = false) => el('span', { class: `w${cfg.red && isRed(k) ? ' red' : ''}${arc ? ' arc' : ''}`, dataset: { l: r.id, s }, ...(arc ? { lang: 'arc', title: 'Aramaic' } : {}) }, t);
      if (isTokens(v)) {
        v.forEach((t, k) => f.append(mk(t[0], k, t[2] || '', aramaic(t, r.it)), (t[1] || '') + (t[1] && t[1].endsWith(MAQAF) ? '' : ' ')));
      } else if (!clickable(r.it) && !(red === 1 || Array.isArray(red))) {
        f.append(v); // no word data for this language: plain text, not thousands of clickable spans
      } else {
        let i = 0;
        v.split(WORD).forEach((s, j) => (j % 2 ? f.append(mk(s, i++)) : f.append(s)));
      }
      return f;
    }

    // Attribution stays in view under the text: who made it, under what license, and where it came from.
    function credits(its) {
      const lines = its.map((i) => el('p', {},
        el('strong', {}, i.short), ' · ', i.name, ' · ',
        i.license_url ? el('a', { href: i.license_url, target: '_blank', rel: 'noopener noreferrer' }, i.license || 'license') : (i.license || 'license not recorded'),
        i.source_url ? [' · ', el('a', { href: i.source_url, target: '_blank', rel: 'noopener noreferrer' }, 'source')] : null,
        i.machine_translation ? ' · machine translation' : null,
        i.attribution ? el('span', { class: 'attr' }, ` ${i.attribution}`) : null));
      return el('details', { class: 'credits' },
        el('summary', {}, `Sources and licenses${its.length > 1 ? ` (${its.length})` : ''}`),
        ...lines,
        el('button', { class: 'link', type: 'button', onclick: () => ctx.open('sources') }, 'All sources and licenses'));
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

      const hl = store.highlights();
      const live = rows.filter((r) => r.v.length);
      const missing = rows.filter((r) => !r.v.length && r !== tokenRow);
      const out = [heading(p)];
      if (missing.length) {
        out.push(el('p', { class: 'note' }, `${missing.map((r) => r.it.short).join(', ')} ${missing.length > 1 ? 'do' : 'does'} not include ${bookOf(p.b)?.name || p.b}.`));
      }
      const count = Math.max(0, ...live.map((r) => r.v.length));
      if (!count) out.push(el('p', { class: 'note' }, 'There is nothing to show for this passage in the selected texts.'));

      for (let n = 1; n <= count; n++) {
        if (live.every((r) => r.v[n - 1] == null)) continue; // verse absent from every selected text
        const ref = `${p.b}.${p.c}.${n}`;
        const focus = focused.v && n >= focused.v && n <= (focused.ve || focused.v);
        const row = el('div', { class: `verse${hl[ref] ? ' hl' : ''}${focus ? ' focus' : ''}`, dataset: { ref } });
        row.append(el('button', { class: 'num', type: 'button', 'aria-label': `Verse ${n}, options`, 'aria-pressed': !!hl[ref], dataset: { n } }, n));
        if (xr[ref]?.length) row.append(el('button', { class: 'xr', type: 'button', title: `${xr[ref].length} cross references`, 'aria-label': `Cross references for verse ${n}`, dataset: { n } }, '↗'));
        const lines = el('div', { class: `lines mode-${cfg.mode}`, style: `--cols:${live.length}` });
        for (const r of live) {
          const v = r.v[n - 1];
          const own = nat[r.id][ref]; // this edition numbers the verse differently
          const ownTag = own && v != null ? el('span', { class: 'nat', title: `Numbered ${own} in ${r.it.name}` }, own) : null;
          if (r === tokenRow && isTokens(v)) {
            const eng = live.find((x) => x !== tokenRow && !isOrig(x.it) && baseLang(x.it.lang) === 'en' && x.v[n - 1] != null);
            const cg = contextGlosses(v, gl, plain((eng ? eng.v : english)[n - 1] || ''));
            lines.append(el('div', { class: 'cells', lang: htmlLang(r.it), dir: isRtl(r.it.lang) ? 'rtl' : 'ltr' },
              ownTag,
              ...v.map((t, i) => el('button', { class: 'cell', type: 'button', title: [aramaic(t, r.it) ? 'Aramaic' : '', t[4], t[3]].filter(Boolean).join('  '), dataset: { l: r.id, s: t[2] || '', t: t[0] } },
                el('span', { class: 'orig', ...(aramaic(t, r.it) ? { lang: 'arc' } : {}) }, t[0]),
                el('span', { class: cg[i].ctx ? 'gl' : 'gl lex', title: cg[i].ctx ? 'How this word is rendered in this verse' : 'Dictionary meaning (no matching English word found in this verse)' }, cg[i].g),
                el('span', { class: 'sn' }, t[2] || '')))));
          } else {
            const line = el('p', { class: 'line', lang: htmlLang(r.it), dir: isRtl(r.it.lang) ? 'rtl' : null, title: !isTokens(v) && !clickable(r.it) && v != null ? 'There is no dictionary for this language yet. Word lookups also work in texts with Strong’s numbers.' : null });
            if (live.length > 1) line.append(el('span', { class: 'tag' }, r.it.short));
            if (ownTag) line.append(ownTag);
            if (v == null) line.append(el('span', { class: 'muted' }, '—'));
            else line.append(words(v, r, reds[r.id][ref]));
            lines.append(line);
          }
        }
        row.append(lines);
        out.push(row);
      }
      if (live.length) out.push(credits(live.map((r) => r.it)));
      const section = el('section', { class: 'chapter', 'aria-label': `${bookOf(p.b)?.name || p.b} ${p.c}` }, ...out);
      views.set(section, { p, rows: live });
      return section;
    }

    // ---- scrolling -------------------------------------------------------------------------------------------
    // Books that none of this pane's texts include are passed over while scrolling.
    const covered = (b) => cfg.layers.some((id) => hasBook(id, b));
    const scroller = createScroller({
      host, container: text,
      build: buildChapter,
      step: (p, dir) => step(p, dir, covered),
      enabled: () => cfg.scroll,
      limit: () => (cfg.mode === 'inter' ? 3 : 5),
      onRead: (p) => { closeMenu(); ctx.scrolled(p); },
      errorNode: (retry) => el('p', { class: 'note' }, 'This chapter could not be loaded. ', el('button', { class: 'link', type: 'button', onclick: retry }, 'Try again')),
    });
    const markScrolling = () => host.closest('.pane')?.classList.toggle('continuous', cfg.scroll);
    const render = (keep = false) => scroller.show(ctx.passage(), { keep });

    // ---- interaction -----------------------------------------------------------------------------------------
    const closeMenu = () => document.querySelectorAll('.menu').forEach((m) => m.remove());
    const viewOf = (node) => views.get(node.closest('.chapter'));
    function verseMenu(btn) {
      closeMenu();
      const { p, rows } = viewOf(btn);
      const n = +btn.dataset.n;
      const ref = `${p.b}.${p.c}.${n}`;
      bus.emit('focusVerse', { b: p.b, c: p.c, v: n });
      const m = el('div', { class: 'menu', role: 'menu' });
      const add = (label, fn) => m.append(el('button', { type: 'button', role: 'menuitem', onclick: () => { closeMenu(); fn(); } }, label));
      add(store.highlights()[ref] ? 'Remove highlight' : 'Highlight', () => {
        const on = store.toggleHighlight(ref);
        btn.closest('.verse').classList.toggle('hl', on);
        btn.setAttribute('aria-pressed', on);
      });
      if (xrefSet()) add('Cross references', () => ctx.open(xrefSet()));
      for (const c of itemsOf('commentary')) if (c.books.includes(p.b)) add(`Commentary: ${c.short || c.name}`, () => ctx.open(c.id));
      add('Add a note', () => ctx.open('notes'));
      // The pane's first text that has this verse, not the Hebrew or Greek added automatically for word-by-word view.
      const first = cfg.layers.map((id) => rows.find((r) => r.id === id)).find((r) => r?.v[n - 1] != null) || rows.find((r) => r.v[n - 1] != null);
      if (first) add('Copy verse', () => copy(`“${plain(first.v[n - 1])}” — ${fmtRef({ ...p, v: n, ve: undefined })} (${first.it.short})`));
      add('Copy link', () => copy(ctx.link({ ...p, v: n, ve: undefined })));
      document.body.append(m);
      const r = btn.getBoundingClientRect();
      m.style.top = `${r.bottom + window.scrollY + 4}px`;
      m.style.left = `${Math.min(r.left + window.scrollX, window.innerWidth - m.offsetWidth - 8)}px`;
      setTimeout(() => document.addEventListener('click', closeMenu, { once: true }));
    }

    host.addEventListener('click', (e) => {
      const num = e.target.closest('.num');
      if (num) return verseMenu(num);
      const x = e.target.closest('.xr');
      if (x) {
        const { p } = viewOf(x);
        bus.emit('focusVerse', { b: p.b, c: p.c, v: +x.dataset.n });
        return ctx.open(xrefSet());
      }
      const w = e.target.closest('.w, .cell');
      if (!w) return;
      host.querySelectorAll('.sel').forEach((s) => s.classList.remove('sel'));
      w.classList.add('sel');
      const lid = w.dataset.l;
      bus.emit('word', {
        text: w.dataset.t || w.textContent, ref: w.closest('.verse').dataset.ref, layer: lid,
        lang: item(lid)?.lang, strongs: w.dataset.s ? w.dataset.s.split(' ') : null,
        gloss: w.querySelector('.gl:not(.lex)')?.textContent || null, // the meaning shown for this verse
      });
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
    async function runSearch(query, scope) {
      query = query.trim();
      if (!query) return;
      const my = ++searchSeq;
      const it = item(cfg.layers[0]);
      const p = ctx.passage();
      const sid = parseStrongs(query);
      const phrase = /^"(.+)"$/.exec(query);
      const terms = (phrase ? [phrase[1]] : query.split(/\s+/)).map(norm);
      const test = sid && hasTokens(it)
        ? (v) => isTokens(v) && v.some((t) => (t[2] || '').split(' ').includes(sid.id))
        : (v) => { const s = norm(plain(v)); return terms.every((t) => s.includes(t)); };
      const testament = bookOf(p.b)?.t;
      const scoped = books().filter((b) => it.books.includes(b.id) && (scope === 'all' || (scope === 'book' ? b.id === p.b : b.t === testament)));
      const status = el('p', { class: 'muted' }, 'Searching…');
      const list = el('ul', { class: 'hits' });
      results.hidden = false;
      results.replaceChildren(el('div', { class: 'rhead' }, status, el('button', { class: 'btn', type: 'button', onclick: () => { searchSeq++; results.hidden = true; } }, 'Close results')), list);
      let found = 0;
      for (let i = 0; i < scoped.length && found < 300; i++) {
        const b = await getBook(it.id, scoped[i].id);
        if (my !== searchSeq) return;
        status.textContent = `Searching ${it.short}… ${i + 1} of ${scoped.length} books, ${found} found`;
        (b?.c || []).forEach((ch, ci) => ch.forEach((v, vi) => {
          if (v == null || found >= 300 || !test(v)) return;
          found++;
          const r = { b: scoped[i].id, c: ci + 1, v: vi + 1 };
          const snippet = el('span', { class: 'rt' });
          plain(v).split(WORD).forEach((s, j) => (j % 2 && terms.some((t) => norm(s).includes(t)) ? snippet.append(el('mark', {}, s)) : snippet.append(s)));
          list.append(el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(r) }, fmtRef(r)), ' ', snippet));
        }));
      }
      const note = sid && !hasTokens(it) ? ' This text is not word-tagged, so use the Word Study pane to find every use of a Strong\'s number.' : '';
      status.textContent = found ? `${found}${found >= 300 ? '+' : ''} verses found in ${it.short}.` : `No matches in ${it.short}.${note}`;
      if (sid && !hasTokens(it) && !found) {
        const refs = await getConcordance(sid.id);
        if (refs && my === searchSeq) {
          status.textContent = `${refs.length} verses use ${sid.id} (from the original-language text).`;
          refs.slice(0, 300).forEach((s) => {
            const [b, c, v] = s.split('.');
            const r = { b, c: +c, v: +v };
            list.append(el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(r) }, fmtRef(r))));
          });
        }
      }
    }

    buildBar();
    markScrolling();
    render();
    return {
      refresh: () => render(),
      follow: () => scroller.follow(ctx.passage()),
      addLayer,
      destroy() { closeMenu(); scroller.destroy(); },
    };
  },
};
