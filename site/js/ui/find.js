// What the top box offers when the words typed are not a passage: a search of the Bible, the topic pages, dictionary and
// topical entries, and works in the Library whose name matches. Only titles the site already has are listed.
import { el, norm } from '../core/dom.js';
import { manifest, itemsOf, item, getGuide, getDictionary, dictionaryIndex, getJoined } from '../core/data.js';
import { subject } from '../viewers/reader.js';
import { tr } from '../core/i18n.js';
import { fmtRef, parseOsis } from '../core/refs.js';

// The topical books and Bible dictionaries looked in, those that answer a subject first.
const BOOKS = ['nave', 'torrey', 'easton', 'smith'];
const LIMIT = 8;

const words = (s) => norm(s).split(/[^\p{L}\p{N}]+/u).filter(Boolean);
// Every word of `q` is in the title (a final "s" does not matter).
export function fits(title, q) {
  const have = words(title);
  const bare = (w) => w.replace(/s$/, '');
  return words(q).every((w) => have.some((h) => bare(h) === bare(w)));
}

async function topics(q) {
  const out = [];
  for (const it of itemsOf('guide').filter((i) => i.help)) {
    try {
      for (const p of (await getGuide(it.id)).pages) {
        if (fits(p.title, q) || (p.words || []).some((w) => fits(w, q) || (w.length > 3 && fits(q, w)))) out.push({ item: it.id, page: p.id, title: p.title });
      }
    } catch { /* offline and not yet stored */ }
  }
  return out.slice(0, LIMIT);
}

// { item, title, key } for each book that has an entry under these words.
export async function entries(q) {
  const found = await Promise.all(BOOKS.map(async (id) => {
    const it = item(id);
    if (!it) return null;
    try {
      if (it.features?.index) {
        const all = await dictionaryIndex(id);
        const hit = all.find(([t]) => norm(t) === q) || all.find(([t]) => fits(t, q) && words(t).length <= words(q).length + 1);
        return hit && { item: id, title: hit[0], key: hit[1] };
      }
      const d = await getDictionary(q, id);
      return d && { item: id, title: d.word, key: d.word };
    } catch { return null; }
  }));
  return found.filter(Boolean);
}

const works = (q) => manifest().items.filter((i) => (i.book || i.type === 'guide' || i.type === 'background') && fits(i.name, q)).slice(0, LIMIT);

// The Berean Standard Bible's section headings that hold every word.
async function headed(q) {
  if (words(q).join('').length < 4) return [];
  return ((await getJoined('headings')) || []).filter(([heading]) => fits(heading, q)).slice(0, LIMIT);
}

// `on` gives what each choice does: on.bible(q), on.topic(t), on.entry(e), on.passage(ref) and on.work(id) each return a click handler.
export async function findPanel(typed, on) {
  const q = subject(typed) || norm(typed).trim();
  const [pages, found, stories] = await Promise.all([topics(q), entries(q), headed(q)]);
  const books = works(q);
  const row = (label, fn) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: fn }, label));
  const part = (title, rows) => (rows.length ? el('section', {}, el('h3', {}, title), el('ul', { class: 'plist' }, ...rows)) : null);
  return el('div', { class: 'found' },
    el('p', { class: 'muted' }, tr('That is not a passage. To go to one, try a form like John 3:16.')),
    el('p', {}, el('button', { class: 'btn', type: 'button', onclick: on.bible(q) }, tr('Search the Bible for “{0}”', q))),
    ...[
      part(tr('Topics'), pages.map((t) => row(t.title, on.topic(t)))),
      part(tr('Stories and sections'), stories.map(([heading, at]) => row(`${heading} · ${fmtRef(parseOsis(at))}`, on.passage(parseOsis(at))))),
      part(tr('Dictionaries and topical books'), found.map((d) => row(`${d.title} · ${item(d.item).short || item(d.item).name}`, on.entry(d)))),
      part(tr('In the Library'), books.map((i) => row(i.name, on.work(i.id)))),
    ].filter(Boolean));
}
