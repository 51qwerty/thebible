import { el, copy, toast, norm } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { item, itemsOf, isText, getChapter } from '../core/data.js';
import { books, fmtRef } from '../core/refs.js';
import { store } from '../core/store.js';
import { load } from '../core/state.js';
import { plain } from '../core/text.js';

const chapterOf = (r) => `${r.b}.${r.c}`;
const refOf = (key) => {
  const [b, c, v] = key.split('.');
  return { b, c: +c, v: v ? +v : null };
};
const label = (key) => fmtRef(refOf(key));
function byPlace(a, b) {
  const x = refOf(a);
  const y = refOf(b);
  const order = (r) => { const i = books().findIndex((k) => k.id === r.b); return i < 0 ? 999 : i; };
  return order(x) - order(y) || x.c - y.c || (x.v || 0) - (y.v || 0);
}

// The texts showing in the open Bible panes (collapsed panes only if there is nothing else).
function textsOnScreen() {
  const panes = load().panes;
  const layers = (list) => [...new Set(list.flatMap((p) => p.cfg?.layers || [p.item]).filter((id) => isText(item(id))))];
  let ids = layers(panes.filter((p) => !p.min));
  if (!ids.length) ids = layers(panes);
  const first = itemsOf('bible')[0] || itemsOf('translation')[0];
  return ids.length || !first ? ids : [first.id];
}

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    let view = 'chapter';
    let query = '';
    let message = null; // the outcome of an import or erase, shown until the next one
    let listSeq = 0;
    // A verse chosen from a Bible pane. It may be in another chapter than the shared passage (the next chapter while
    // scrolling, or an unlinked pane); it stays in view until the shared passage moves on.
    let focus = null;
    let at = '';
    const setFocus = (r) => { focus = r; at = chapterOf(ctx.passage()); };
    const seen = bus.last('focusVerse');
    if (seen && chapterOf(seen) === chapterOf(ctx.passage())) setFocus(seen);
    let textId = null; // the translation picked here, or the one the last note was asked from
    let range = { key: '', from: '', to: '' };

    const out = el('div', { class: 'ws' });
    const picker = el('input', { type: 'file', accept: 'application/json,.json', hidden: true, onchange: importFile });
    host.append(out, picker);

    // ---- saving: typed text is stored shortly after typing stops, and at once before anything that could lose it ------
    const waiting = new Map(); // note key -> { timer, box }
    function commit(key) {
      const w = waiting.get(key);
      if (!w) return;
      clearTimeout(w.timer);
      waiting.delete(key);
      store.setNote(key, w.box.value.trim());
    }
    const flush = () => [...waiting.keys()].forEach(commit);
    const discard = () => { waiting.forEach((w) => clearTimeout(w.timer)); waiting.clear(); };
    window.addEventListener('pagehide', flush);

    function area(key, caption) {
      const id = `note-${ctx.pane.uid}-${key}`;
      const box = el('textarea', { id, rows: key.split('.').length > 2 ? 4 : 8, dataset: { key } }, store.note(key));
      box.addEventListener('input', () => {
        clearTimeout(waiting.get(key)?.timer);
        waiting.set(key, { box, timer: setTimeout(() => commit(key), 300) });
      });
      box.addEventListener('change', () => commit(key));
      return el('div', {}, el('label', { class: 'muted', for: id }, caption), box);
    }

    // ---- copying -----------------------------------------------------------------------------------------------
    const chosenText = (ids) => (ids.includes(textId) ? textId : ids[0]);
    // { from, to } as verse numbers, or null for the whole chapter.
    function verses() {
      const a = parseInt(range.from, 10) || 0;
      const z = parseInt(range.to, 10) || 0;
      if (!a && !z) return null;
      if (!a) return { from: 1, to: z };
      if (!z) return { from: a, to: a };
      return { from: Math.min(a, z), to: Math.max(a, z) };
    }
    const passageName = (p, r) => fmtRef({ b: p.b, c: p.c, v: r?.from, ve: r && r.to > r.from ? r.to : undefined });

    async function markdown(p) {
      const r = verses();
      const id = chosenText(textsOnScreen());
      const it = id && item(id);
      const rows = it ? await getChapter(id, p.b, p.c) : [];
      const hl = store.highlights();
      const lines = [`# ${passageName(p, r)}`, ''];
      const chapterNote = store.note(chapterOf(p));
      if (chapterNote) lines.push(chapterNote, '');
      let count = 0;
      rows.forEach((v, i) => {
        const n = i + 1;
        if (v == null || (r && (n < r.from || n > r.to))) return;
        count++;
        const ref = `${p.b}.${p.c}.${n}`;
        lines.push(`${hl[ref] ? '==' : ''}**${n}** ${plain(v)}${hl[ref] ? '==' : ''}`);
        const note = store.note(ref);
        if (note) lines.push('', `> ${note.replace(/\n/g, '\n> ')}`, '');
      });
      if (!count) return null;
      return `${lines.join('\n')}\n\n(${it.name})`;
    }
    async function copyPassage(p) {
      flush();
      let md = null;
      try { md = await markdown(p); } catch { toast('The text could not be loaded'); return; }
      if (md == null) toast('The chosen translation has no text for those verses');
      else copy(md, 'Copied passage and notes as Markdown');
    }

    // Rebuilt when it is about to be used, as the Bible panes may have changed their texts since.
    const textSelect = el('select', { 'aria-label': 'Translation to copy', onchange: (e) => { textId = e.target.value; } });
    function fillTexts() {
      const ids = textsOnScreen();
      if (textSelect.dataset.ids !== ids.join()) {
        textSelect.dataset.ids = ids.join();
        textSelect.replaceChildren(...ids.map((id) => el('option', { value: id }, item(id).short || item(id).name)));
      }
      textSelect.value = chosenText(ids) || '';
    }
    host.addEventListener('pointerdown', fillTexts);
    host.addEventListener('focusin', fillTexts);

    function copyRow(p) {
      const button = el('button', { class: 'btn', type: 'button', onclick: () => copyPassage(p) });
      const name = () => button.replaceChildren(`Copy ${passageName(p, verses())} and notes (Markdown)`);
      const number = (key, aria) => el('input', { class: 'vnum', type: 'number', min: 1, inputmode: 'numeric', 'aria-label': aria, value: range[key] || null,
        oninput: (e) => { range[key] = e.target.value; name(); } });
      name();
      fillTexts();
      return el('div', {},
        el('div', { class: 'row' }, el('span', {}, 'Verses'), number('from', 'First verse to copy'), el('span', {}, 'to'), number('to', 'Last verse to copy'), textSelect),
        el('p', { class: 'muted' }, 'Leave the verse boxes empty to copy the whole chapter.'),
        el('div', { class: 'row' }, button));
    }

    // ---- this chapter ------------------------------------------------------------------------------------------
    function shown() {
      const p = ctx.passage();
      const here = chapterOf(p);
      if (focus && here !== at) {
        if (here === chapterOf(focus)) at = here; else focus = null;
      }
      return focus || p;
    }

    function chapterView() {
      const cur = ctx.passage();
      const s = shown();
      const p = { b: s.b, c: s.c };
      const chKey = chapterOf(p);
      const here = chKey === chapterOf(cur);
      const v = focus ? focus.v : cur.v;
      // Prefill the copy range from a verse or range chosen in the reference.
      const cv = here ? cur.v : null;
      const key = `${chKey}:${cv}:${cur.ve}`;
      if (range.key !== key) {
        const to = cv && cur.ve ? (cur.ve >= cv ? cur.ve : 999) : null; // a range running into the next chapter: to the end
        range = { key, from: cv ? String(cv) : '', to: to ? String(to) : '' };
      }
      const hls = Object.keys(store.highlights()).filter((k) => k.startsWith(`${chKey}.`)).map((k) => +k.split('.')[2]).sort((a, b) => a - b);
      return [
        el('h2', {}, fmtRef(p)),
        v ? area(`${chKey}.${v}`, `Notes for verse ${v}`) : el('p', { class: 'muted' }, 'Choose a verse number and “Add a note” for a verse-level note.'),
        area(chKey, 'Notes for this chapter'),
        el('p', {}, el('strong', {}, 'Highlighted verses: '), hls.length ? hls.join(', ') : 'none yet'),
        copyRow(p),
      ];
    }

    // ---- everything -------------------------------------------------------------------------------------------
    function goTo(key) {
      focus = null;
      if (!ctx.pane.linked) view = 'chapter'; // an unlinked pane moves only itself
      ctx.goto(refOf(key));
    }

    function listView() {
      const my = ++listSeq;
      const notes = store.notes();
      const hl = store.highlights();
      const keys = [...new Set([...Object.keys(notes), ...Object.keys(hl)])].sort(byPlace);
      const id = chosenText(textsOnScreen());
      const status = el('p', { class: 'muted', role: 'status' });
      const rows = keys.map((key) => {
        const r = refOf(key);
        const note = typeof notes[key] === 'string' ? notes[key] : '';
        const quote = el('span', { class: 'rt' });
        const kind = [note ? (r.v ? 'note' : 'chapter note') : null, hl[key] ? 'highlight' : null].filter(Boolean).join(', ');
        const li = el('li', {},
          el('button', { class: 'link', type: 'button', onclick: () => goTo(key) }, label(key)),
          el('span', { class: 'muted' }, ` · ${kind} `), quote,
          note ? el('p', { class: 'ntext' }, note) : null);
        const row = { li, hay: norm(`${label(key)} ${key} ${note}`) };
        if (r.v && id) {
          getChapter(id, r.b, r.c).then((ch) => {
            if (my !== listSeq || ch[r.v - 1] == null) return;
            const text = plain(ch[r.v - 1]);
            quote.replaceChildren(text);
            row.hay += ` ${norm(text)}`;
            sift();
          }).catch(() => {});
        }
        return row;
      });
      function sift() {
        const terms = norm(query).split(/\s+/).filter(Boolean);
        let n = 0;
        for (const row of rows) {
          row.li.hidden = !terms.every((t) => row.hay.includes(t));
          if (!row.li.hidden) n++;
        }
        status.textContent = !rows.length ? 'You have no notes or highlights yet.' : terms.length ? `${n} of ${rows.length} shown` : `${rows.length} ${rows.length > 1 ? 'places' : 'place'}`;
      }
      sift();
      return [
        el('h2', {}, 'My notes'),
        el('input', { type: 'search', class: 'nsearch', placeholder: 'Search notes and highlights', 'aria-label': 'Search notes and highlights', value: query || null,
          oninput: (e) => { query = e.target.value; sift(); } }),
        status,
        el('ul', { class: 'mynotes' }, ...rows.map((row) => row.li)),
      ];
    }

    // ---- export, import, erase ----------------------------------------------------------------------------------
    function exportAll() {
      flush();
      const a = el('a', { href: URL.createObjectURL(new Blob([store.export()], { type: 'application/json' })), download: 'thebible-notes.json' });
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }
    async function importFile(e) {
      const file = e.target.files[0];
      e.target.value = '';
      if (!file) return;
      try {
        const text = await file.text();
        flush();
        const r = store.import(text);
        const n = (x, one) => `${x} ${one}${x === 1 ? '' : 's'}`;
        message = [`Imported ${n(r.added, 'new note')} and ${n(r.highlights, 'new highlight')}.`,
          r.same ? `${n(r.same, 'note')} already here.` : '',
          r.combined.length ? `${n(r.combined.length, 'note')} differed from yours, so both versions were kept together: ${r.combined.map(label).join(', ')}.` : '',
          r.skipped ? `Left out as unreadable: ${r.skipped}.` : '',
          r.saved ? '' : 'This browser could not save them: they will be lost when the page is closed.'].filter(Boolean).join(' ');
      } catch (err) { message = `Import failed: ${err.message}`; }
      draw();
    }
    function eraseAll() {
      flush();
      const notes = Object.keys(store.notes()).length;
      const hls = Object.keys(store.highlights()).length;
      const ok = window.confirm(`Erase all your notes and highlights from this browser?\n\nThis removes ${notes} note${notes === 1 ? '' : 's'} and ${hls} highlight${hls === 1 ? '' : 's'}, in every book. It cannot be undone. To keep a copy, cancel and choose “Export all” first.\n\nFiles you have exported and text you have copied are not affected.`);
      if (!ok) return;
      discard();
      message = store.erase() ? 'Your notes and highlights have been erased from this browser.' : 'This browser would not erase the notes. Clear this site’s data in the browser settings.';
      query = '';
      draw();
    }

    // ---- drawing -----------------------------------------------------------------------------------------------
    function draw() {
      flush(); // a new box must show what was just typed in the old one
      const top = host.scrollTop;
      listSeq++;
      const tab = (name, text) => el('button', { class: 'btn', type: 'button', 'aria-pressed': view === name,
        onclick: () => { view = name; message = null; draw(); out.querySelector(`[data-view="${name}"]`)?.focus(); }, dataset: { view: name } }, text);
      out.replaceChildren(
        el('div', { class: 'row ntabs' }, tab('chapter', 'This chapter'), tab('all', 'My notes')),
        ...(view === 'all' ? listView() : chapterView()),
        el('div', { class: 'row' },
          el('button', { class: 'btn', type: 'button', onclick: exportAll }, 'Export all'),
          el('button', { class: 'btn', type: 'button', onclick: () => picker.click() }, 'Import'),
          el('button', { class: 'btn danger', type: 'button', onclick: eraseAll }, 'Erase my notes')),
        message ? el('p', { class: 'note', role: 'status' }, message) : '',
        el('p', { class: 'muted' }, 'Notes and highlights are stored only in this browser. Export them to keep a copy or use them on another device.'),
      );
      host.scrollTop = top;
    }
    // Something else changed what should show. A box that is being typed in is not replaced until it loses focus.
    let deferred = null;
    function redraw() {
      const box = document.activeElement;
      if (box?.tagName !== 'TEXTAREA' || !out.contains(box)) return draw();
      if (box === deferred) return;
      deferred = box;
      // Later, not during the blur itself: a redraw removes the box, which would blur it again.
      box.addEventListener('blur', () => setTimeout(() => { if (out.contains(box)) draw(); }), { once: true });
    }
    // The list of everything does not depend on the passage, and must not be rebuilt while it is being read.
    const moved = () => { if (view === 'chapter') redraw(); };

    bar.append(el('p', { class: 'muted' }, 'Your notes follow the passage you are reading.'));
    draw();
    const onStorage = () => redraw(); // changed in another tab
    window.addEventListener('storage', onStorage);
    const off = [
      bus.on('focusVerse', (r) => {
        if (chapterOf(r) !== chapterOf(shown())) return; // only "Add a note" moves the pane to another chapter
        setFocus(r);
        moved();
      }),
      bus.on('noteAt', (r) => {
        setFocus({ b: r.b, c: r.c, v: r.v });
        if (r.layer) textId = r.layer;
        view = 'chapter';
        draw();
        const key = `${chapterOf(r)}.${r.v}`;
        [...out.querySelectorAll('textarea')].find((t) => t.dataset.key === key)?.focus({ preventScroll: true });
        host.scrollTop = 0;
      }),
      bus.on('highlights', redraw),
    ];
    return {
      refresh: moved,
      follow: moved,
      destroy() {
        flush();
        off.forEach((un) => un());
        window.removeEventListener('pagehide', flush);
        window.removeEventListener('storage', onStorage);
      },
    };
  },
};
