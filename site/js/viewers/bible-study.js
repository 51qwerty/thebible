// Study features of the Bible pane: what a tapped original word carries, Aramaic and apparatus marks, the source's own
// headings and footnotes, citations, and the interlinear as a table. bible.js calls these from a few places.
import { el, copy } from '../core/dom.js';
import { manifest, item, getGlosses, getLemmas, getChapter, getNative, getExtra, originalFor } from '../core/data.js';
import { fmtRef, bookOf } from '../core/refs.js';
import { isTokens, plain, quote } from '../core/text.js';
import { contextGlosses } from '../core/align.js';
import { describe, isAramaic } from '../core/morph.js';
import { translit } from '../core/translit.js';
import { baseLang } from '../core/lang.js';
import { STYLES, citation, numbered, ownNumbers, refLabel, isShorterEnding, csv, download, copyTable } from '../core/cite.js';
import { bareWord } from './parsing.js';

// ---- words of the Hebrew and Greek -------------------------------------------------------------------------------------
// data- attributes of an original word: morphology code, and its lemma (Greek) or margin reading (Hebrew).
export const wordData = (t) => ({ ...(t[3] ? { m: t[3] } : {}), ...(t[4] ? { lm: t[4] } : {}) });
// The same, as fields of the 'word' event.
export const wordDetail = (w, lang) => ({ morph: w.dataset.m || null, [lang === 'he' ? 'qere' : 'lemma']: w.dataset.lm || null });
export const cellTitle = (t, lang) => [describe(t[3], lang), lang === 'he' ? t[4] : t[4] && `lemma ${t[4]}`].filter(Boolean).join('\n');
// Greek codes can begin with "A" too (adjective), so only a Hebrew text is asked.
export const aramaicClass = (t, lang) => (lang === 'he' && isAramaic(t[3]) ? ' aramaic' : '');
export function aramaicTag(v, lang) {
  if (lang !== 'he' || !isTokens(v)) return null;
  const n = v.filter((t) => isAramaic(t[3])).length;
  return n ? el('span', { class: 'arc', title: 'Written in Aramaic, not Hebrew' }, n === v.length ? 'Aramaic' : 'Aramaic in part') : null;
}

// ---- verse numbers ----------------------------------------------------------------------------------------------------
export const numberLabel = (b, c, n) => (isShorterEnding({ b, c, v: n }) ? 'alt' : n);
export const numberName = (b, c, n) => (isShorterEnding({ b, c, v: n }) ? 'Shorter ending of Mark' : `Verse ${n}`);
export const endingHeading = (b, c, n) => (isShorterEnding({ b, c, v: n })
  ? el('p', { class: 'shead' }, 'Shorter ending of Mark, printed by this edition as an alternative to verses 9–20') : null);
export const hitLabel = (r) => refLabel(r);
export const hitNumber = (natives, id, r) => {
  const own = ownNumbers(natives[id], r.b, r.c, r.v);
  return own ? el('span', { class: 'nat', title: `Numbered ${own} in ${item(id).name}` }, `[${item(id).short} ${own}]`) : null;
};

// ---- apparatus signs ----------------------------------------------------------------------------------------------------
const SIGNS = [
  [/⸀/, '⸀', 'The editions the SBL compares differ at the word that follows.'],
  [/⸁/, '⸁', 'A second such word in the same verse.'],
  [/[⸂⸃]/, '⸂ ⸃', 'The editions differ in the words between these signs.'],
  [/[⸄⸅]/, '⸄ ⸅', 'A second such phrase in the same verse.'],
  [/⟦|⟧|\[\[|\]\]/, '⟦ ⟧ [[ ]]', 'A passage the editors do not regard as part of the original text, such as John 7:53–8:11.'],
  [/(^|[^[])\[($|[^[])|(^|[^\]])\]($|[^\]])/, '[ ]', 'Words the editors regard as doubtful.'],
];
export function signsLegend(rows) {
  const found = new Set();
  let apparatus = false;
  for (const r of rows) {
    if (r.it.type !== 'original' || baseLang(r.it.lang) !== 'grc') continue;
    for (const v of r.v) {
      for (const t of isTokens(v) ? v : []) {
        for (const s of SIGNS) if (s[0].test(t[0])) { found.add(s); apparatus ||= /[⸀-⸅]/.test(s[1]); }
      }
    }
  }
  if (!found.size) return null;
  return el('details', { class: 'signs' }, el('summary', {}, 'Signs in the Greek text'),
    el('dl', { class: 'cmp-signs' }, ...SIGNS.filter((s) => found.has(s)).flatMap(([, sign, what]) => [el('dt', {}, sign), el('dd', {}, what)])),
    apparatus ? el('p', { class: 'muted' }, 'The apparatus itself, which says what each edition reads, is not included here. It is published at ',
      el('a', { href: 'https://sblgnt.com/', target: '_blank', rel: 'noopener noreferrer' }, 'sblgnt.com'), '.') : null);
}

// ---- headings, psalm titles, footnotes and added words from a text's source file -------------------------------------
export const loadExtras = async (rows, b) => Object.fromEntries(await Promise.all(rows.map(async (r) => [r.id, await getExtra(r.id, b)])));
export const suppliedWords = (extras, id, c, n) => extras?.[id]?.a?.[`${c}.${n}`] || null;
// Above a verse: the section heading (from the first text that has one) and, above verse 1, each text's psalm title.
export function headingsFor(extras, rows, c, n) {
  const out = [];
  const head = rows.find((r) => extras[r.id]?.h?.[`${c}.${n}`]);
  if (head) out.push(el('h3', { class: 'shead' }, extras[head.id].h[`${c}.${n}`].join(' · '), rows.length > 1 ? el('span', { class: 'tag' }, ` ${head.it.short}`) : null));
  if (n === 1) {
    for (const r of rows) {
      const title = extras[r.id]?.t?.[c];
      if (title) out.push(el('p', { class: 'ptitle' }, rows.length > 1 ? el('span', { class: 'tag' }, r.it.short) : null, el('span', { translate: 'no' }, title)));
    }
  }
  return out;
}
export function footnotes(extras, id, c, n) {
  const notes = extras?.[id]?.f?.[`${c}.${n}`];
  if (!notes) return [];
  return notes.flatMap((text, i) => {
    const body = el('span', { class: 'fntext', hidden: true }, text);
    const btn = el('button', { class: 'fn', type: 'button', 'aria-expanded': false, 'aria-label': `Translators’ footnote ${i + 1}`, title: text, onclick: () => {
      body.hidden = !body.hidden;
      btn.setAttribute('aria-expanded', String(!body.hidden));
    } }, notes.length > 1 ? `†${i + 1}` : '†');
    return [btn, body];
  });
}

// ---- citations -------------------------------------------------------------------------------------------------------------
const span = (p, from, to) => ({ b: p.b, c: p.c, v: from, ve: to > from ? to : undefined });
// "Psalms 51:3 [ET 51:1]" where the edition numbers the verse differently, the usual reference otherwise.
export const quoteRef = (native, p, from, to) => (ownNumbers(native, p.b, p.c, from, to) || isShorterEnding({ ...p, v: from })
  ? numbered(native, span(p, from, to)) : fmtRef(span(p, from, to)));

// Menu entries: SBL and Chicago form, for the pane's first text and for all of them.
export function citeEntries({ p, from, to, texts, natives, link }) {
  const make = (style, list) => {
    const quotes = list.map((r) => {
      const q = quote(r.v, from, to);
      return q && { it: r.it, text: q.text, ref: span(p, q.from, q.to), native: natives[r.id] };
    }).filter(Boolean);
    return citation(style, quotes, { version: manifest().build, url: link(span(p, from, to)) });
  };
  const has = texts.filter((r) => quote(r.v, from, to));
  return STYLES.flatMap(([style, label]) => [
    [`${label}: ${has[0]?.it.short}`, () => copy(make(style, [has[0]]), 'Citation copied')],
    ...(has.length > 1 ? [[`${label}: all ${has.length} texts`, () => copy(make(style, has), 'Citation copied')]] : []),
  ]);
}

// ---- interlinear table -----------------------------------------------------------------------------------------------------
const HEAD = ['Reference', 'Word', 'Transliteration', 'Lemma', 'Strong’s', 'Parsing', 'Gloss'];
async function interlinear(o, p, from, to, english) {
  const lang = o.it.lang;
  const [gl, lemmas, native] = await Promise.all([getGlosses(lang === 'he' ? 'H' : 'G'), lang === 'he' ? getLemmas('H') : {}, getNative(o.it.id)]);
  const rows = [HEAD];
  for (let n = from; n <= to; n++) {
    const v = o.v[n - 1];
    if (!isTokens(v)) continue;
    const glosses = contextGlosses(v, gl, plain(english[n - 1] || ''));
    const ref = numbered(native, { b: p.b, c: p.c, v: n });
    v.forEach((t, i) => rows.push([ref, t[0], translit(bareWord(t[0]), lang), lang === 'he' ? lemmas[(t[2] || '').split(' ')[0]] || '' : t[4] || '', t[2] || '', describe(t[3], lang), glosses[i].g]));
  }
  return rows;
}

// Menu entries to copy or save the words of the verse, the selected verses or the chapter. null when there is no Hebrew
// or Greek for the book. `rows` are the texts on screen.
export function interlinearEntries({ p, verse, range, rows }) {
  const shown = rows.find((r) => r.it.type === 'original' && r.v.some(isTokens));
  const fallback = !shown && originalFor(p.b);
  if (!shown && !fallback) return null;
  const load = async () => shown || { it: fallback, v: await getChapter(fallback.id, p.b, p.c) };
  const build = async (from, to) => {
    const o = await load();
    const en = rows.find((r) => r.it.type !== 'original' && baseLang(r.it.lang) === 'en' && r.v.length);
    const table = await interlinear(o, p, from, Math.min(to ?? o.v.length, o.v.length), en ? en.v : await getChapter('kjv', p.b, p.c));
    const caption = `${bookOf(p.b)?.name || p.b} ${p.c}${from === to ? `:${from}` : to ? `:${from}-${to}` : ''}, ${o.it.name}. ${(o.it.attribution || o.it.license || '').replace(/\.$/, '')}. Glosses are matched by computer.`;
    return { rows: table, caption };
  };
  const run = async (from, to, save) => {
    if (!save) return copyTable(build(from, to));
    const { rows: table, caption } = await build(from, to);
    return download(`interlinear-${p.b}-${p.c}${to ? `-${from}${to > from ? `-${to}` : ''}` : ''}.csv`, csv([...table, [], [caption]]));
  };
  const spans = [['this verse', verse, verse], range ? [`verses ${range[0]}–${range[1]}`, ...range] : null, ['the chapter', 1, null]].filter(Boolean);
  return [false, true].flatMap((save) => spans.map(([what, a, z]) => [`${save ? 'Save CSV of' : 'Copy table of'} ${what}`, () => run(a, z, save)]));
}
