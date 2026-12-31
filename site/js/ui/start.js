// What a first visit shows, and what is left when every panel has been closed: a few plain choices.
import { el } from '../core/dom.js';
import { tr } from '../core/i18n.js';

export function start({ version, onGospel, onFind, onBigger, onSmaller, onHelp, onPlan, onTopics, onDaily, onSermons, onMaps, onNew }) {
  const btn = (label, fn, name) => el('button', { class: 'btn', type: 'button', 'aria-label': name, onclick: fn }, label);
  const choice = (action, text) => el('li', {}, action, el('span', { class: 'muted' }, text));
  return el('section', { class: 'welcome start', 'aria-labelledby': 'start-h' },
    el('h2', { id: 'start-h' }, tr('Welcome. Where would you like to begin?')),
    el('ul', {},
      onNew ? choice(btn(tr('New to the Bible?'), onNew), tr('Where to start.')) : null,
      version ? choice(btn(tr('Read a Gospel'), onGospel), tr('The life of Jesus as John tells it, in the {0}.', version.name)) : null,
      choice(btn(tr('Find a passage'), onFind), tr('Choose a book and chapter.')),
      onPlan ? choice(btn(tr('Follow a reading plan'), onPlan), tr('A little each day.')) : null,
      onTopics ? choice(btn(tr('Find a topic'), onTopics), tr('Bible passages by topic.')) : null,
      onDaily ? choice(btn(tr('Daily Light'), onDaily), tr('Morning and evening readings.')) : null,
      onSermons ? choice(btn(tr('Read a sermon'), onSermons), tr('Sermons by C. H. Spurgeon.')) : null,
      onMaps ? choice(btn(tr('See the maps'), onMaps), tr('Places of the Bible.')) : null,
      choice(el('span', { class: 'sizes' }, btn('A−', onSmaller, tr('Smaller text')), btn('A+', onBigger, tr('Larger text'))), tr('Make the text smaller or bigger.')),
      choice(btn(tr('How to use this site'), onHelp), tr('A short guide.'))),
    el('p', { class: 'muted' }, tr('Other translations and study tools are in the Library.')));
}
