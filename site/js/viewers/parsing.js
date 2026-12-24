// What the clicked word of a Hebrew or Greek text is, in words: its dictionary form and parsing.
import { el } from '../core/dom.js';
import { item, getLemmas, parseStrongs } from '../core/data.js';
import { decode, describe, describePart } from '../core/morph.js';
import { translit } from '../core/translit.js';
import { tr } from '../core/i18n.js';

export const bareWord = (s) => String(s).replace(/^[^\p{L}]+|[^\p{L}\p{M}’]+$/gu, '');
export const isOriginalWord = (w) => !!w.layer && item(w.layer)?.type === 'original';

// w: the 'word' event of a word in an original text; search(criteria) opens the concordance.
export async function parsingBlock(w, search) {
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
    lang !== 'he' && !id ? el('p', { class: 'muted' }, tr('This word has no Strong’s number in this edition, so no lexicon entry is shown. Its lemma can still be searched.')) : null,
    el('div', { class: 'row' },
      byLemma ? button(tr('Concordance of this lemma'), byLemma) : null,
      button(tr('This exact form'), { form: word }),
      byLemma && forms && Object.keys(forms).length > 1 ? button(tr('Same verb form of this lemma'), { ...byLemma, feats: forms }) : null),
    el('p', { class: 'muted' }, tr('Parsing from {0}. {1}', it.short, it.attribution || it.license || '')));
}
