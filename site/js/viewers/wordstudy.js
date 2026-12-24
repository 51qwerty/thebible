import { creditNodes } from '../core/credit.js';
import { el, copy } from '../core/dom.js';
import { isPhone } from '../core/phone.js';
import { define } from '../core/wordlookup.js';
import { entryNodes } from '../ui/holdlookup.js';
import * as bus from '../core/bus.js';
import { item, itemsOf, getStrongs, getGlosses, parseStrongs, reverse, originalVerse, getDictionary, dictionaryPrefix, dictionaryIndex, wordDicts, lookupWord, wordPrefix, manifest, lexicon } from '../core/data.js';
import { baseLang, isRtl, langName } from '../core/lang.js';
import { parseOsis, fmtRef, bookOf } from '../core/refs.js';
import { verseMatches } from '../core/align.js';
import { lexicaFor } from './lexica.js';
import { createSearch } from './concordance.js';
import { parsingBlock, isOriginalWord, bareWord } from './parsing.js';
import { lexiconCitation, STYLES } from '../core/cite.js';
import { tr, msgs, textAttrs, textPart, joined } from '../core/i18n.js';

const sourceNote = msgs({
  tagged: 'This word is in the Hebrew or Greek text, which carries its Strong’s number.',
  bridge: 'This Greek text has no Strong’s numbers of its own; this one was linked from Nestle 1904 through the word’s dictionary form, or the same word in the same verse.',
  source: 'This number was supplied by the translation’s publisher and has not been checked here; it was tagged automatically. Numbers that fail a check against the Hebrew or Greek are left out, but the rest have not been proofread and some are wrong.',
  matched: 'The word you clicked has no Strong’s number. These are words of this verse’s original that the lexicon connects with the English word, so treat them as a strong hint, not a certainty.',
  unmatched: 'No word of this verse’s original could be connected with the English word. Choose from the verse’s own words below.',
  possible: 'No original text covers this word here, so these are only possibilities based on KJV usage.',
});

// How far to trust the number a clicked word already carries.
function carried(layer) {
  const it = layer ? item(layer) : null;
  if (!it) return null; // typed into the search box
  if (it.type !== 'original') return 'source';
  return it.tagging === 'bridge' ? 'bridge' : 'tagged';
}

const idsOf = (t) => (t[2] || '').split(' ').filter(Boolean);

// The verse's original words as buttons, each opening its lexicon entry below.
function verseWords(ctx, verse, glosses, search) {
  const out = el('div');
  const words = verse.filter((t) => idsOf(t).length);
  const lang = words.some((t) => idsOf(t)[0][0] === 'H') ? 'he' : 'grc';
  const list = el('ul', { class: 'plist' }, ...words.map((t) => {
    const id = idsOf(t)[0];
    return el('li', {}, el('button', { class: 'link', type: 'button', onclick: async () => {
      out.replaceChildren(await entryCard(ctx, id, search));
      if (isPhone()) out.scrollIntoView({ block: 'start' }); // the list above fills the study area
    } },
      el('span', { class: 'orig', lang, dir: lang === 'he' ? 'rtl' : 'ltr' }, t[0]), ` ${glosses[id]?.[0] || ''} `, el('span', { class: 'sn' }, id)));
  }));
  return [list, out];
}

async function entryCard(ctx, sid, search) {
  const e = await getStrongs(sid);
  const p = parseStrongs(sid);
  const card = el('article', { class: 'entry' });
  if (!e) {
    card.append(el('h3', {}, sid), el('p', { class: 'muted' }, tr('No lexicon entry found for this number.')));
    return card;
  }
  card.append(...[
    el('h3', {}, el('span', { class: 'orig', lang: p.L === 'H' ? 'he' : 'grc', dir: p.L === 'H' ? 'rtl' : 'ltr' }, e.lemma || ''), ' ',
      el('span', { class: 'sn' }, sid), e.xlit ? el('span', { class: 'muted', translate: 'no' }, ` ${e.xlit}`) : null),
    e.pron || e.pos ? el('p', { class: 'muted' }, [e.pron, e.pos].filter(Boolean).join(' · ')) : null,
    e.def ? el('p', textAttrs(), e.def) : null,
    e.use ? el('p', {}, el('strong', {}, tr('All KJV renderings (alphabetical, not by frequency): ')), textPart(e.use)) : null,
    e.src ? el('p', { class: 'muted' }, ...joined([`${tr('Origin:')} `, textPart(e.src)])) : null,
  ].filter(Boolean));
  const cite = (style, label) => el('button', { class: 'link', type: 'button', onclick: () => copy(lexiconCitation(style, {
    id: sid, lemma: e.lemma || sid, lexicon: lexicon('strongs'), version: manifest().build, url: `${location.origin}${location.pathname}`,
  }), tr('Citation copied')) }, label);
  card.append(
    ...lexicaFor(ctx, sid),
    el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: () => search({ strongs: sid }) }, tr('Where else is this word used?'))),
    el('p', { class: 'muted' }, tr('Cite this entry: '), ...STYLES.flatMap(([v, l], k) => [k ? ', ' : '', cite(v, l)])));
  return card;
}

function study(ctx) {
  const { host, bar } = ctx;
  let seq = 0;
  const input = el('input', { type: 'search', placeholder: tr('Strong’s number (H430, G26) or an English word'), 'aria-label': tr('Look up a word or Strong’s number') });
  const lookupForm = el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); lookup(input.value); } }, input, el('button', { class: 'btn', type: 'submit' }, tr('Look up')));
  const body = el('div', { class: 'ws' });
  const finder = createSearch(ctx);
  const tabs = [['word', tr('Word')], ['find', tr('Search and concordance')]].map(([v, label]) => el('button', { class: 'btn', type: 'button', dataset: { v }, onclick: () => tab(v) }, label));
  function tab(v) {
    for (const t of tabs) t.setAttribute('aria-pressed', String(t.dataset.v === v));
    lookupForm.hidden = v !== 'word';
    body.hidden = v !== 'word';
    finder.node.hidden = v !== 'find';
  }
  const search = (criteria) => { tab('find'); host.scrollTop = 0; finder.run(criteria); };
  bar.append(el('div', { class: 'row ntabs wtabs' }, ...tabs), lookupForm);
  host.append(body, finder.node);
  tab('word');

  async function lookup(q) {
    q = q.trim();
    if (!q) return;
    const s = parseStrongs(q);
    show(s ? { text: s.id, strongs: [s.id], typed: true } : { text: q, typed: true });
  }

  // On a phone a word of a translation has two sides, one tap apart: its Hebrew or Greek, and what the word means.
  // A tap opens the first, press and hold the second. Elsewhere only the first is drawn, as before.
  function present(w, original, sid, my) {
    const lang = baseLang(w.lang || 'en');
    if (!isPhone() || w.typed || !w.ref || lang === 'he' || lang === 'grc') { body.replaceChildren(...original); return; }
    const testament = bookOf(parseOsis(w.ref).b)?.t;
    const L = sid ? sid[0] : testament === 'OT' ? 'H' : 'G';
    const first = el('div', {}, ...original);
    const second = el('div', {});
    let defined = false;
    const side = (english) => {
      first.hidden = english;
      second.hidden = !english;
      a.setAttribute('aria-pressed', String(!english));
      b.setAttribute('aria-pressed', String(english));
      host.scrollTop = 0;
      if (!english || defined) return;
      defined = true;
      second.replaceChildren(el('p', { class: 'muted' }, tr('Looking up…')));
      define(w.text, lang, w.next).then((found) => {
        if (my !== seq) return;
        second.replaceChildren(el('header', { class: 'wh' }, el('h2', { translate: 'no' }, w.text), el('span', { class: 'muted' }, tr('in {0}', fmtRef(parseOsis(w.ref))))),
          ...(found.root ? [el('p', { class: 'muted' }, tr('A form of “{0}”.', found.root))] : []),
          ...(found.entries.length ? entryNodes(found.entries, 2000) : [el('p', { class: 'muted' }, found.covered ? tr('No dictionary entry for this word.') : tr('There is no dictionary for this language yet.'))]));
      }).catch(() => {
        if (my !== seq) return;
        defined = false;
        second.replaceChildren(el('p', { class: 'muted' }, tr('The dictionary could not be loaded. Check your connection and try again.')));
      });
    };
    const lemma = el('span', { class: 'orig', lang: L === 'H' ? 'he' : 'grc' });
    const a = el('button', { class: 'btn', type: 'button', onclick: () => side(false) }, lemma, L === 'H' ? tr('Hebrew') : tr('Greek'));
    const b = el('button', { class: 'btn', type: 'button', onclick: () => side(true) }, langName(lang));
    if (sid) getStrongs(sid).then((e) => { if (e?.lemma) lemma.textContent = `${e.lemma} · `; }).catch(() => {});
    body.replaceChildren(el('div', { class: 'lang-switch', role: 'group', 'aria-label': tr('Which side of the word') }, a, b), first, second);
    side(w.view === 'english');
  }

  async function show(w) {
    const my = ++seq;
    tab('word');
    body.replaceChildren(el('p', { class: 'muted' }, tr('Looking up…')));
    let ids = [];
    let mode = null;
    let inVerse = null; // the verse's original words, to choose from when none could be matched
    let order = []; // matched words as they stand in the verse, when there is more than one
    let glosses = {};

    // A word of the Hebrew or Greek itself: its parsing, then the lexicon entry for its number. Nothing is guessed.
    if (isOriginalWord(w)) {
      const [block, cards, others] = await Promise.all([parsingBlock(w, search),
        Promise.all((w.strongs || []).map((id) => entryCard(ctx, id, search))),
        baseLang(w.lang) === 'he' ? otherDictionaries(ctx, w, 'he') : []]);
      if (my !== seq) return;
      body.replaceChildren(el('header', { class: 'wh' }, el('h2', { translate: 'no' }, bareWord(w.text)), w.ref ? el('span', { class: 'muted' }, tr('in {0}', fmtRef(parseOsis(w.ref)))) : null),
        ...[w.gloss ? el('p', {}, el('strong', {}, tr('In this verse: ')), w.gloss) : null, block, cards.length ? el('p', { class: 'basis' }, tr(sourceNote[carried(w.layer)])) : null].filter(Boolean),
        ...cards, ...others);
      return;
    }

    const lang = w.typed ? 'en' : baseLang(w.lang || 'en');
    if (w.strongs?.length) {
      ids = w.strongs;
      mode = carried(w.layer);
    } else if (!['en', 'he', 'grc'].includes(lang)) {
      const found = await otherDictionaries(ctx, w, lang);
      if (my !== seq) return;
      const head = () => el('header', { class: 'wh' }, el('h2', { translate: 'no' }, w.text), w.ref ? el('span', { class: 'muted' }, tr('in {0}', fmtRef(parseOsis(w.ref)))) : null);
      const verse = w.ref ? await originalVerse(parseOsis(w.ref)) : null;
      if (my !== seq) return;
      const none = tr('No public-domain {0} dictionary is installed.', langName(lang));
      const nodes = [head(), ...(found.length ? found : [el('p', { class: 'muted' }, verse ? none : `${none} ${tr('Open the Hebrew or Greek text, or search a Strong’s number above.')}`)])];
      if (!verse) { body.replaceChildren(...nodes); return; }
      // This word is not linked to the original, so offer the verse's own Hebrew or Greek words. Nothing is matched.
      const words = Object.assign({}, ...(await Promise.all(['H', 'G'].map(getGlosses))));
      if (my !== seq) return;
      const original = [el('p', { class: 'basis' }, tr('This word is not linked to the Hebrew or Greek. Choose from the verse’s own words.')), ...verseWords(ctx, verse, words, search)];
      // A phone shows the two sides one tap apart, and its other side is the dictionary.
      if (isPhone()) present(w, [head(), ...original], null, my);
      else body.replaceChildren(...nodes, ...original);
      return;
    } else {
      const verse = w.ref ? await originalVerse(parseOsis(w.ref)) : null;
      let matched = [];
      if (verse) {
        const here = [...new Set(verse.flatMap(idsOf))];
        glosses = Object.assign({}, ...(await Promise.all(['H', 'G'].map(getGlosses))));
        const entries = Object.fromEntries(await Promise.all(here.map(async (id) => [id, await getStrongs(id)])));
        matched = verseMatches(w.text, verse, glosses, entries);
        if (!matched.length && here.length) inVerse = verse;
      }
      if (matched.length) {
        ids = matched.slice(0, 4);
        mode = 'matched';
        if (ids.length > 1) order = verse.flatMap((t) => idsOf(t).filter((id) => ids.includes(id)).map((id) => ({ text: t[0], id })));
      } else {
        const testament = w.ref ? bookOf(parseOsis(w.ref).b)?.t : null; // Old Testament verses only suggest Hebrew, New Testament only Greek
        const L = testament === 'OT' ? 'H' : testament === 'NT' ? 'G' : null;
        ids = (await reverse(w.text)).filter((id) => !L || id[0] === L).slice(0, 6);
        mode = inVerse ? 'unmatched' : 'possible';
      }
    }
    const cards = await Promise.all(ids.map((id) => entryCard(ctx, id, search)));
    const english = w.typed ? !w.strongs : w.lang === 'en';
    const dict = english ? await getDictionary(w.text) : null;
    const others = lang === 'en' ? [] : await otherDictionaries(ctx, w, lang); // Hebrew roots, beside Strong's
    if (my !== seq) return;

    const out = [el('header', { class: 'wh' }, el('h2', { translate: 'no' }, w.text), w.ref ? el('span', { class: 'muted' }, tr('in {0}', fmtRef(parseOsis(w.ref)))) : null)];
    if (w.gloss) out.push(el('p', {}, el('strong', {}, tr('In this verse: ')), w.gloss));
    if (inVerse) {
      out.push(el('p', { class: 'basis' }, tr(sourceNote.unmatched)), ...verseWords(ctx, inVerse, glosses, search));
      if (cards.length) out.push(el('details', { class: 'dict' }, el('summary', {}, tr('Not found in this verse: words the KJV sometimes renders this way')), ...cards));
    } else if (ids.length) {
      if (mode) out.push(el('p', { class: 'basis' }, tr(sourceNote[mode])));
      if (order.length > 1) {
        out.push(el('p', {}, tr('In the order of this verse: '), ...order.flatMap((o, i) => [i ? ', ' : '',
          el('span', { class: 'orig', lang: o.id[0] === 'H' ? 'he' : 'grc' }, o.text), ' ', el('span', { class: 'sn' }, o.id)])));
      }
      out.push(...cards);
    } else if (!w.typed || !dict) {
      out.push(el('p', { class: 'muted' }, tr('No original-language match found. Try the Webster’s entry below, or look up a Strong’s number directly.')));
    }
    if (dict) {
      out.push(el('details', { class: 'dict', open: !ids.length }, el('summary', {}, tr('{0} in {1}', dict.word, dict.source)), ...dict.text.split('\n').map((t) => el('p', textAttrs(), t))));
    }
    present(w, [...out, ...others], ids[0] || (inVerse ? idsOf(inVerse.find((t) => idsOf(t).length) || [])[0] : null), my);
  }

  const un = bus.on('word', show);
  const prev = bus.last('word');
  if (prev) show(prev);
  else body.append(el('p', { class: 'muted' }, tr('Select any word in a Bible pane to see its original Hebrew or Greek word, its Strong’s number and its meaning. You can also search above.')));
  return { refresh() {}, destroy: un };
}

// Text of an entry: *words* are emphasis, {Ps.46.5|Ps 46:5} is a reference that moves the passage.
function rich(ctx, text) {
  return text.split(/\{([^|{}]+\|[^{}]*)\}|\*([^*]+)\*/).map((s, i) => {
    if (s === undefined) return '';
    if (i % 3 === 2) return el('em', {}, s);
    if (i % 3 === 0) return s;
    const [ref, label] = s.split('|');
    const [b, c, verses] = ref.split('.');
    const [v, ve] = (verses || '').split('-').map(Number);
    return el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ b, c: +c, ...(v ? { v } : {}), ...(ve ? { ve } : {}) }) }, label);
  });
}

// Entries of a dictionary in another language, written in that language's direction.
const articles = (ctx, d, found) => found.map((e) => el('article', { class: 'entry' },
  el('h3', { translate: 'no', lang: d.lang, dir: isRtl(d.lang, d.script) ? 'rtl' : 'ltr' }, e.head),
  ...e.text.split('\n').map((t) => el('p', { lang: d.gloss_lang || d.lang, dir: (d.gloss_lang ? isRtl(d.gloss_lang) : isRtl(d.lang, d.script)) ? 'rtl' : 'ltr' }, ...rich(ctx, t)))));

async function otherDictionaries(ctx, w, lang) {
  const out = [];
  for (const d of wordDicts(lang)) {
    let found = [];
    try { found = await lookupWord(w.text, d.id, w.strongs); } catch { out.push(el('p', { class: 'muted' }, tr('{0} could not be loaded.', d.name))); continue; }
    out.push(found.length
      ? el('details', { class: 'dict', open: !out.length }, el('summary', {}, tr('{0} in {1}', w.text, d.short)), ...articles(ctx, d, found), el('p', { class: 'muted' }, ...creditNodes(d, d.attribution || d.name)))
      : el('p', { class: 'muted' }, `${tr('No entry for “{0}” in {1}.', w.text, d.short)}${d.absent?.includes(w.text.toLowerCase()) ? ` ${tr('The digital copy of this dictionary lacks some basic words.')}` : ''}`));
  }
  return out;
}

function dictionary(ctx) {
  const { host, bar, item } = ctx;
  const indexed = !!item.features?.index; // headings listed and searched anywhere, not only from the first letter
  const foreign = !!item.features?.words; // a dictionary of another language
  const lang = baseLang(item.lang || 'en');
  const list = el('div', { class: 'sugg' });
  const out = el('div', { class: 'ws' });
  const input = el('input', { type: 'search', placeholder: indexed ? tr('Search the headings') : tr('Look up a word'), 'aria-label': tr('Look up a word'), autocomplete: 'off' });
  let headings = [];
  const matching = (q) => {
    const n = q.trim().toLowerCase();
    if (!n) return headings;
    const starts = headings.filter(([t]) => t.toLowerCase().startsWith(n));
    return [...starts, ...headings.filter(([t]) => !t.toLowerCase().startsWith(n) && t.toLowerCase().includes(n))];
  };
  async function define(w, heading, strongs) {
    if (foreign) {
      const found = await lookupWord(w, item.id, strongs);
      out.replaceChildren(...(found.length ? [...articles(ctx, item, found), el('p', { class: 'muted' }, ...creditNodes(item, item.attribution || item.name))]
        : [el('p', { class: 'muted' }, tr('No entry for “{0}”.', w))]));
      host.scrollTop = 0;
      return;
    }
    const d = await getDictionary(w, item.id);
    out.replaceChildren(item.caveat ? el('p', { class: 'basis' }, item.caveat) : '', d ? el('article', { class: 'entry' }, el('h3', { translate: 'no' }, heading || d.word), ...d.text.split('\n').map((t) => el('p', textAttrs(), ...rich(ctx, t))), el('p', { class: 'muted' }, ...creditNodes(item, item.attribution || d.source)))
      : el('p', { class: 'muted' }, tr('No entry for “{0}”.', w)));
    host.scrollTop = 0;
  }
  const choose = (title, key) => { list.replaceChildren(); input.value = title; define(key, title); };
  const suggest = (pairs) => list.replaceChildren(...pairs.map(([t, k]) => el('button', { class: 'link', type: 'button', onclick: () => choose(t, k) }, t)));
  input.addEventListener('input', async () => {
    if (indexed) { suggest(input.value.trim() ? matching(input.value).slice(0, 30) : []); return; }
    suggest((foreign ? await wordPrefix(input.value, item.id) : (await dictionaryPrefix(input.value, item.id)).slice(0, 12)).map((h) => [h, h]));
  });
  bar.append(el('form', { class: 'searchbar', onsubmit: (e) => {
    e.preventDefault();
    const [first] = indexed ? matching(input.value) : [];
    if (first && input.value.trim()) choose(...first); else { list.replaceChildren(); define(input.value); }
  } }, input, el('button', { class: 'btn', type: 'submit' }, indexed ? tr('Open') : tr('Define'))));
  host.append(list, out);
  // A tapped word opens in a word dictionary. A work with headings keeps the entry being read.
  // Only a word of the dictionary's own language; a tagged Hebrew word is found by its Strong's numbers.
  const un = indexed ? () => {} : bus.on('word', (w) => {
    if (baseLang(w.lang || 'en') !== lang || (w.strongs && !foreign)) return;
    input.value = w.text;
    define(w.text, null, w.strongs);
  });
  if (item.caveat) out.append(el('p', { class: 'basis' }, item.caveat));
  out.append(el('p', { class: 'muted' }, indexed ? tr('Search the headings above.') : tr('Type a word, or click a word in the text.')));
  if (indexed) {
    dictionaryIndex(item.id).then((h) => {
      headings = h;
      if (input.value) return;
      out.replaceChildren(item.caveat ? el('p', { class: 'basis' }, item.caveat) : '', el('p', { class: 'muted' }, `${item.name}. ${tr('Search the headings above.')}`),
        ...(h.length <= 1000 ? [el('ul', { class: 'plist' }, ...h.map(([t, k]) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => choose(t, k) }, t))))] : []));
    });
  }
  return { refresh() {}, destroy: un };
}

export default { mount: (ctx) => (ctx.item.kind === 'dictionary' ? dictionary(ctx) : study(ctx)) };
