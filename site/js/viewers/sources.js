import { creditLine } from '../core/credit.js';
import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { manifest } from '../core/data.js';
import { langName } from '../core/lang.js';
import { tr, msg, msgs, textAttrs, textPart } from '../core/i18n.js';

const isNC = (i) => /BY-NC/i.test(i.license || '');

// Every text in the library with where it came from and under what license it may be reused.
const CLASSES = [
  ['pd', msg('Public domain or free to copy'), (i) => /public domain|free to copy|cc0/i.test(i.license || '') && !/BY|©/.test(i.license || '')],
  ['by', msg('Creative Commons: attribution required'), (i) => /CC BY/i.test(i.license || '') && !isNC(i) && !i.share_alike && !/BY-SA/i.test(i.license || '')],
  ['sa', msg('Creative Commons: share-alike (changes must stay under the same license)'), (i) => !isNC(i) && (i.share_alike || /BY-SA/i.test(i.license || ''))],
  ['other', msg('Other terms (see each entry)'), () => true],
];
const KIND = msgs({ bible: 'Bible text', translation: 'Bible text', original: 'Original-language text', lexicon: 'Dictionary or lexicon', commentary: 'Commentary', crossrefs: 'Cross references', parallels: 'Parallel passages', manuscript: 'Manuscript images', map: 'Map', background: 'Background text (not Scripture)', notes: 'Study and translation notes', wordlist: 'Word definitions (secondary)', sermon: 'Sermon collection' });

const link = (href, text) => (href ? el('a', { href, target: '_blank', rel: 'noopener noreferrer' }, text) : text);

// Licenses that can be linked by name when one entry is under several of them. A name with no version is left unlinked.
const DEEDS = {
  'CC BY 4.0': 'https://creativecommons.org/licenses/by/4.0/',
  'CC BY-SA 4.0': 'https://creativecommons.org/licenses/by-sa/4.0/',
  'CC BY-SA 3.0': 'https://creativecommons.org/licenses/by-sa/3.0/',
  ODbL: 'https://opendatacommons.org/licenses/odbl/1-0/',
};
const NAMED = /(CC BY-SA [34]\.0|CC BY 4\.0|ODbL)/;

// The license as shown: one link to license_url, or, where the wording names several licenses, a link on each name.
function licenseNodes(i) {
  const parts = (i.license || '').split(NAMED);
  if (!i.license_url_2 && new Set(parts.filter((p) => DEEDS[p])).size > 1) return parts.map((p) => link(DEEDS[p], p));
  return [link(i.license_url, i.license || tr('not recorded')), i.license_url_2 ? [` ${tr('and')} `, link(i.license_url_2, 'CC BY-SA 3.0')] : null];
}

// Where the text came from, in words. An importer's own file name is not a source, so the address is shown instead.
const sourceName = (i) => [i.source, i.path].find((s) => s && !s.startsWith('scripts/'));

function entry(i) {
  const notes = [];
  if (i.machine_translation) notes.push(tr('Machine translation (large language model), not a committee translation.'));
  if (i.tagging === 'source') notes.push(tr('Strong’s numbers come from the source file. Word-level alignment varies, so treat single-word lookups as a pointer, not a proof.'));
  if (i.tagging === 'bridge') notes.push(tr('Strong’s numbers are linked by lemma from the Nestle 1904 data, not supplied by the source.'));
  if (i.features?.native) notes.push(tr('Verses are shown under English (KJV) numbers; where this edition numbers one differently, its own number appears beside it. Conversion tables: Copenhagen Alliance versification-specification (CC BY-SA 4.0); Hebrew: the Open Scriptures verse map (CC BY 4.0).'));
  if (i.partial) notes.push(tr('Partial edition.'));
  if (i.note) notes.push(textPart(i.note));
  return el('article', { class: 'src', id: `src-${i.id}`, dataset: { id: i.id, find: `${i.name} ${i.short} ${langName(i.lang)} ${i.license || ''} ${i.source || ''}${i.via ? ` ${i.via}` : ''}${i.publisher ? ` ${i.publisher}` : ''}`.toLowerCase() } },
    el('h3', {}, i.name, ' ', el('span', { class: 'muted' }, `${tr(KIND[i.type] || i.type)} · ${i.short}${i.lang ? ` · ${langName(i.lang)}` : ''}${i.region ? ` (${i.region})` : ''}${i.year ? ` · ${i.year}` : ''}`)),
    i.coverage ? el('p', { class: 'muted', ...textAttrs() }, i.coverage) : null,
    el('p', {}, el('strong', {}, tr('License: ')), ...licenseNodes(i)),
    i.source_url
      ? el('p', {}, el('strong', {}, tr('Source: ')), link(i.source_url, sourceName(i) || i.source_url.replace(/^https?:\/\//, '')), i.commit ? [` ${tr('at commit')} `, el('code', {}, i.commit.slice(0, 10))] : null,
        i.repo_url ? [' (', link(i.repo_url, tr('repository')), ')'] : null)
      : (sourceName(i) ? el('p', {}, el('strong', {}, tr('Source: ')), sourceName(i)) : null),
    creditLine(i) ? el('p', textAttrs(), ...creditLine(i)) : null,
    i.attribution ? el('p', { class: 'attr', ...textAttrs() }, i.attribution) : null,
    i.rights?.line ? el('p', { class: 'rights' }, el('strong', {}, tr('What may I do with this? ')), i.rights.line) : null,
    ...notes.map((n) => el('p', { class: 'muted' }, n)));
}

export default {
  mount(ctx) {
    const { host, bar } = ctx;
    const all = manifest().items.filter((i) => KIND[i.type] && i.type !== 'sermon');
    const input = el('input', { type: 'search', placeholder: tr('Filter by name, language or license'), 'aria-label': tr('Filter sources'), oninput: () => filter(input.value) });
    bar.append(el('div', { class: 'searchbar' }, input));
    const body = el('div', { class: 'srcs' });
    const left = new Set();
    const sections = [];
    for (const [key, title, test] of CLASSES) {
      const its = all.filter((i) => !left.has(i.id) && test(i));
      its.forEach((i) => left.add(i.id));
      if (!its.length) continue;
      sections.push(el('section', { class: `srcgroup g-${key}` }, el('h2', {}, `${tr(title)} (${its.length})`), ...its.map(entry)));
    }
    const sermons = manifest().items.filter((i) => i.type === 'sermon');
    if (sermons.length) sections.push(el('section', { class: 'srcgroup g-sermons' }, el('h2', {}, tr('Sermons ({0})', sermons.length)), ...sermons.map(entry)));
    const helps = manifest().items.filter((i) => !KIND[i.type]);
    if (helps.length) sections.push(el('section', { class: 'srcgroup g-helps' }, el('h2', {}, tr('Study helps ({0})', helps.length)), ...helps.map(entry)));
    body.append(
      el('p', { class: 'muted' }, tr('Everything in the library, with where it came from and what you may do with it. Where a commit is shown, the item was fetched from that repository at that commit and converted without changing its wording. The other entries name their source without a commit. The full list with credit lines is in NOTICE.md in the repository.')),
      ...sections);
    host.append(body);

    function filter(q) {
      q = q.trim().toLowerCase();
      body.querySelectorAll('.src').forEach((a) => { a.hidden = !!q && !a.dataset.find.includes(q); });
      body.querySelectorAll('.srcgroup').forEach((s) => { s.hidden = ![...s.querySelectorAll('.src')].some((a) => !a.hidden); });
    }
    function focus(id) {
      const a = id && body.querySelector(`#src-${CSS.escape(id)}`);
      if (!a) return;
      input.value = '';
      filter('');
      body.querySelectorAll('.src.on').forEach((x) => x.classList.remove('on'));
      a.classList.add('on');
      a.scrollIntoView({ block: 'start' });
    }
    const un = bus.on('source:focus', focus);
    focus(bus.last('source:focus'));
    return { refresh() {}, destroy: un };
  },
};
