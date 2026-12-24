// What a word means, for press-and-hold on any text. The printed dictionaries of the language come first; Wiktionary
// (scripts/wiktionary.py) supplies the root of a form they do not list, and answers when they have nothing.
import { fold } from './fold.js';
import { baseLang } from './lang.js';
import { itemsOf, wordDicts, lookupWord, getDictionary, getWordlist } from './data.js';

const PARTICLES_MAX = 4; // characters a Korean word may carry after its stem

// The ways a tapped word may be filed, best first. `next` holds the words that follow it on the line.
export function candidates(word, lang, next = []) {
  if (lang === 'vi') return [...[2, 1].filter((n) => next.length >= n).map((n) => [word, ...next.slice(0, n)].join(' ')), word];
  if (lang === 'ko') return Array.from({ length: Math.min(PARTICLES_MAX, word.length - 1) + 1 }, (_, i) => word.slice(0, word.length - i));
  if (lang === 'ja' || lang === 'zh' || lang === 'my') return [...[2, 1].filter((n) => next.length >= n).map((n) => [word, ...next.slice(0, n)].join('')), word];
  const parts = [word];
  const plain = word.replace(/[’']s$/i, ''); // "Lord's"
  if (plain !== word) parts.push(plain);
  if (/[’'-]/.test(plain)) parts.push(...plain.split(/[’'-]/).filter((p) => p.length > 1)); // "l'homme", "well-beloved"
  return parts;
}

// A Webster entry opens with pronunciation and etymology; the short popup starts at the first definition.
export const fromFirstSense = (text) => text.slice(Math.max(0, text.search(/^(Defn: |1\. |\(a\) )/m)));

async function primary(words, lang) {
  for (const word of words) {
    const found = [];
    for (const d of wordDicts(lang)) {
      for (const e of await lookupWord(word, d.id)) found.push({ head: e.head, text: e.text, source: d.name });
    }
    if (!found.length && lang === 'en') {
      for (const d of itemsOf('lexicon').filter((i) => i.kind === 'dictionary' && !i.features?.words && baseLang(i.lang) === 'en')) {
        const e = await getDictionary(word, d.id);
        if (e) { found.push({ head: e.word, text: d.id === 'webster1828' ? fromFirstSense(e.text) : e.text, source: d.name }); break; }
      }
    }
    if (found.length) return found;
  }
  return [];
}

// The words of a run of text, with where each starts.
export function wordsIn(text, lang) {
  if (globalThis.Intl?.Segmenter) {
    return [...new Intl.Segmenter(lang, { granularity: 'word' }).segment(text)].filter((s) => s.isWordLike).map((s) => ({ word: s.segment, at: s.index }));
  }
  return [...text.matchAll(/[\p{L}\p{M}][\p{L}\p{M}’'-]*/gu)].map((m) => ({ word: m[0], at: m.index }));
}

// -> { entries: [{ head, pos?, text, source }], root: word the form was traced to, or null, covered: a dictionary exists }
export async function define(word, language, next = []) {
  const lang = baseLang(language) || 'en';
  const list = itemsOf('wordlist').find((i) => baseLang(i.lang) === lang);
  const covered = !!list || itemsOf('lexicon').some((i) => i.kind === 'dictionary' && baseLang(i.lang) === lang);
  const tried = candidates(word, lang, next);
  const second = async (w) => (list ? getWordlist(list.id, fold(w, lang)) : { entries: [], lemmas: [] });

  let got = { entries: [], lemmas: [] };
  let head = word;
  for (const w of tried) {
    got = await second(w);
    head = w;
    if (got.entries.length || got.lemmas.length) break;
  }
  // The printed dictionaries: the word itself, then the root Wiktionary traces it to.
  let entries = await primary([head, ...tried.filter((w) => w !== head)], lang);
  let root = null;
  for (const lemma of got.lemmas) {
    if (entries.length) break;
    entries = await primary([lemma], lang);
    if (entries.length) root = lemma;
  }
  if (!entries.length && list) {
    const lemmas = await Promise.all(got.lemmas.map((l) => getWordlist(list.id, l)));
    entries = [got, ...lemmas].flatMap((x) => x.entries).map(([h, pos, glosses]) => ({ head: h, pos, text: glosses.join('\n'), source: list.name }));
  }
  return { entries, root, covered };
}
