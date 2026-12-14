import bible from './bible.js';
import wordstudy from './wordstudy.js';
import crossrefs from './crossrefs.js';
import commentary from './commentary.js';
import maps from './maps.js';
import manuscripts from './manuscripts.js';
import notes from './notes.js';
import sources from './sources.js';

// Built-in tools that need no content files.
export const BUILTIN = {
  notes: { id: 'notes', type: 'builtin', name: 'Notes and highlights', short: 'Notes', description: 'Your notes, highlights and a copy-ready passage for sermon or study prep.' },
  sources: { id: 'sources', type: 'about', name: 'Sources and licenses', short: 'Sources', description: 'Where every text came from, with links to the original repositories and licenses.' },
  collate: { id: 'collate', type: 'manuscript', name: 'Compare original editions', short: 'Compare', description: 'Mark the differences between two editions of the Hebrew or Greek text.' },
};

export function viewerFor(it) {
  if (['bible', 'translation', 'original'].includes(it.type)) return bible;
  return { lexicon: wordstudy, crossrefs, commentary, map: maps, manuscript: manuscripts, builtin: notes, about: sources }[it.type];
}
