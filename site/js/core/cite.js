// References as they should be quoted: the other numbering of an edition, SBL and Chicago forms, CSV and clipboard.
import { bookOf, fmtRef } from './refs.js';
import { toast } from './dom.js';
import { tr } from './i18n.js';

// ---- verse numbers -------------------------------------------------------------------------------------------------------
// Nestle 1904 prints the shorter ending of Mark under its own number; no edition calls it verse 99.
export const isShorterEnding = (r) => r.b === 'Mark' && r.c === 16 && r.v === 99;
export const refLabel = (r) => (isShorterEnding(r) ? tr('{0} 16, shorter ending', bookOf(r.b)?.name || r.b) : fmtRef(r));

// The numbers that verses `from` to `to` of a chapter have in an edition's own numbering ("51:3–4"), or null when they
// are the same as the English ones the site uses. `native` is getNative(): { 'Ps.51.1': '51:3' }.
export function ownNumbers(native, b, c, from, to = from) {
  const labels = [];
  let differs = false;
  for (let n = from; n <= to; n++) {
    const own = native?.[`${b}.${c}.${n}`];
    if (own) differs = true;
    labels.push(own || `${c}:${n}`);
  }
  if (!differs) return null;
  const first = labels[0].split('–')[0];
  const last = labels.at(-1).split('–').at(-1);
  const end = last.includes(':') ? last : `${labels.at(-1).split(':')[0]}:${last}`;
  if (end === first) return first;
  return `${first}–${end.split(':')[0] === first.split(':')[0] ? end.split(':')[1] : end}`;
}

const span = (c, v, ve) => `${c}:${v}${ve && ve > v ? `–${ve}` : ''}`;
// "Psalms 51:3 [ET 51:1]": the edition's own number first, then the English one.
export function numbered(native, r, bookName = bookOf(r.b)?.name || r.b) {
  if (isShorterEnding(r)) return refLabel(r);
  const own = ownNumbers(native, r.b, r.c, r.v, r.ve || r.v);
  const english = span(r.c, r.v, r.ve);
  return own ? `${bookName} ${own} [ET ${english}]` : `${bookName} ${english}`;
}

// ---- SBL and Chicago --------------------------------------------------------------------------------------------------
const IDS = 'Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev Tob Jdt Wis Sir Bar 1Macc 2Macc 3Macc 4Macc 1Esd 2Esd AddEsth EpJer PrAzar Sus Bel PrMan'.split(' ');
const table = (list) => Object.fromEntries(list.split('|').map((a, i) => [IDS[i], a]));
const ABBR = {
  sbl: table('Gen|Exod|Lev|Num|Deut|Josh|Judg|Ruth|1 Sam|2 Sam|1 Kgs|2 Kgs|1 Chr|2 Chr|Ezra|Neh|Esth|Job|Ps|Prov|Eccl|Song|Isa|Jer|Lam|Ezek|Dan|Hos|Joel|Amos|Obad|Jonah|Mic|Nah|Hab|Zeph|Hag|Zech|Mal|Matt|Mark|Luke|John|Acts|Rom|1 Cor|2 Cor|Gal|Eph|Phil|Col|1 Thess|2 Thess|1 Tim|2 Tim|Titus|Phlm|Heb|Jas|1 Pet|2 Pet|1 John|2 John|3 John|Jude|Rev|Tob|Jdt|Wis|Sir|Bar|1 Macc|2 Macc|3 Macc|4 Macc|1 Esd|2 Esd|Add Esth|Ep Jer|Pr Azar|Sus|Bel|Pr Man'),
  chicago: table('Gen.|Exod.|Lev.|Num.|Deut.|Josh.|Judg.|Ruth|1 Sam.|2 Sam.|1 Kings|2 Kings|1 Chron.|2 Chron.|Ezra|Neh.|Esther|Job|Ps.|Prov.|Eccles.|Song of Sol.|Isa.|Jer.|Lam.|Ezek.|Dan.|Hosea|Joel|Amos|Obad.|Jon.|Mic.|Nah.|Hab.|Zeph.|Hag.|Zech.|Mal.|Matt.|Mark|Luke|John|Acts|Rom.|1 Cor.|2 Cor.|Gal.|Eph.|Phil.|Col.|1 Thess.|2 Thess.|1 Tim.|2 Tim.|Titus|Philem.|Heb.|James|1 Pet.|2 Pet.|1 John|2 John|3 John|Jude|Rev.|Tob.|Jth.|Wisd. of Sol.|Ecclus.|Bar.|1 Macc.|2 Macc.|3 Macc.|4 Macc.|1 Esd.|2 Esd.|Add. Esth.|Ep. Jer.|Pr. of Azar.|Sus.|Bel and Dragon|Pr. of Man.'),
};
export const STYLES = [['sbl', 'SBL'], ['chicago', 'Chicago']];
export const abbr = (style, b) => ABBR[style][b] || bookOf(b)?.en || bookOf(b)?.name || b;

const today = () => new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });

// What is known about an edition, from its own record: nothing here is filled in from elsewhere.
export function sourceLine(it, { version, url } = {}) {
  const bits = [
    `${it.name}${it.year && !it.name.includes(String(it.year)) ? ` (${it.year})` : ''}`,
    it.translators ? `Translators: ${it.translators}` : null,
    it.attribution,
    it.license ? `License: ${it.license}` : null,
    it.source_url ? `Source: ${it.source_url}` : it.source ? `Source: ${it.source}` : null,
    version ? `Data version ${version}${it.h ? `, text ${it.h}` : ''}` : null,
    url ? `${url} (accessed ${today()})` : null,
  ].filter(Boolean);
  return bits.map((s) => String(s).replace(/\.$/, '')).join('. ') + '.';
}

// One quotation per text, then one line of sources per text. quotes: [{ it, text, ref: { b, c, v, ve }, native }]
export function citation(style, quotes, info) {
  const body = quotes.map((q) => `“${q.text}” (${numbered(q.native, q.ref, abbr(style, q.ref.b))} ${q.it.short})`);
  return [...body, '', ...quotes.map((q) => sourceLine(q.it, info))].join('\n');
}

export function lexiconCitation(style, { id, lemma, lexicon, version, url }) {
  const part = id[0] === 'H' ? 'Hebrew' : 'Greek';
  const main = style === 'sbl'
    ? `James Strong, “${lemma}” (${id}), The Exhaustive Concordance of the Bible (1890), ${part} dictionary.`
    : `James Strong, The Exhaustive Concordance of the Bible (1890), ${part} dictionary, s.v. “${lemma}” (${id}).`;
  return `${main}\nDigital text: ${lexicon.name}. License: ${lexicon.license}. Data version ${version}${url ? `. ${url}` : ''} (accessed ${today()}).`;
}

// ---- tables ----------------------------------------------------------------------------------------------------------------
// A cell that starts like a formula would be run by a spreadsheet: it is kept as text.
const safe = (s) => { const t = String(s ?? ''); return /^[=+\-@\t\r]/.test(t) ? `'${t}` : t; };
export const csv = (rows) => rows.map((r) => r.map((c) => `"${safe(c).replaceAll('"', '""')}"`).join(',')).join('\r\n') + '\r\n';
export const tsv = (rows) => rows.map((r) => r.map((c) => safe(c).replace(/[\t\r\n]+/g, ' ')).join('\t')).join('\n');
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const htmlTable = (rows, caption) => `<table border="1">${caption ? `<caption>${esc(caption)}</caption>` : ''}${rows.map((r, i) => `<tr>${r.map((c) => (i ? `<td>${esc(c)}</td>` : `<th>${esc(c)}</th>`)).join('')}</tr>`).join('')}</table>`;

export function download(name, text, type = 'text/csv') {
  const a = document.createElement('a');
  // the mark at the start tells spreadsheets that the file is UTF-8
  a.href = URL.createObjectURL(new Blob([type === 'text/csv' ? `﻿${text}` : text], { type: `${type};charset=utf-8` }));
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

// A table for a word processor, with tab-separated text for anything that cannot take a table. `table` is a promise of
// { rows, caption }: the clipboard is claimed at once, while the click still counts, and filled when the table is ready.
export async function copyTable(table) {
  const plainText = table.then(({ rows, caption }) => `${caption ? `${caption}\n` : ''}${tsv(rows)}`);
  try {
    await navigator.clipboard.write([new ClipboardItem({
      'text/html': table.then(({ rows, caption }) => new Blob([htmlTable(rows, caption)], { type: 'text/html' })),
      'text/plain': plainText.then((t) => new Blob([t], { type: 'text/plain' })),
    })]);
    toast(tr('Copied'));
  } catch {
    try { await navigator.clipboard.writeText(await plainText); toast(tr('Copied as text')); } catch { toast(tr('Copy is not available in this browser')); }
  }
}
