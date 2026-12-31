// What a tapped word's phrase means: the translators' note on the phrase it belongs to, and the old sense of a word of the
// King James Version. Both are published works that the library holds; nothing here is written by the site.
import { el } from '../core/dom.js';
import { item, itemsOf, getChapter, getNotes, getArticleTitles, getOldWords, originalFor } from '../core/data.js';
import { baseLang } from '../core/lang.js';
import { isTokens } from '../core/text.js';
import { parseOsis } from '../core/refs.js';
import { entriesFor } from '../core/notesmd.js';
import { phrasesAt, rank, articleOf } from '../core/phrases.js';
import { matchInVerse } from '../core/versematch.js';
import { isHelper } from '../core/align.js';
import * as bus from '../core/bus.js';
import { tr, textAttrs } from '../core/i18n.js';
import { renderer } from '../viewers/studynotes.js';

const work = () => itemsOf('notes').find((i) => i.id === 'uw-notes');

// The words of the original, and which of them the tapped word is or stands for. `sure` when it is one of them itself.
async function original(w, ref) {
  const own = w.layer && item(w.layer);
  if (own?.type === 'original') {
    const v = (await getChapter(own.id, ref.b, ref.c))[ref.v - 1];
    return isTokens(v) && w.at >= 0 ? { tokens: v, at: new Set([w.at]), sure: true, lang: own.lang } : null;
  }
  if (baseLang(w.lang || 'en') === 'en' && isHelper(w.text)) return null; // "the" and "of" belong to every phrase
  const o = originalFor(ref.b);
  const v = o && (await getChapter(o.id, ref.b, ref.c))[ref.v - 1];
  if (!isTokens(v)) return null;
  const ids = new Set(w.strongs?.length ? w.strongs : baseLang(w.lang || 'en') === 'en' ? (await matchInVerse(w.text, w.ref)).ids : []);
  const at = new Set(v.flatMap((t, i) => ((t[2] || '').split(' ').some((id) => ids.has(id)) ? [i] : [])));
  return { tokens: v, at, sure: false, lang: o.lang };
}

async function phrase(w, go) {
  const it = work();
  const ref = w.ref && parseOsis(w.ref);
  if (!it || !ref?.v || !it.books?.includes(ref.b)) return [];
  const [data, o] = await Promise.all([getNotes(it.id, ref.b), original(w, ref)]);
  const entries = entriesFor(data, ref.c, ref.v);
  const [best] = o ? phrasesAt(entries, o.tokens, o.at) : [];
  const open = (more = {}) => { go.open(it.id); bus.emit('notesAt', { id: it.id, b: ref.b, c: ref.c, v: ref.v, ...more }); };
  const all = (label) => el('p', {}, el('button', { class: 'link', type: 'button', onclick: () => open() }, label));
  if (!best) return entries.some((x) => rank(x.entry) === 1) ? [all(tr('Notes on the phrases of this verse'))] : [];
  const lib = itemsOf('notes').find((i) => i.kind === 'articles');
  const articles = lib ? await getArticleTitles(lib.id).catch(() => null) : null; // a link here needs only the heading
  const key = articleOf(best.entry);
  const title = articles?.[key]?.title;
  const r = renderer({ goto: go.goto }, { b: ref.b, c: best.chapter }, (article) => open({ article }), articles, best.entry.l);
  const nodes = [
    go.small ? '' : el('p', {}, el('strong', {}, tr('About this phrase: ')), title ? el('button', { class: 'link', type: 'button', onclick: () => open({ article: key }), ...textAttrs() }, title) : ''),
    el('p', { class: 'orig', translate: 'no', lang: o.lang, dir: o.lang === 'he' ? 'rtl' : 'ltr' }, best.entry.q),
    ...r.all(best.entry.t || ''),
    o.sure ? null : el('p', { class: 'muted' }, tr('The note is on the Hebrew or Greek phrase shown. That the word you chose belongs to it is matched by computer, and can be wrong.')),
    el('p', { class: 'muted', ...textAttrs() }, `${it.name}. ${it.license || ''}. ${it.caveat || ''}`),
    all(tr('All notes on this verse')),
  ].filter(Boolean);
  if (!go.small) return nodes;
  // the small popup names the note, and opens it on a tap
  return [el('details', { ontoggle: () => go.moved?.() }, el('summary', {}, el('strong', {}, tr('About this phrase: ')), el('span', textAttrs(), title || '')), ...nodes)];
}

async function oldWord(w, go) {
  const it = itemsOf('guide').find((i) => i.features?.oldwords?.includes(w.layer));
  if (!it || !w.ref) return [];
  const word = String(w.text).toLowerCase().replace(/[^a-z]/g, '');
  const rows = ((await getOldWords(it.id))[w.ref] || []).filter(([words]) => words.includes(word));
  return rows.length ? [
    el('p', {}, el('strong', {}, tr('Old sense of this word: '))),
    ...rows.map(([, head, where, text]) => el('p', textAttrs(), el('em', {}, head), ` ${text} `, el('span', { class: 'muted' }, `(${where.replace(/\.+$/, '')})`))),
    el('p', { class: 'muted' }, el('button', { class: 'link', type: 'button', onclick: () => go.open(it.id) }, it.name)),
  ] : [];
}

// An empty place that fills when there is something to say, so that the rest of a word's study never waits for it.
// go: { open(item id), goto(reference), small: folded for the popup, moved(): it was folded or unfolded }; filled() is called when the size changed.
function slot(make, cls, w, go, filled) {
  const box = el('section', { class: `phrase ${cls}`, hidden: true });
  make(w, go).then((nodes) => {
    if (!nodes.length) return;
    box.append(...nodes);
    box.hidden = false;
    filled?.();
  }).catch(() => { /* an extra: the word's own study is shown without it */ });
  return box;
}
export const phraseSlot = (w, go, filled) => slot(phrase, 'ph-note', w, go, filled);
export const oldWordSlot = (w, go, filled) => slot(oldWord, 'ph-old', w, go, filled);
