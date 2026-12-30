import bible from './bible.js';
import wordstudy from './wordstudy.js';
import crossrefs from './crossrefs.js';
import commentary from './commentary.js';
import maps from './maps.js';
import manuscripts from './manuscripts.js';
import notes from './notes.js';
import reader from './reader.js';
import sources from './sources.js';
import plans from './plans.js';
import handout from './handout.js';
import sermons from './sermons.js';
import lexicon from './lexicon.js';
import background from './background.js';
import studynotes from './studynotes.js';
import articles from './articles.js';
import people from './people.js';
import timeline from './timeline.js';
import outline from './outline.js';
import { tr, msgs } from '../core/i18n.js';

// Built-in tools that need no content files.
export const BUILTIN = msgs({
  notes: { id: 'notes', type: 'builtin', name: 'Notes and highlights', short: 'Notes', description: 'Your notes, highlights and a copy-ready passage for sermon or study prep.' },
  places: { id: 'places', type: 'builtin', name: 'My places', short: 'My places', description: 'Every bookmark, highlight and note, with links.' },
  plans: { id: 'plans', type: 'builtin', name: 'Reading plans', short: 'Plans', description: 'The Bible in a year, the Gospels, the Psalms or a first month, with today’s reading.' },
  handout: { id: 'handout', type: 'builtin', name: 'Sermons and handouts', short: 'Handouts', description: 'Collect passages, add headings and comments, then print or export.' },
  sources: { id: 'sources', type: 'about', name: 'Sources and licenses', short: 'Sources', description: 'Where every text came from, with links to the original repositories and licenses.' },
  collate: { id: 'collate', type: 'manuscript', name: 'Compare original editions', short: 'Compare', description: 'Mark the differences between two editions of the Hebrew or Greek text.' },
});
// Called once, when the reader's language has been loaded.
export function translateBuiltin() {
  for (const it of Object.values(BUILTIN)) for (const k of ['name', 'short', 'description']) it[k] = tr(it[k]);
}

export function viewerFor(it) {
  if (['bible', 'translation', 'original'].includes(it.type)) return bible;
  if (it.type === 'builtin') return { notes, places: notes, plans, handout }[it.id];
  if (it.type === 'lexicon' && it.kind === 'articles') return articles;
  return { lexica: lexicon, lexicon: wordstudy, crossrefs, commentary, sermon: sermons, map: maps, manuscript: manuscripts, guide: reader, background, about: sources, notes: studynotes, people, timeline, syntax: outline }[it.type];
}
