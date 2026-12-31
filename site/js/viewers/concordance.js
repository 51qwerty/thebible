// Search and concordance over the Hebrew and Greek: by Strong's number, dictionary form, written form and grammar, with
// counts by book and by English rendering, the matched words marked, and CSV export. It lives in the Word Study pane.
import { el } from '../core/dom.js';
import { item, itemsOf, manifest, getBook, getNative, getStrongs, getLemmas, getConcordance, parseStrongs } from '../core/data.js';
import { books, bookOf } from '../core/refs.js';
import { plain, tokenRanges, chapterOf, chaptersOf } from '../core/text.js';
import { htmlLang, isRtl } from '../core/lang.js';
import { contextGlosses, usageHeads, ENGLISH_WORD } from '../core/align.js';
import { describe, decode } from '../core/morph.js';
import { wordKey, lemmaOf, matchVerse, isEmpty, GROUPS } from '../core/wordsearch.js';
import { numbered, ownNumbers, refLabel, csv, download } from '../core/cite.js';
import { tr, trn, trx, msg, msgs, num, textDir } from '../core/i18n.js';

const PAGE = 50;
const RENDER_TEXT = 'kjv'; // renderings are estimated from the King James usage lists, so against the King James text
const NONE = msg('(not identified)');
const count = num;

const GREEK = msgs({
  pos: ['Part of speech', ['noun', 'verb', 'adjective', 'article', 'pronoun', 'preposition', 'conjunction', 'adverb', 'particle', 'interjection']],
  tense: ['Tense', ['present', 'imperfect', 'future', 'aorist', 'perfect', 'pluperfect']],
  voice: ['Voice', ['active', 'middle', 'passive', 'middle or passive']],
  mood: ['Mood', ['indicative', 'subjunctive', 'optative', 'imperative', 'infinitive', 'participle']],
  person: ['Person', ['1st person', '2nd person', '3rd person']],
  case: ['Case', ['nominative', 'genitive', 'dative', 'accusative', 'vocative']],
  gender: ['Gender', ['masculine', 'feminine', 'neuter']],
  number: ['Number', ['singular', 'plural']],
});
const HEBREW = msgs({
  pos: ['Part of speech', ['noun', 'verb', 'adjective', 'pronoun', 'preposition', 'conjunction', 'adverb', 'particle', 'suffix']],
  stem: ['Verb stem', ['Qal', 'Niphal', 'Piel', 'Pual', 'Hiphil', 'Hophal', 'Hithpael', 'Qal passive', 'Peal', 'Peil', 'Pael', 'Aphel', 'Haphel', 'Hithpeel', 'Hithpaal', 'Ithpeel', 'Ithpaal']],
  conj: ['Verb form', ['perfect', 'sequential perfect', 'imperfect', 'sequential imperfect', 'cohortative', 'jussive', 'imperative', 'participle', 'passive participle', 'infinitive construct', 'infinitive absolute']],
  person: ['Person', ['1st person', '2nd person', '3rd person']],
  gender: ['Gender', ['masculine', 'feminine', 'common']],
  number: ['Number', ['singular', 'plural', 'dual']],
  state: ['State', ['absolute', 'construct', 'determined']],
});

const option = (value, label, selected) => el('option', { value, selected }, label);
const field = (label, control) => el('label', { class: 'field' }, el('span', {}, label), control);

export function createSearch(ctx) {
  const originals = itemsOf('original');
  const translations = itemsOf('bible', 'translation');
  let seq = 0;

  const textPick = el('select', { onchange: () => fillGrammar() }, ...originals.map((o) => option(o.id, o.name)));
  const lemma = el('input', { type: 'search', placeholder: tr('ἀγάπη, ברא or G26'), autocomplete: 'off' });
  const form = el('input', { type: 'search', placeholder: tr('as written in the text'), autocomplete: 'off' });
  const grammar = el('div', { class: 'fields' });
  const details = el('details', {}, el('summary', {}, tr('Grammar (parsing)')), grammar);
  const scope = el('select', {});
  const nearMode = el('select', { 'aria-label': tr('Condition on another word') }, option('', tr('(no condition)')), option('with', tr('and also has')), option('without', tr('but does not have')));
  const nearWord = el('input', { type: 'search', placeholder: tr('another lemma or number'), 'aria-label': tr('The other word'), autocomplete: 'off' });
  const nearDist = el('input', { type: 'number', min: 1, max: 50, class: 'vnum', 'aria-label': tr('Within how many words (empty for anywhere in the verse)') });
  const transPick = el('select', {}, ...translations.map((t) => option(t.id, t.short, t.id === RENDER_TEXT)));
  const out = el('div', { class: 'found' });

  const formNode = el('form', { class: 'wsearch', onsubmit: (e) => { e.preventDefault(); search(); } },
    el('div', { class: 'fields' }, field(tr('Text'), textPick), field(tr('Lemma or Strong’s number'), lemma), field(tr('Form as written'), form), field(tr('Where'), scope), field(tr('Translation'), transPick)),
    details,
    el('details', {}, el('summary', {}, tr('Another word in the same verse')),
      el('div', { class: 'row' }, nearMode, nearWord, el('label', { class: 'tog' }, ...trx('within {0} words', nearDist)))),
    el('div', { class: 'row' }, el('button', { class: 'btn', type: 'submit' }, tr('Search'))));
  const node = el('div', { class: 'conc-panel' }, formNode, out);

  function fillGrammar(values = {}) {
    const it = item(textPick.value);
    if (!it) return;
    const he = it.lang === 'he';
    const selects = Object.entries(he ? HEBREW : GREEK).map(([key, [label, list]]) => field(tr(label),
      el('select', { dataset: { k: key } }, option('', tr('any')), ...list.map((v) => option(v, tr(v), values[key] === v)))));
    if (he) {
      selects.unshift(field(tr('Language'), el('select', { dataset: { k: 'language' } }, option('', tr('Hebrew and Aramaic')),
        ...[['Hebrew', tr('Hebrew only')], ['Aramaic', tr('Aramaic only')]].map(([v, l]) => option(v, l, values.language === v)))));
    }
    grammar.replaceChildren(...selects);
    const chosen = scope.value;
    const has = new Set(it.books);
    scope.replaceChildren(option('', he ? tr('the whole Old Testament') : tr('the whole New Testament')),
      el('optgroup', { label: tr('Groups') }, ...GROUPS[he ? 'he' : 'grc'].map(([v, label]) => option(`g:${v}`, tr(label), chosen === `g:${v}`))),
      el('optgroup', { label: tr('One book') }, ...books().filter((b) => has.has(b.id)).map((b) => option(b.id, b.name, chosen === b.id))));
  }

  function scopeBooks(it) {
    const v = scope.value;
    if (!v) return it.books;
    const group = v.startsWith('g:') && GROUPS[it.lang === 'he' ? 'he' : 'grc'].find((g) => g[0] === v.slice(2));
    return group ? group[2].filter((b) => it.books.includes(b)) : [v];
  }

  // What was typed in the lemma box: a Strong's number, or a dictionary form. Hebrew forms become the numbers that have
  // them (there can be several: words spelled alike).
  async function resolve(text, it, lemmas) {
    const id = parseStrongs(text);
    if (id) return { strongs: new Set([id.id]) };
    const key = wordKey(text);
    if (!key) return {};
    if (it.lang !== 'he') return { lemma: key };
    return { strongs: new Set(Object.entries(lemmas).filter(([, l]) => wordKey(l) === key).map(([k]) => k)) };
  }

  async function search() {
    const my = ++seq;
    const it = item(textPick.value);
    if (!it) return;
    const say = (t) => out.replaceChildren(el('p', { class: 'muted', role: 'status' }, t));
    say(tr('Searching…'));
    const lemmas = it.lang === 'he' ? await getLemmas('H') : null;
    const feats = Object.fromEntries([...grammar.querySelectorAll('select')].map((s) => [s.dataset.k, s.value]));
    const language = feats.language || '';
    delete feats.language;
    const q = { form: wordKey(form.value), feats, language, ...(await resolve(lemma.value, it, lemmas)) };
    let near = null;
    if (nearMode.value && nearWord.value.trim()) {
      near = { q: await resolve(nearWord.value, it, lemmas), not: nearMode.value === 'without', within: +nearDist.value || 0 };
      if (isEmpty(near.q)) return say(tr('The other word could not be read.'));
    }
    if (my !== seq) return undefined;
    if ((form.value.trim() && !q.form) || (lemma.value.trim() && !q.strongs && !q.lemma)) return say(tr('That word could not be read.'));
    if (isEmpty(q)) return say(tr('Give a lemma, a Strong’s number, a form, or some grammar to search for.'));
    if (q.strongs && !q.strongs.size) return say(tr('No Hebrew dictionary form “{0}” was found. Try a Strong’s number.', lemma.value.trim()));

    let wanted = scopeBooks(it);
    // The build's index says which books use a number, which saves loading the others.
    if (q.strongs && it.lang === 'he') {
      const refs = (await Promise.all([...q.strongs].map(getConcordance))).flat();
      const used = new Set(refs.filter(Boolean).map((r) => r.split('.')[0]));
      wanted = wanted.filter((b) => used.has(b));
    }
    const hits = []; // { b, c, v, verse, at: [word indexes] }
    const failed = [];
    // The first verses are listed as soon as a book has them; the counts need every book, and follow. The first book is
    // read alone, so that nothing else shares its download.
    const status = el('p', { class: 'muted', role: 'status' }, tr('Searching…'));
    const list = el('ul', { class: 'hits' });
    out.replaceChildren(status, list);
    const native = await getNative(it.id);
    let drawn = 0; // verses put in the list
    let drawing = Promise.resolve();
    const draw = () => {
      const next = hits.slice(drawn, PAGE);
      drawn += next.length;
      if (!next.length) return;
      drawing = drawing.then(async () => {
        const rows = await Promise.all(next.map((h) => row(it, native, h)));
        if (my === seq) list.append(...rows);
      });
    };
    for (let i = 0; i < wanted.length; i += i ? 6 : 1) {
      const n = i ? 6 : 1;
      const batch = await Promise.all(wanted.slice(i, i + n).map(async (b) => [b, await getBook(it.id, b)]));
      if (my !== seq) return undefined;
      for (const [b, book] of batch) {
        if (!book) { failed.push(b); continue; }
        for (const [c, ch] of chaptersOf(book)) {
          ch.forEach((verse, v) => {
            const at = matchVerse(verse, q, it.lang, near);
            if (at.length) hits.push({ b, c, v: v + 1, verse, at });
          });
        }
      }
      status.textContent = tr('Searching… {0} of {1} books', Math.min(i + n, wanted.length), wanted.length);
      draw();
    }
    await drawing;
    if (my !== seq) return undefined;
    return report(my, it, hits, { lemmas, failed, label: describeQuery(q, near), list, drawn });
  }

  function describeQuery(q, near) {
    const bits = [
      lemma.value.trim() && tr('lemma {0}', lemma.value.trim()), form.value.trim() && tr('form {0}', form.value.trim()), tr(q.language),
      Object.values(q.feats).filter(Boolean).map((v) => tr(v)).join(' '),
      near && (near.within
        ? (near.not ? trn(near.within, 'without {1} within {0} word', 'without {1} within {0} words', near.within, nearWord.value.trim())
          : trn(near.within, 'with {1} within {0} word', 'with {1} within {0} words', near.within, nearWord.value.trim()))
        : tr(near.not ? msg('without {0} in the verse') : msg('with {0} in the verse'), nearWord.value.trim())),
    ];
    return bits.filter(Boolean).join(', ');
  }

  // The English words that stand for the matched words, verse by verse. Each number's whole King James usage list is
  // read; for a noun, verb or adjective the helper words in it ("be", "to") do not count.
  async function renderings(it, hits) {
    if (!item(RENDER_TEXT)) return null;
    const content = new Map(); // number -> is it (in this search) a noun, verb or adjective
    for (const h of hits) {
      for (const i of h.at) {
        const main = decode(h.verse[i][3], it.lang)?.parts.some((p) => ['noun', 'verb', 'adjective'].includes(p.pos));
        for (const id of (h.verse[i][2] || '').split(' ').filter(Boolean)) content.set(id, main);
      }
    }
    const [entries, english] = await Promise.all([
      Promise.all([...content.keys()].map(async (id) => [id, usageHeads((await getStrongs(id))?.use, content.get(id))])),
      Promise.all([...new Set(hits.map((h) => h.b))].map(async (b) => [b, await getBook(RENDER_TEXT, b)]))]);
    const gl = Object.fromEntries(entries.map(([id, [primary, weak]]) => [id, ['', '', primary, weak]]));
    const text = Object.fromEntries(english);
    for (const h of hits) {
      const s = plain(chapterOf(text[h.b], h.c)?.[h.v - 1]);
      // only the matched words are paired, so that other words cannot take theirs
      const all = contextGlosses(h.at.map((i) => h.verse[i]), gl, s);
      h.words = all.map((x) => (x.ctx ? { w: x.g, at: x.at } : null));
    }
    return true;
  }

  function marked(text, spans, attrs) {
    const node = el('span', attrs);
    let end = 0;
    for (const [a, z] of spans) { node.append(text.slice(end, a), el('mark', {}, text.slice(a, z))); end = z; }
    node.append(text.slice(end));
    return node;
  }
  async function row(it, native, h) {
    const trans = item(transPick.value);
    const [book, tn] = await Promise.all([trans ? getBook(trans.id, h.b) : null, trans ? getNative(trans.id) : {}]);
    const s = plain(chapterOf(book, h.c)?.[h.v - 1]);
    // only the text the renderings were read from can have them marked
    const at = trans?.id === RENDER_TEXT && h.words ? new Set(h.words.filter(Boolean).map((w) => w.at)) : new Set();
    const spans = [...s.matchAll(ENGLISH_WORD)].flatMap((m, i) => (at.has(i) ? [[m.index, m.index + m[0].length]] : []));
    const own = ownNumbers(tn, h.b, h.c, h.v);
    return el('li', {},
      el('button', { class: 'link', type: 'button', onclick: () => ctx.goto({ b: h.b, c: h.c, v: h.v }) }, numbered(native, h)),
      ' ', marked(plain(h.verse), tokenRanges(h.verse, ((set) => (t) => set.has(t))(new Set(h.at.map((i) => h.verse[i])))), { class: 'rt orig-line', translate: 'no', lang: htmlLang(it), dir: isRtl(it.lang, it.script) ? 'rtl' : 'ltr' }),
      el('span', { class: 'hit' }, el('span', { class: 'tag' }, trans ? `${trans.short}${own ? ` ${own}` : ''}` : ''), s ? marked(s, spans, { class: 'rt', translate: 'no', lang: htmlLang(trans), dir: textDir(isRtl(trans.lang, trans.script)) }) : el('span', { class: 'muted' }, tr('(not in this text)'))),
      el('span', { class: 'hit muted' }, ...h.at.flatMap((i, k) => [k ? '; ' : '', el('span', { translate: 'no' }, h.verse[i][0].replace(/^[^\p{L}]+|[^\p{L}\p{M}’]+$/gu, '')), `: ${describe(h.verse[i][3], it.lang)}`])));
  }
  async function report(my, it, hits, { lemmas, failed, label, list, drawn }) {
    const total = hits.reduce((n, h) => n + h.at.length, 0);
    const where = scope.selectedOptions[0]?.textContent || '';
    const summary = el('p', { class: 'summary', role: 'status', tabindex: -1 },
      tr('{0} in {1}, {2}, {3}: {4}.', trn(total, '{0} occurrence', '{0} occurrences', count(total)), trn(hits.length, '{0} verse', '{0} verses', count(hits.length)), where, it.short, label));
    const warn = failed.length ? el('p', { class: 'note' }, trn(failed.length, '{0} books could not be loaded, so the counts are incomplete.', '{0} books could not be loaded, so the counts are incomplete.', failed.length)) : '';
    if (!total) { out.replaceChildren(summary, warn); return; }
    const byBook = el('div', {});
    const byWord = el('div', {}, el('p', { class: 'muted' }, tr('Working out English renderings…')));
    const tools = el('div', { class: 'row' });
    const more = el('div', { class: 'row' });
    out.replaceChildren(summary, warn, byBook, byWord, tools, list, more);
    const native = await getNative(it.id);
    if (my !== seq) return;

    const only = { b: '', w: '' };
    let shown = drawn; // the rows already in the list, from the search
    let groups = null; // rendering key -> { label, n }
    const keyOf = (w) => (w ? w.w.toLowerCase().replace(/(’s|'s)$/, '') : NONE);
    // the hits under the chosen book and rendering, each with only the matched words that belong
    const chosen = () => hits.flatMap((h) => {
      if (only.b && h.b !== only.b) return [];
      if (!only.w) return [h];
      const keep = h.at.map((_, k) => k).filter((k) => keyOf(h.words[k]) === only.w);
      return keep.length ? [{ ...h, at: keep.map((k) => h.at[k]), words: keep.map((k) => h.words[k]) }] : [];
    });

    async function page() {
      const all = chosen();
      const next = all.slice(shown, shown + PAGE);
      shown += next.length;
      const rows = await Promise.all(next.map((h) => row(it, native, h)));
      if (my !== seq) return;
      list.append(...rows);
      foot(all);
    }
    function foot(all) {
      more.replaceChildren(...(all.length > shown ? [el('button', { class: 'btn', type: 'button', onclick: page }, tr('Show {0} more of {1} verses', count(Math.min(PAGE, all.length - shown)), count(all.length - shown)))] : []));
    }
    function redraw() {
      shown = 0;
      list.replaceChildren();
      paintCounts();
      paintTools();
      page();
    }
    function buttons(entries, key) {
      return el('div', { class: 'bookcounts' }, ...[['', tr('All')], ...entries].map(([v, text]) => el('button', {
        class: 'btn', type: 'button', 'aria-pressed': String(only[key] === v), onclick: () => { only[key] = v; redraw(); },
      }, text)));
    }
    const openState = { b: false, w: false };
    function disclosure(key, title, entries) {
      const d = el('details', { class: 'bybook', open: openState[key] }, el('summary', {}, title), buttons(entries, key));
      d.addEventListener('toggle', () => { openState[key] = d.open; });
      return d;
    }
    function paintCounts() {
      const per = new Map();
      for (const h of hits) per.set(h.b, (per.get(h.b) || 0) + h.at.length);
      byBook.replaceChildren(disclosure('b', trn(per.size, 'Occurrences by book ({0} book)', 'Occurrences by book ({0} books)', per.size),
        [...per].map(([b, n]) => [b, `${bookOf(b)?.name || b} ${count(n)}`])));
      if (groups) {
        byWord.replaceChildren(
          disclosure('w', tr('Occurrences by English rendering (estimated, {0})', item(RENDER_TEXT).short),
            [...groups].sort((a, z) => z[1].n - a[1].n).map(([k, g]) => [k, `${tr(g.label)} ${count(g.n)}`])),
          el('p', { class: 'muted' }, tr('Renderings are matched by computer from the King James usage lists in Strong’s, one verse at a time. They are not a checked word alignment.')));
      }
    }
    function paintTools() {
      const rows = chosen();
      const n = rows.reduce((t, h) => t + h.at.length, 0);
      tools.replaceChildren(el('button', { class: 'btn', type: 'button', onclick: () => exportCsv(rows) }, trn(n, 'Export CSV ({0} rows)', 'Export CSV ({0} rows)', count(n))));
    }
    async function exportCsv(rows) {
      const trans = item(transPick.value);
      const [tn, ...loaded] = await Promise.all([trans ? getNative(trans.id) : {}, ...[...new Set(rows.map((h) => h.b))].map(async (b) => [b, trans ? await getBook(trans.id, b) : null])]);
      const text = Object.fromEntries(loaded);
      const L = it.lang === 'he' ? lemmas : null;
      const table = [[tr('Reference (English numbering)'), tr('Reference ({0} numbering)', it.short), ...msgs(['Book', 'Chapter', 'Verse', 'Word', 'Lemma', 'Strong’s', 'Parsing', 'Morphology code',
        'English rendering (estimated, KJV)', 'Original verse']).map((h) => tr(h)), tr('Translation ({0})', trans?.short || ''), ...msgs(['Translation numbering', 'Original edition', 'License', 'Data version']).map((h) => tr(h))]];
      for (const h of rows) {
        h.at.forEach((i, k) => {
          const t = h.verse[i];
          table.push([refLabel(h), ownNumbers(native, h.b, h.c, h.v) || `${h.c}:${h.v}`, bookOf(h.b)?.name || h.b, h.c, h.v, t[0], lemmaOf(t, it.lang, L), t[2] || '',
            describe(t[3], it.lang), t[3] || '', h.words?.[k]?.w || '', plain(h.verse), plain(chapterOf(text[h.b], h.c)?.[h.v - 1]), ownNumbers(tn, h.b, h.c, h.v) || `${h.c}:${h.v}`,
            it.name, it.license || '', manifest().build]);
        });
      }
      download(`concordance-${it.id}.csv`, csv(table));
    }

    paintCounts();
    paintTools();
    foot(chosen()); // the search has already listed the first verses
    summary.focus({ preventScroll: true });
    if (!(await renderings(it, hits)) || my !== seq) { byWord.replaceChildren(); return; }
    groups = new Map();
    for (const h of hits) {
      for (const w of h.words) {
        const g = groups.get(keyOf(w)) || groups.set(keyOf(w), { label: keyOf(w), n: 0 }).get(keyOf(w));
        g.n++;
      }
    }
    paintCounts();
    // the rows drawn before the renderings were known have no marks in the translation
    shown = 0;
    list.replaceChildren();
    page();
  }

  // Fill the form from elsewhere (a clicked word, a lexicon entry) and search.
  function run({ text, strongs, lemma: l, form: f, feats = {}, language }) {
    const lang = strongs ? (strongs[0] === 'H' ? 'he' : 'grc') : null;
    const fits = (id) => item(id)?.type === 'original' && (!lang || item(id).lang === lang);
    const id = fits(text) ? text : originals.find((o) => fits(o.id))?.id;
    if (!id) { out.replaceChildren(el('p', { class: 'muted' }, tr('No original-language text is installed for this.'))); return; }
    textPick.value = id;
    scope.value = '';
    fillGrammar({ ...feats, language });
    scope.value = '';
    lemma.value = l || strongs || '';
    form.value = f || '';
    nearMode.value = '';
    details.open = Object.values(feats).some(Boolean);
    search();
  }

  // the two Greek texts and the Hebrew
  if (originals.length) { fillGrammar(); out.replaceChildren(el('p', { class: 'muted' }, tr('Search the Hebrew, Aramaic and Greek: by dictionary form, exact form, or grammar, for example every aorist passive of a verb in Paul.'))); }
  return { node, run };
}
