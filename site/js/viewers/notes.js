import { el, copy, toast, norm } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { item, itemsOf, isText, getChapter } from '../core/data.js';
import { books, fmtRef } from '../core/refs.js';
import { store, download, today } from '../core/store.js';
import { canEncrypt, encrypt, decrypt, isEncrypted } from './crypt.js';
import { load } from '../core/state.js';
import { plain } from '../core/text.js';
import { htmlLang } from '../core/lang.js';
import { defaultText } from '../ui/versions.js';
import { asText, asDocx } from '../core/notesexport.js';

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
  const first = defaultText(itemsOf('bible', 'translation'));
  return ids.length || !first ? ids : [first.id];
}

const WARNING = 'Notes are saved only in this browser. Clearing its history, cookies or site data (or closing a private window) deletes them, and they cannot be recovered: export a copy to keep. They are not encrypted, so anyone using this browser can read them; do not record names or anything else that identifies a person.';
const PASSCODE_MIN = 8;

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const places = ctx.item.id === 'places'; // the same pane, opened on the list
    let view = places ? 'all' : 'chapter';
    let query = '';
    let kindShown = 'any';
    let ask = null; // 'backup' or { file }: a passcode form that is open
    const revealed = new Set(); // private notes shown in this pane since it was opened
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
      const secret = store.isPrivate(key);
      if (secret && store.note(key) && !revealed.has(key)) {
        return el('div', { class: 'private-note' }, el('p', { class: 'muted' }, `${caption}: private, hidden.`),
          el('button', { class: 'btn', type: 'button', onclick: () => { revealed.add(key); draw(); [...out.querySelectorAll('textarea')].find((t) => t.dataset.key === key)?.focus(); } }, 'Show private note'));
      }
      const box = el('textarea', { id, rows: key.split('.').length > 2 ? 4 : 8, dataset: { key } }, store.note(key));
      box.addEventListener('input', () => {
        clearTimeout(waiting.get(key)?.timer);
        waiting.set(key, { box, timer: setTimeout(() => commit(key), 300) });
      });
      box.addEventListener('change', () => commit(key));
      const wrap = el('div', { class: secret ? 'private-note' : null }, el('label', { class: 'muted', for: id }, caption), box);
      const flag = el('input', { type: 'checkbox', checked: secret, onchange: (e) => {
        revealed.add(key); // it stays in view while it is being worked on
        store.setPrivate(key, e.target.checked); // before the text, so that it is never stored as a public note
        commit(key);
        wrap.className = e.target.checked ? 'private-note' : '';
      } });
      wrap.append(el('label', { class: 'tog' }, flag, 'Private: leave out of Export and Copy'));
      return wrap;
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
      const chapterNote = store.publicNote(chapterOf(p));
      if (chapterNote) lines.push(chapterNote, '');
      let count = 0;
      rows.forEach((v, i) => {
        const n = i + 1;
        if (v == null || (r && (n < r.from || n > r.to))) return;
        count++;
        const ref = `${p.b}.${p.c}.${n}`;
        lines.push(`${hl[ref] ? '==' : ''}**${n}** ${plain(v)}${hl[ref] ? '==' : ''}`);
        const note = store.publicNote(ref);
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
        el('p', { class: 'note privacy' }, WARNING),
        v ? area(`${chKey}.${v}`, `Notes for verse ${v}`) : el('p', { class: 'muted' }, 'Choose a verse number and “Add a note” for a verse-level note.'),
        area(chKey, 'Notes for this chapter'),
        el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', 'aria-pressed': !!store.bookmarks()[chKey],
          onclick: () => { store.toggleBookmark(chKey); } }, store.bookmarks()[chKey] ? 'Remove chapter bookmark' : 'Bookmark this chapter')),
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
      const marks = store.bookmarks();
      const keys = [...new Set([...Object.keys(marks), ...Object.keys(notes), ...Object.keys(hl)])].sort(byPlace);
      const id = chosenText(textsOnScreen());
      const textLang = id && htmlLang(item(id)); // of the verses quoted below
      const status = el('p', { class: 'muted', role: 'status' });
      const rows = keys.map((key) => {
        const r = refOf(key);
        const note = typeof notes[key] === 'string' ? notes[key] : '';
        const hidden = !!note && store.isPrivate(key) && !revealed.has(key);
        const quote = el('span', { class: 'rt', lang: textLang, translate: 'no' });
        const kinds = [marks[key] ? 'bookmark' : null, note ? 'note' : null, hl[key] ? 'highlight' : null].filter(Boolean);
        const named = kinds.map((k) => (k === 'note' && !r.v ? 'chapter note' : k)).join(', ');
        const li = el('li', {},
          el('button', { class: 'link', type: 'button', onclick: () => goTo(key) }, label(key)),
          el('span', { class: 'muted' }, ` · ${named} `), quote,
          marks[key] ? el('button', { class: 'link unmark', type: 'button', 'aria-label': `Remove the bookmark on ${label(key)}`,
            onclick: () => { store.toggleBookmark(key); } }, 'Remove bookmark') : null,
          hidden ? el('p', { class: 'muted private-note' }, 'Private note, hidden. ',
            el('button', { class: 'link', type: 'button', onclick: () => { revealed.add(key); draw(); } }, 'Show'))
            : note ? el('p', { class: `ntext${store.isPrivate(key) ? ' private-note' : ''}` }, note) : null);
        const row = { li, kinds, hay: norm(`${label(key)} ${key} ${hidden ? '' : note}`) };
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
      // Tags are #words typed in a note; private notes contribute none.
      const tagsOf = (s) => [...new Set((s.match(/(?:^|\s)#([\p{L}\p{N}_-]+)/gu) || []).map((x) => x.trim().slice(1).toLowerCase()))];
      const tagList = [...new Set(keys.filter((k) => typeof notes[k] === 'string' && !store.isPrivate(k)).flatMap((k) => tagsOf(notes[k])))].sort();
      let tagShown = '';
      rows.forEach((row, i) => { row.tags = store.isPrivate(keys[i]) ? [] : tagsOf(notes[keys[i]] || ''); });
      shownKeys = () => keys.filter((k, i) => !rows[i].li.hidden);
      function sift() {
        const terms = norm(query).split(/\s+/).filter(Boolean);
        let n = 0;
        for (const row of rows) {
          row.li.hidden = !(kindShown === 'any' || row.kinds.includes(kindShown)) || (tagShown && !row.tags.includes(tagShown)) || !terms.every((t) => row.hay.includes(t));
          if (!row.li.hidden) n++;
        }
        status.textContent = !rows.length ? 'You have no bookmarks, notes or highlights yet. Tap a verse number to add one.'
          : terms.length || kindShown !== 'any' || tagShown ? `${n} of ${rows.length} shown` : `${rows.length} ${rows.length > 1 ? 'places' : 'place'}`;
      }
      sift();
      return [
        el('h2', {}, 'My places'),
        el('input', { type: 'search', class: 'nsearch', placeholder: 'Search your places', 'aria-label': 'Search bookmarks, notes and highlights', value: query || null,
          oninput: (e) => { query = e.target.value; sift(); } }),
        el('select', { 'aria-label': 'Which places to show', onchange: (e) => { kindShown = e.target.value; sift(); } },
          ...[['any', 'Everything'], ['bookmark', 'Bookmarks'], ['note', 'Notes'], ['highlight', 'Highlights']].map(([v, l]) => el('option', { value: v, selected: kindShown === v }, l))),
        tagList.length ? el('select', { 'aria-label': 'Show notes with a tag', onchange: (e) => { tagShown = e.target.value; sift(); } },
          el('option', { value: '' }, 'All tags'), ...tagList.map((x) => el('option', { value: x }, `#${x}`))) : null,
        status,
        el('ul', { class: 'mynotes' }, ...rows.map((row) => row.li)),
      ];
    }

    // ---- notes as a document ------------------------------------------------------------------------------------
    // Private notes are never included. In "My places" the search and filters narrow what is written.
    let shownKeys = () => [];
    function exportNotes(kind) {
      flush();
      const notes = store.notes();
      const keys = view === 'all' ? shownKeys() : Object.keys(notes).sort(byPlace);
      const list = keys.filter((k) => notes[k] && !store.isPrivate(k)).map((k) => ({ ref: label(k), text: notes[k] }));
      if (!list.length) { toast('There are no notes to export. Private notes are left out.'); return; }
      const date = today();
      const name = `thebible-notes-${date}`;
      if (kind === 'txt') download(`${name}.txt`, asText(list, date), 'text/plain;charset=utf-8');
      else if (kind === 'docx') download(`${name}.docx`, asDocx(list, date), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
      else if (kind === 'md') download(`${name}.md`, `# Notes\n\n${list.map((n) => `## ${n.ref}\n\n${n.text}\n`).join('\n')}`, 'text/markdown');
      else printNotes(list, date);
      if (kind !== 'pdf') toast(`${list.length} note${list.length === 1 ? '' : 's'} exported, private notes left out`);
    }
    // The browser's print window makes the PDF ("Save as PDF"): it has the fonts for Hebrew and Greek.
    function printNotes(list, date) {
      const page = el('div', { class: 'notes-print' }, el('h1', {}, `My notes (${date})`),
        ...list.flatMap((n) => [el('h2', {}, n.ref), el('p', { dir: 'auto' }, n.text)]));
      const clean = () => { page.remove(); document.body.classList.remove('printing-notes'); };
      document.querySelector('.notes-print')?.remove();
      document.body.append(page);
      document.body.classList.add('printing-notes');
      window.print();
      // Not on "afterprint", which some phones fire while the preview is still being made.
      setTimeout(() => ['pointerdown', 'keydown'].forEach((t) => window.addEventListener(t, clean, { once: true, capture: true })), 0);
    }
    const exportRow = () => el('div', { class: 'row' }, el('span', {}, view === 'all' ? 'Export the notes shown:' : 'Export all notes:'),
      ...[['txt', 'Text'], ['docx', 'Word'], ['pdf', 'PDF (print)'], ['md', 'Markdown']].map(([k, l]) =>
        el('button', { class: 'btn', type: 'button', onclick: () => exportNotes(k) }, l)));

    // ---- export, import, erase ----------------------------------------------------------------------------------
    const n = (x, one) => `${x} ${one}${x === 1 ? '' : 's'}`;
    function exportAll() {
      flush();
      store.exportFile();
      const left = store.privateCount();
      message = `Exported.${left ? ` ${n(left, 'private note')} left out: ${left === 1 ? 'it is' : 'they are'} only in this browser unless you use “Back up with private notes”.` : ''}`;
      draw();
    }
    async function makeBackup(pass, again) {
      if (pass.length < PASSCODE_MIN) { message = `Use a passcode of at least ${PASSCODE_MIN} characters.`; return draw(); }
      if (pass !== again) { message = 'The two passcodes are not the same.'; return draw(); }
      flush();
      try {
        const plainText = store.export({ all: true });
        const file = await encrypt(plainText, pass);
        if ((await decrypt(file, pass)) !== plainText) throw new Error('the backup did not read back');
        download(`thebible-backup-private-${today()}.json`, file, 'application/json');
        store.markExported({ all: true });
        ask = null;
        message = 'Backup made, private notes included. Keep the passcode safe: without it the file cannot be opened. Your notes here are unchanged.';
      } catch (err) { message = `The backup could not be made: ${err.message}`; }
      draw();
    }
    function finishImport(text) {
      try {
        flush();
        const r = store.import(text);
        message = [`Imported ${n(r.added, 'new note')} and ${n(r.highlights, 'new highlight')}.`,
          r.bookmarks || r.handouts ? `Also ${n(r.bookmarks, 'bookmark')} and ${n(r.handouts, 'handout')}.` : '',
          r.same ? `${n(r.same, 'note')} already here.` : '',
          r.combined.length ? `${n(r.combined.length, 'note')} differed from yours, so both versions were kept together: ${r.combined.map(label).join(', ')}.` : '',
          r.skipped ? `Left out as unreadable: ${r.skipped}.` : '',
          r.saved ? '' : 'This browser could not save them: they will be lost when the page is closed.'].filter(Boolean).join(' ');
      } catch (err) { message = `Import failed: ${err.message}`; }
      draw();
    }
    async function importFile(e) {
      const file = e.target.files[0];
      e.target.value = '';
      if (!file) return;
      let text;
      try { text = await file.text(); } catch (err) { message = `Import failed: ${err.message}`; return draw(); }
      if (!isEncrypted(text)) return finishImport(text);
      ask = { file: text };
      message = null;
      draw();
      out.querySelector('input[type="password"]')?.focus();
    }
    async function openBackup(pass) {
      try {
        const text = await decrypt(ask.file, pass);
        ask = null;
        finishImport(text);
      } catch (err) { message = `Import failed: ${err.message}`; draw(); }
    }
    function passcodeForm() {
      const making = ask === 'backup';
      const field = (label2, auto) => el('input', { type: 'password', autocomplete: auto, 'aria-label': label2, placeholder: label2 });
      const one = field('Passcode', making ? 'new-password' : 'current-password');
      const two = making ? field('Passcode again', 'new-password') : null;
      return el('form', { class: 'passform', onsubmit: (e) => { e.preventDefault(); if (making) makeBackup(one.value, two.value); else openBackup(one.value); } },
        el('p', { class: 'muted' }, making
          ? `Makes one file holding everything, private notes included, encrypted with a passcode of at least ${PASSCODE_MIN} characters. A forgotten passcode cannot be recovered.`
          : 'This backup is protected. Enter its passcode to import it.'),
        el('div', { class: 'row' }, one, two,
          el('button', { class: 'btn', type: 'submit' }, making ? 'Make backup' : 'Open'),
          el('button', { class: 'btn', type: 'button', onclick: () => { ask = null; message = null; draw(); } }, 'Cancel')));
    }
    function eraseAll() {
      flush();
      const notes = Object.keys(store.notes()).length;
      const hls = Object.keys(store.highlights()).length;
      const ok = window.confirm(`Erase all your notes and highlights from this browser?\n\nThis removes ${n(notes, 'note')} (private ones too) and ${n(hls, 'highlight')}, in every book, with your bookmarks, reading-plan progress and handouts. It cannot be undone. To keep a copy, cancel and export first.\n\nFiles you have exported and text you have copied are not affected.`);
      if (!ok) return;
      discard();
      revealed.clear();
      message = store.erase() ? 'Your notes and highlights have been erased from this browser.' : 'This browser would not erase the notes. Clear this site’s data in the browser settings.';
      query = '';
      draw();
    }

    // ---- drawing -----------------------------------------------------------------------------------------------
    function draw() {
      flush(); // a new box must show what was just typed in the old one
      const top = host.scrollTop;
      listSeq++;
      const last = store.lastExport();
      const tab = (name, text) => el('button', { class: 'btn', type: 'button', 'aria-pressed': view === name,
        onclick: () => { view = name; message = null; draw(); out.querySelector(`[data-view="${name}"]`)?.focus(); }, dataset: { view: name } }, text);
      out.replaceChildren(
        el('div', { class: 'row ntabs' }, tab('chapter', 'This chapter'), tab('all', 'My places')),
        ...(view === 'all' ? listView() : chapterView()),
        exportRow(),
        el('div', { class: 'row' },
          el('button', { class: 'btn', type: 'button', onclick: exportAll }, 'Save a backup file'),
          canEncrypt() ? el('button', { class: 'btn', type: 'button', onclick: () => { ask = 'backup'; message = null; draw(); out.querySelector('input[type="password"]')?.focus(); } }, 'Back up with private notes') : null,
          el('button', { class: 'btn', type: 'button', onclick: () => picker.click() }, 'Import'),
          el('button', { class: 'btn danger', type: 'button', onclick: eraseAll }, 'Erase my notes')),
        ask ? passcodeForm() : '',
        message ? el('p', { class: 'note', role: 'status' }, message) : '',
        el('p', { class: 'muted' }, `Notes and highlights are stored only in this browser, and clearing its data deletes them. A backup file keeps notes, highlights and bookmarks, and “Import” restores it here or on another device. ${last ? `Last backup: ${today(new Date(last))}.` : 'Not yet backed up.'}`),
      );
      host.scrollTop = top;
    }
    // Something else changed what should show. A box that is being typed in is not replaced until it loses focus.
    let deferred = null;
    function redraw() {
      const box = document.activeElement;
      // nor is a passcode being typed
      if (box?.type === 'password' && out.contains(box)) return;
      if (box?.tagName !== 'TEXTAREA' || !out.contains(box)) return draw();
      if (box === deferred) return;
      deferred = box;
      // Later, not during the blur itself: a redraw removes the box, which would blur it again.
      box.addEventListener('blur', () => setTimeout(() => { if (out.contains(box)) draw(); }), { once: true });
    }
    // The list of everything does not depend on the passage, and must not be rebuilt while it is being read.
    const moved = () => { if (view === 'chapter') redraw(); };

    bar.append(el('p', { class: 'muted' }, places ? 'Everything you have marked or written, in Bible order.' : 'Your notes follow the passage you are reading.'));
    draw();
    // A text box prints only what is in view unless it is made as tall as its text.
    const grow = () => out.querySelectorAll('textarea').forEach((t) => { if (t.scrollHeight) t.style.height = `${t.scrollHeight + 4}px`; });
    window.addEventListener('beforeprint', grow);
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
      bus.on('bookmarks', redraw),
    ];
    return {
      refresh: moved,
      follow: moved,
      destroy() {
        flush();
        off.forEach((un) => un());
        window.removeEventListener('pagehide', flush);
        window.removeEventListener('storage', onStorage);
        window.removeEventListener('beforeprint', grow);
      },
    };
  },
};
