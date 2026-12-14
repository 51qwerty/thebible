import { el, copy, toast } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { itemsOf, getChapter } from '../core/data.js';
import { fmtRef } from '../core/refs.js';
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
      const chapterNote = store.note(`${p.b}.${p.c}`);
      if (chapterNote) lines.push(chapterNote, '');
      rows.forEach((v, i) => {
        const ref = `${p.b}.${p.c}.${i + 1}`;
        lines.push(`${hl[ref] ? '==' : ''}**${i + 1}** ${plain(v)}${hl[ref] ? '==' : ''}`);
        const n = store.note(ref);
        if (n) lines.push('', `> ${n.replace(/\n/g, '\n> ')}`, '');
      });
      return `${lines.join('\n')}\n${layer ? `\n(${layer.name})` : ''}`;
    }

    function draw() {
      const p = ctx.passage();
      const chKey = `${p.b}.${p.c}`;
      const vKey = focus && focus.b === p.b && focus.c === p.c ? `${chKey}.${focus.v}` : null;
      const area = (key, label) => {
        const t = el('textarea', { rows: key.split('.').length > 2 ? 4 : 8, 'aria-label': label }, store.note(key));
        let timer;
        t.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => store.setNote(key, t.value.trim()), 300); });
        return el('div', {}, el('label', { class: 'muted' }, label), t);
      };
      const hls = Object.keys(store.highlights()).filter((k) => k.startsWith(`${chKey}.`)).map((k) => +k.split('.')[2]).sort((a, b) => a - b);
      out.replaceChildren(
        el('h2', {}, fmtRef({ b: p.b, c: p.c })),
        area(chKey, 'Notes for this chapter'),
        vKey ? area(vKey, `Notes for verse ${focus.v}`) : el('p', { class: 'muted' }, 'Choose a verse number and “Add a note” for a verse-level note.'),
        el('p', {}, el('strong', {}, 'Highlighted verses: '), hls.length ? hls.join(', ') : 'none yet'),
        el('div', { class: 'row' },
          el('button', { class: 'btn', type: 'button', onclick: async () => copy(await markdown(), 'Copied passage and notes as Markdown') }, 'Copy passage and notes (Markdown)'),
          el('button', { class: 'btn', type: 'button', onclick: exportAll }, 'Export all'),
          el('label', { class: 'btn' }, 'Import', el('input', { type: 'file', accept: 'application/json', hidden: true, onchange: importFile }))),
        el('p', { class: 'muted' }, 'Notes and highlights are stored only in this browser. Export them to keep a copy or use them on another device.'),
      );
    }
    function exportAll() {
      const a = el('a', { href: URL.createObjectURL(new Blob([store.export()], { type: 'application/json' })), download: 'thebible-notes.json' });
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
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
