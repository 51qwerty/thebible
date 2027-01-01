// What the clicked word of a Hebrew or Greek text is, in words: its dictionary form and parsing.
import { el } from '../core/dom.js';
import { item, itemsOf, getGuide, getLemmas, parseStrongs, grammarOf, getTerms } from '../core/data.js';
import { fold } from '../core/fold.js';
import { decode, describe, describePart } from '../core/morph.js';
import { translit } from '../core/translit.js';
import { tr, textAttrs } from '../core/i18n.js';

export const bareWord = (s) => String(s).replace(/^[^\p{L}]+|[^\p{L}\p{M}’]+$/gu, '');
export const isOriginalWord = (w) => !!w.layer && item(w.layer)?.type === 'original';

// The terms of a parsing, each with what a published primer says about it, folded; '' when none is on the site.
async function termsBlock(d, lang) {
  const book = grammarOf(lang);
  const known = book && d ? await getTerms(book.id).catch(() => null) : null;
  if (!known) return '';
  const said = new Map(); // the same paragraphs once, under all the terms they are for
  for (const p of d.parts) {
    for (const term of [p.second, p.tense, p.voice, p.mood, p.case]) {
      const key = known[term]?.join('\n');
      if (key) said.set(key, [...(said.get(key) || []), tr(term)]);
    }
  }
  return said.size ? el('details', { class: 'dict terms' }, el('summary', {}, tr('What these terms mean')),
    ...[...said].flatMap(([text, terms]) => [el('p', {}, el('strong', {}, terms.join(', '))), ...text.split('\n').map((t) => el('p', textAttrs(), t))]),
    el('p', { class: 'muted', ...textAttrs() }, `${book.name}. ${book.attribution || ''} ${book.caveat || ''}`)) : '';
}

// The sections of the grammar books that treat this word's forms, or the word itself, as links to them. The books and
// which sections go with a term or a word come from the data (scripts/grammar_books.py); '' when there is nothing.
async function grammarBooks(d, lang, lemma, read) {
  if (!d && !lemma) return '';
  const hebrew = lang === 'he';
  if (hebrew && d?.lang !== 'Hebrew') return ''; // the Hebrew grammar does not treat Aramaic forms
  const books = await Promise.all(itemsOf('guide').filter((i) => i.features?.grammarPages === (hebrew ? 'he' : 'grc'))
    .map((book) => getGuide(book.id).then((g) => ({ book, g })).catch(() => null)));
  const terms = (d?.parts || []).flatMap((p) => (hebrew
    ? [p.stem, p.conj, p.state && `${p.state} state`, p.number, p.type]
    : [p.tense, p.mood, p.tense && p.mood === 'participle' && `${p.tense} participle`])).filter(Boolean);
  // the same word however a text writes its dictionary form: no accents, no "(II)" after a second word of one spelling
  const word = !hebrew && lemma ? fold(lemma.replace(/ *\(.*$/, ''), 'grc') : '';
  const rows = books.filter(Boolean).flatMap(({ book, g }) => {
    const wanted = new Set([...terms.flatMap((t) => (Object.hasOwn(g.terms || {}, t) ? g.terms[t] : [])),
      ...(word && Object.hasOwn(g.words || {}, word) ? g.words[word] : [])]);
    return g.pages.filter((page) => wanted.has(page.id)).map((page) => el('li', {},
      el('button', { class: 'link', type: 'button', onclick: () => read(book.id, page.id) }, `${book.short}: `, el('span', { translate: 'no' }, page.title))));
  });
  return rows.length ? el('details', { class: 'dict grammar-books' }, el('summary', {}, tr('Read in a grammar')), el('ul', { class: 'plist' }, ...rows)) : '';
}

// w: the 'word' event of a word in an original text; search(criteria) opens the concordance, read(id, page) a book.
export async function parsingBlock(w, search, read) {
  const it = item(w.layer);
  const lang = it.lang;
  const id = parseStrongs(w.strongs?.[0] || '');
  const lemma = lang === 'he' ? (id ? (await getLemmas(id.L))[id.id] : '') : w.lemma;
  const d = decode(w.morph, lang);
  const word = bareWord(w.text);
  const orig = (s) => el('span', { class: 'orig', lang, dir: lang === 'he' ? 'rtl' : 'ltr' }, s);
  const row = (term, ...value) => [el('dt', {}, term), el('dd', {}, ...value)];
  const latin = (s) => el('span', { class: 'muted', translate: 'no' }, ` ${translit(s, lang)}`);

  const parts = d?.parts.length > 1
    ? el('ol', { class: 'morphs' }, ...d.parts.map((p) => el('li', {}, describePart(p))))
    : describe(w.morph, lang) || tr('no parsing recorded');
  const feats = d?.parts.length ? d.parts.find((p) => p.pos === 'verb') || null : null;
  const button = (label, criteria) => el('button', { class: 'btn', type: 'button', onclick: () => search({ text: it.id, ...criteria }) }, label);
  // a lemma search needs the dictionary form in Greek and the number in Hebrew
  const byLemma = lang === 'he' ? id && { strongs: id.id } : lemma && { lemma };
  const forms = feats && ['pos', 'stem', 'conj', 'tense', 'voice', 'mood'].reduce((o, k) => (feats[k] ? { ...o, [k]: feats[k] } : o), {});

  return el('section', { class: 'parsing', 'aria-label': tr('Parsing') },
    el('dl', {}, ...[
      ...row(tr('Word'), orig(word), latin(word)),
      lemma ? row(tr('Lemma'), orig(lemma), latin(lemma), id ? el('span', { class: 'sn' }, ` ${id.id}`) : null) : row(tr('Lemma'), id ? id.id : tr('not recorded for this word')),
      ...row(tr('Parsing'), parts),
      ...row(tr('Language'), `${tr(d?.lang || (lang === 'he' ? 'Hebrew' : 'Greek'))} (${it.short})`),
      w.qere ? row(tr('Margin##reading in the margin of the Hebrew Bible'), el('span', { translate: 'no' }, w.qere)) : [],
      w.morph ? row(tr('Code##grammar code'), el('code', {}, w.morph)) : [],
    ].flat()),
    await termsBlock(d, lang),
    await grammarBooks(d, lang, lemma, read),
    lang !== 'he' && !id ? el('p', { class: 'muted' }, tr('This word has no Strong’s number in this edition, so no lexicon entry is shown. Its lemma can still be searched.')) : null,
    el('div', { class: 'row' },
      byLemma ? button(tr('Concordance of this lemma'), byLemma) : null,
      button(tr('This exact form'), { form: word }),
      byLemma && forms && Object.keys(forms).length > 1 ? button(tr('Same verb form of this lemma'), { ...byLemma, feats: forms }) : null),
    el('p', { class: 'muted' }, tr('Parsing from {0}. {1}', it.short, it.attribution || it.license || '')));
}
