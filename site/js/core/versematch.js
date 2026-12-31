// The words of a verse's own Hebrew or Greek that may stand behind an English word of a text without word tags.
import { getGlosses, getStrongs, originalVerse, stem } from './data.js';
import { parseOsis } from './refs.js';
import { verseMatches } from './align.js';
import { msg } from './i18n.js';

export const MATCHED_NOTE = msg('The word you clicked has no Strong’s number. These are words of this verse’s original that the lexicon connects with the English word, so treat them as a strong hint, not a certainty.');

// The short meanings of the languages these numbers are in: a verse needs the Hebrew list or the Greek one, not both.
export async function verseGlosses(ids) {
  return Object.assign({}, ...(await Promise.all([...new Set(ids.map((id) => id[0]))].map(getGlosses))));
}

// -> { verse: the original words or null, ids: matched Strong's numbers, glosses }
export async function matchInVerse(word, ref) {
  const verse = ref ? await originalVerse(parseOsis(ref)) : null;
  if (!verse) return { verse: null, ids: [], glosses: {} };
  const here = [...new Set(verse.flatMap((t) => (t[2] || '').split(' ').filter(Boolean)))];
  const glosses = await verseGlosses(here);
  const entries = Object.fromEntries(await Promise.all(here.map(async (id) => [id, await getStrongs(id)])));
  const ids = verseMatches(word, verse, glosses, entries);
  // the number whose own short meaning is the word comes first
  const own = (id) => (stem(glosses[id]?.[0] || '') === stem(word) ? 0 : 1);
  return { verse, ids: [...ids].sort((a, b) => own(a) - own(b)), glosses };
}
