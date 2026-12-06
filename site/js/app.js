import { loadManifest, getChapter, getStrongs, getWebster } from './data.js';
import { store } from './store.js';

const $ = (s) => document.querySelector(s);
const WORD = /([A-Za-z\u00C0-\u024F][A-Za-z\u00C0-\u024F’'-]*)/; // one capture group: odd split indexes are words
let M;          // manifest
let cur;        // current state: { versions: [id, id?], book, ch }
let renderId = 0;

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}

// Hash route: #kjv/Gen/1  or  #kjv+asv/Gen/1 (side-by-side)
function parse() {
  const [vs = '', book = '', ch = ''] = location.hash.slice(1).split('/');
  const ids = vs.split('+').filter((id) => M.versions.some((v) => v.id === id)).slice(0, 2);
  const b = M.books.find((x) => x.id === book) || M.books[0];
  const n = Math.min(Math.max(parseInt(ch, 10) || 1, 1), b.ch);
  return { versions: ids.length ? ids : [M.versions[0].id], book: b, ch: n };
}
const href = (s) => `#${s.versions.join('+')}/${s.book.id}/${s.ch}`;
const go = (s) => { location.hash = href(s); };

function fillControls() {
  $('#version').replaceChildren(...M.versions.map((v) => new Option(v.name, v.id)));
  $('#compare').replaceChildren(new Option('No comparison', ''), ...M.versions.map((v) => new Option(`Compare: ${v.name}`, v.id)));
  $('#book').replaceChildren(...M.books.map((b) => new Option(b.name, b.id)));
  $('#version').onchange = (e) => go({ ...cur, versions: [...new Set([e.target.value, cur.versions[1]])].filter(Boolean) });
  $('#compare').onchange = (e) => go({ ...cur, versions: [...new Set([cur.versions[0], e.target.value])].filter(Boolean) });
  $('#book').onchange = (e) => go({ ...cur, book: M.books.find((b) => b.id === e.target.value), ch: 1 });
  $('#chapter').onchange = (e) => go({ ...cur, ch: Number(e.target.value) });
}

function syncControls() {
  $('#version').value = cur.versions[0];
  $('#compare').value = cur.versions[1] || '';
  $('#book').value = cur.book.id;
  $('#chapter').replaceChildren(...Array.from({ length: cur.book.ch }, (_, i) => new Option(`Chapter ${i + 1}`, i + 1)));
  $('#chapter').value = cur.ch;
}

function adjacent(dir) {
  const i = M.books.indexOf(cur.book);
  if (dir < 0) {
    if (cur.ch > 1) return { ...cur, ch: cur.ch - 1 };
    return i > 0 ? { ...cur, book: M.books[i - 1], ch: M.books[i - 1].ch } : null;
  }
  if (cur.ch < cur.book.ch) return { ...cur, ch: cur.ch + 1 };
  return i < M.books.length - 1 ? { ...cur, book: M.books[i + 1], ch: 1 } : null;
}

function pager() {
  const nav = el('nav', 'pager');
  nav.setAttribute('aria-label', 'Chapter navigation');
  for (const [dir, label] of [[-1, 'Previous'], [1, 'Next']]) {
    const t = adjacent(dir);
    const a = el('a', '', t ? `${label}: ${t.book.name} ${t.ch}` : '');
    if (t) a.href = href(t);
    nav.append(a);
  }
  return nav;
}

function verse(n, rows, highlights) {
  const ref = `${cur.book.id}.${cur.ch}.${n}`;
  const row = el('div', 'verse' + (highlights[ref] ? ' hl' : ''));
  const num = el('button', 'num', n);
  num.dataset.ref = ref;
  num.setAttribute('aria-pressed', !!highlights[ref]);
  num.setAttribute('aria-label', `Verse ${n}, highlight`);
  row.append(num);
  for (const r of rows) {
    const p = el('p');
    (r[n - 1] || '').split(WORD).forEach((s, j) => p.append(j % 2 ? el('span', 'w', s) : s));
    row.append(p);
  }
  return row;
}

async function render() {
  cur = parse();
  syncControls();
  const id = ++renderId;
  const rows = await Promise.all(cur.versions.map((v) => getChapter(v, cur.book.id, cur.ch).catch(() => [])));
  if (id !== renderId) return; // a newer navigation won
  const count = Math.max(...rows.map((r) => r.length));
  const highlights = store.highlights();
  const parts = [el('h2', '', `${cur.book.name} ${cur.ch}`)];
  if (cur.versions.length > 1) {
    const head = el('div', 'colhead');
    head.append(el('span'), ...cur.versions.map((v) => el('span', '', M.versions.find((x) => x.id === v).name)));
    parts.push(head);
  }
  for (let i = 1; i <= count; i++) parts.push(verse(i, rows, highlights));
  parts.push(pager());
  $('#reader').style.setProperty('--cols', cur.versions.length);
  $('#reader').replaceChildren(...parts);
  $('#note').value = store.getNote(`${cur.book.id}.${cur.ch}`);
  document.title = `${cur.book.name} ${cur.ch} - The Bible`;
  window.scrollTo(0, 0);
}

function tab(name) {
  for (const b of document.querySelectorAll('.tabs button')) b.setAttribute('aria-selected', b.dataset.tab === name);
  for (const s of document.querySelectorAll('#study section')) s.hidden = s.id !== `tab-${name}`;
}

async function lookup(q) {
  q = q.trim();
  if (!q) return;
  tab('word');
  $('#q').value = q;
  const out = $('#result');
  out.replaceChildren(el('p', 'muted', 'Looking up…'));
  const miss = el('p', 'muted', `No entry found for "${q}". Try another spelling, or a Strong's number such as H430 or G26.`);
  if (/^[hg]\d+$/i.test(q)) {
    const e = await getStrongs(q);
    if (!e) return out.replaceChildren(miss);
    out.replaceChildren(
      el('h3', '', [e.lemma, e.xlit].filter(Boolean).join('  ') || q.toUpperCase()),
      ...(e.pron || e.pos ? [el('p', 'muted', [e.pron, e.pos].filter(Boolean).join(', '))] : []),
      ...(e.def ? [el('p', '', e.def)] : []),
      ...(e.use ? [el('p', '', `Rendered in the KJV as: ${e.use}`)] : []),
      ...(e.src ? [el('p', 'muted', `Origin: ${e.src}`)] : []),
    );
  } else {
    const e = await getWebster(q);
    if (!e) return out.replaceChildren(miss);
    out.replaceChildren(el('h3', '', e.word), ...e.text.split('\n').map((t) => el('p', '', t)),
      el('p', 'muted', "Webster's Dictionary, 1828"));
  }
}

function wire() {
  $('#reader').addEventListener('click', (e) => {
    const num = e.target.closest('.num');
    if (num) {
      const on = store.toggleHighlight(num.dataset.ref);
      num.parentElement.classList.toggle('hl', on);
      num.setAttribute('aria-pressed', on);
      return;
    }
    const w = e.target.closest('.w');
    if (w) lookup(w.textContent);
  });
  $('#lookup').addEventListener('submit', (e) => { e.preventDefault(); lookup($('#q').value); });
  for (const b of document.querySelectorAll('.tabs button')) b.onclick = () => tab(b.dataset.tab);

  let timer;
  $('#note').addEventListener('input', (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => store.setNote(`${cur.book.id}.${cur.ch}`, e.target.value.trim()), 300);
  });

  const say = (t) => { $('#backup-msg').textContent = t; };
  $('#export').onclick = () => {
    const a = el('a');
    a.href = URL.createObjectURL(new Blob([store.export()], { type: 'application/json' }));
    a.download = 'thebible-notes.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    say('Exported thebible-notes.json');
  };
  $('#import').onchange = async (e) => {
    try {
      store.import(await e.target.files[0].text());
      say('Imported. Your notes and highlights are updated.');
      render();
    } catch (err) { say(`Import failed: ${err.message}`); }
    e.target.value = '';
  };
}

(async () => {
  M = await loadManifest();
  fillControls();
  wire();
  window.addEventListener('hashchange', render);
  await render();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
})().catch((err) => {
  $('#reader').textContent = `Could not load data/manifest.json (${err.message}). Run python3 scripts/build_data.py, then serve the site/ folder.`;
});
