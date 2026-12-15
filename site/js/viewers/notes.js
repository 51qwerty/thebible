import { el, copy, toast, norm } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { itemsOf, getChapter } from '../core/data.js';
import { fmtRef, parseOsis, books } from '../core/refs.js';
import { store } from '../core/store.js';
import { plain } from '../core/text.js';

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    let focus = bus.last('focusVerse') || null;
    const out = el('div', { class: 'ws' });
    host.append(out);

    async function markdown() {
      const p = ctx.passage();
      const layer = itemsOf('bible')[0];
      const rows = layer ? await getChapter(layer.id, p.b, p.c) : [];
      const hl = store.highlights();
      const lines = [`# ${fmtRef({ b: p.b, c: p.c })}`, ''];
      const shown = (k) => store.note(k) && !store.isPrivate(k) ? store.note(k) : '';   // private notes never leave
      const chapterNote = shown(`${p.b}.${p.c}`);
      if (chapterNote) lines.push(chapterNote, '');
      const ranges = store.allNotes().filter((n) => !n.private && n.key.startsWith(`${p.b}.${p.c}.`) && /-/.test(n.key));
      rows.forEach((v, i) => {
        const ref = `${p.b}.${p.c}.${i + 1}`;
        for (const r of ranges) if (r.key.startsWith(`${ref}-`)) lines.push(`> **${keyLabel(r.key)}:** ${r.text.replace(/\n/g, '\n> ')}`, '');
        lines.push(`${hl[ref] ? '==' : ''}**${i + 1}** ${plain(v)}${hl[ref] ? '==' : ''}`);
        const n = shown(ref);
        if (n) lines.push('', `> ${n.replace(/\n/g, '\n> ')}`, '');
      });
      return `${lines.join('\n')}\n${layer ? `\n(${layer.name})` : ''}`;
    }

    const keyLabel = (key) => fmtRef(parseOsis(key));
    const sortKey = (k) => { const r = parseOsis(k); return [books().findIndex((b) => b.id === r.b), r.c || 0, r.v || 0]; };
    const cmp = (a, b) => { const x = sortKey(a.key), y = sortKey(b.key); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; };
    let query = '';
    let tagFilter = '';
    const pass = (n) => (!tagFilter || n.tags.includes(tagFilter)) && (!query || norm(`${keyLabel(n.key)} ${n.text} ${n.tags.join(' ')}`).includes(norm(query)));

    function exportText(kind) { // kind: 'md' | 'html'; private notes are never included
      const list = store.allNotes().filter((n) => !n.private && pass(n)).sort(cmp);
      const hl = Object.keys(store.highlights()).sort();
      if (kind === 'md') {
        return `# Notes\n\n${list.map((n) => `## ${keyLabel(n.key)}\n\n${n.tags.length ? `Tags: ${n.tags.map((x) => `#${x}`).join(' ')}\n\n` : ''}${n.text}\n`).join('\n')}${hl.length ? `\n## Highlighted verses\n\n${hl.map((k) => keyLabel(k)).join('; ')}\n` : ''}`;
      }
      const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
      return `<html><head><meta charset="utf-8"><title>Notes</title></head><body><h1>Notes</h1>${list.map((n) => `<h2>${esc(keyLabel(n.key))}</h2>${n.tags.length ? `<p><i>${n.tags.map((x) => `#${esc(x)}`).join(' ')}</i></p>` : ''}${n.text.split(/\n{2,}/).map((x) => `<p>${esc(x).replace(/\n/g, '<br>')}</p>`).join('')}`).join('')}${hl.length ? `<h2>Highlighted verses</h2><p>${esc(hl.map(keyLabel).join('; '))}</p>` : ''}</body></html>`;
    }
    function download(name, text, type) {
      const a = el('a', { href: URL.createObjectURL(new Blob([text], { type })), download: name });
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }

    function lockScreen() {
      const input = el('input', { type: 'password', 'aria-label': 'Passcode', autocomplete: 'current-password' });
      const go = async () => {
        if (await store.unlock(input.value)) draw(); else toast('Wrong passcode');
      };
      input.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
      out.replaceChildren(el('h2', {}, 'Notes are locked'), el('p', {}, 'Enter your passcode to read and write notes. Highlights still work.'), input, el('button', { class: 'btn', type: 'button', onclick: go }, 'Unlock'),
        el('p', { class: 'muted' }, 'A forgotten passcode cannot be recovered. If you exported a copy, import it after clearing this browser’s data.'));
    }

    function draw() {
      if (store.locked()) return lockScreen();
      const p = ctx.passage();
      const chKey = `${p.b}.${p.c}`;
      const vKey = focus && focus.b === p.b && focus.c === p.c ? `${chKey}.${focus.v}` : null;
      const area = (key, label) => {
        const t = el('textarea', { rows: key.split('.').length > 2 ? 4 : 8, 'aria-label': label }, store.note(key));
        let timer;
        t.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => store.setNote(key, t.value.trim()), 300); });
        const tags = el('input', { type: 'text', value: store.tags(key).map((x) => `#${x}`).join(' '), placeholder: 'tags, e.g. #sermon #grace', 'aria-label': `Tags for ${label}` });
        tags.addEventListener('change', () => { if (store.note(key)) store.setTags(key, tags.value.split(/[\s,]+/)); else toast('Write the note first, then add tags'); });
        const priv = el('input', { type: 'checkbox', checked: store.isPrivate(key) });
        priv.addEventListener('change', () => { if (store.note(key)) store.setPrivate(key, priv.checked); else { priv.checked = false; toast('Write the note first'); } });
        return el('div', {}, el('label', { class: 'muted' }, label), t, el('div', { class: 'row' }, tags, el('label', {}, priv, ' private (never exported or copied)')));
      };
      const rangeIn = el('input', { type: 'text', placeholder: 'verses, e.g. 3-5', size: 10, 'aria-label': 'Verse range for a new note' });
      const rangeKey = () => { const m = /^\s*(\d+)\s*[-–]\s*(\d+)\s*$/.exec(rangeIn.value); return m && +m[2] > +m[1] ? `${chKey}.${m[1]}-${m[2]}` : ''; };
      const rangeBox = el('div', {});
      rangeIn.addEventListener('change', () => { const k = rangeKey(); rangeBox.replaceChildren(k ? area(k, `Notes for verses ${rangeIn.value.trim()}`) : el('span', { class: 'muted' }, rangeIn.value ? 'Write a range like 3-5.' : '')); });
      const hls = Object.keys(store.highlights()).filter((k) => k.startsWith(`${chKey}.`)).map((k) => +k.split('.')[2]).sort((a, b) => a - b);

      const all = store.allNotes();
      const tagSet = [...new Set(all.flatMap((n) => n.tags))].sort();
      const search = el('input', { type: 'search', value: query, placeholder: 'Search notes', 'aria-label': 'Search all notes' });
      const listBox = el('div', { class: 'notes-list' });
      const fill = () => {
        const rows = all.filter(pass).sort(cmp);
        listBox.replaceChildren(...(rows.length ? rows.map((n) => el('div', { class: 'note' },
          el('button', { class: 'link', type: 'button', onclick: () => ctx.goto(parseOsis(n.key)) }, keyLabel(n.key)),
          n.private ? el('em', { class: 'muted' }, ' (private)') : '', n.tags.length ? el('span', { class: 'muted' }, ` ${n.tags.map((x) => `#${x}`).join(' ')}`) : '',
          el('div', {}, n.text.length > 240 ? `${n.text.slice(0, 240)}…` : n.text))) : [el('p', { class: 'muted' }, all.length ? 'No notes match.' : 'No notes yet.')]));
      };
      search.addEventListener('input', () => { query = search.value; fill(); });
      const tagSel = el('select', { 'aria-label': 'Filter by tag' }, el('option', { value: '' }, 'All tags'), ...tagSet.map((x) => el('option', { value: x, selected: x === tagFilter }, `#${x}`)));
      tagSel.addEventListener('change', () => { tagFilter = tagSel.value; fill(); });
      fill();

      const pc = store.encrypted()
        ? el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: () => { store.lock(); draw(); } }, 'Lock notes now'),
          el('button', { class: 'btn', type: 'button', onclick: async () => { if (confirm('Remove the passcode and store notes unencrypted?')) { await store.disable(); toast('Passcode removed'); draw(); } } }, 'Remove passcode'))
        : el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: async () => {
          const a = prompt('Choose a passcode. It cannot be recovered if forgotten (export a copy first).');
          if (!a) return;
          if (prompt('Type it again') !== a) return toast('The two did not match');
          try { await store.enable(a); toast('Notes are now encrypted in this browser'); draw(); } catch (err) { toast(err.message); }
        } }, 'Encrypt notes with a passcode'));

      out.replaceChildren(
        el('h2', {}, fmtRef({ b: p.b, c: p.c })),
        el('p', { class: 'note' }, 'Do not record people’s names or private circumstances in notes. Mark anything sensitive “private”: it is left out of copy and export. Notes stay only in this browser.'),
        area(chKey, 'Notes for this chapter'),
        vKey ? area(vKey, `Notes for verse ${focus.v}`) : el('p', { class: 'muted' }, 'Choose a verse number and “Add a note” for a verse-level note.'),
        el('div', {}, el('label', { class: 'muted' }, 'Note on a verse range: '), rangeIn, rangeBox),
        el('p', {}, el('strong', {}, 'Highlighted verses: '), hls.length ? hls.join(', ') : 'none yet'),
        el('div', { class: 'row' },
          el('button', { class: 'btn', type: 'button', onclick: async () => copy(await markdown(), 'Copied passage and notes as Markdown') }, 'Copy passage and notes (Markdown)')),
        el('h3', {}, 'All notes'),
        el('div', { class: 'row' }, search, tagSel),
        listBox,
        el('div', { class: 'row' },
          el('button', { class: 'btn', type: 'button', onclick: () => download('thebible-notes.md', exportText('md'), 'text/markdown') }, 'Export list (Markdown)'),
          el('button', { class: 'btn', type: 'button', onclick: () => download('thebible-notes.doc', exportText('html'), 'application/msword') }, 'Export list (Word)')),
        el('p', { class: 'muted' }, 'The list exports respect the search and tag filter above and leave out private notes.'),
        el('h3', {}, 'Backup and privacy'),
        el('div', { class: 'row' },
          el('button', { class: 'btn', type: 'button', onclick: exportAll }, 'Backup all (JSON, includes private)'),
          el('label', { class: 'btn' }, 'Import', el('input', { type: 'file', accept: 'application/json', hidden: true, onchange: importFile }))),
        pc,
      );
    }
    function exportAll() {
      try { download('thebible-notes.json', store.export(true), 'application/json'); } catch (err) { toast(err.message); }
    }
    async function importFile(e) {
      try { store.import(await e.target.files[0].text()); toast('Imported'); draw(); } catch (err) { toast(`Import failed: ${err.message}`); }
      e.target.value = '';
    }
    // Another pane scrolling must not replace a box that is being typed in: redraw once it loses focus.
    function follow() {
      const box = document.activeElement;
      if (box?.tagName === 'TEXTAREA' && out.contains(box)) box.addEventListener('blur', draw, { once: true });
      else draw();
    }
    bar.append(el('p', { class: 'muted' }, 'Your notes follow the passage you are reading.'));
    draw();
    const un = bus.on('focusVerse', (r) => { focus = r; draw(); });
    return { refresh: draw, follow, destroy: un };
  },
};
