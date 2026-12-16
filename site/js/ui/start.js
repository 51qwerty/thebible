// What a first visit shows, and what is left when every panel has been closed: a few plain choices.
import { el } from '../core/dom.js';

export function start({ version, onGospel, onFind, onBigger, onSmaller, onHelp, onPlan, onTopics, onDaily, onSermons, onMaps }) {
  const btn = (label, fn, name) => el('button', { class: 'btn', type: 'button', 'aria-label': name, onclick: fn }, label);
  const choice = (action, text) => el('li', {}, action, el('span', { class: 'muted' }, text));
  return el('section', { class: 'welcome start', 'aria-labelledby': 'start-h' },
    el('h2', { id: 'start-h' }, 'Welcome. Where would you like to begin?'),
    el('ul', {},
      version ? choice(btn('Read a Gospel', onGospel), `The life of Jesus as John tells it, in the ${version.name}.`) : null,
      choice(btn('Find a passage', onFind), 'Choose a book and chapter.'),
      onPlan ? choice(btn('Follow a reading plan', onPlan), 'A little each day.') : null,
      onTopics ? choice(btn('Find a topic', onTopics), 'Bible passages by topic.') : null,
      onDaily ? choice(btn('Daily Light', onDaily), 'Morning and evening readings.') : null,
      onSermons ? choice(btn('Read a sermon', onSermons), 'Sermons by C. H. Spurgeon.') : null,
      onMaps ? choice(btn('See the maps', onMaps), 'Places of the Bible.') : null,
      choice(el('span', { class: 'sizes' }, btn('A−', onSmaller, 'Smaller text'), btn('A+', onBigger, 'Larger text')), 'Make the text smaller or bigger.'),
      choice(btn('How to use this site', onHelp), 'A short guide.')),
    el('p', { class: 'muted' }, 'Other translations and study tools are in the Library.'));
}
