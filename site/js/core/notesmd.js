// The Markdown of the translators' and study notes (scripts/studynotes.py stores it as the source wrote it), and what
// its links point at. No DOM here, so tests/notes.test.mjs can run it.

import { tr } from './i18n.js';

// USFM book codes (as the unfoldingWord links write them) in the order of the OSIS ids below.
const USFM = 'gen exo lev num deu jos jdg rut 1sa 2sa 1ki 2ki 1ch 2ch ezr neh est job psa pro ecc sng isa jer lam ezk dan hos jol amo oba jon mic nam hab zep hag zec mal mat mrk luk jhn act rom 1co 2co gal eph php col 1th 2th 1ti 2ti tit phm heb jas 1pe 2pe 1jn 2jn 3jn jud rev'.split(' ');
const OSIS = 'Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev'.split(' ');

const INLINE = /\*\*([\s\S]+?)\*\*|\*(?!\s)([^*]+?)\*|\[\[([^\]]+)\]\]|!\[([^\]]*)\]\(([^)]*)\)|\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(([^)]*)\)|<(sup|u)>([\s\S]*?)<\/\8>|<br\s*\/?>/g;

// [string | ['b'|'i'|'sup'|'u', children] | ['a', url, children] | ['br']]
export function inline(text) {
  const out = [];
  let at = 0;
  for (const m of String(text).matchAll(INLINE)) {
    if (m.index > at) out.push(text.slice(at, m.index));
    at = m.index + m[0].length;
    if (m[1] !== undefined) out.push(['b', inline(m[1])]);
    else if (m[2] !== undefined) out.push(['i', inline(m[2])]);
    else if (m[3] !== undefined) out.push(['a', m[3], []]); // [[rc://...]]: the link is all there is
    else if (m[5] !== undefined) out.push(['a', m[5], [m[4] || tr('Picture (on unfoldingWord’s server)')]]);
    else if (m[7] !== undefined) out.push(['a', m[7], inline(m[6])]);
    else if (m[8] !== undefined) out.push([m[8], inline(m[9])]);
    else out.push(['br']);
  }
  if (at < text.length) out.push(text.slice(at));
  return out;
}

const ITEM = /^(\s*)(?:([*+-])|(\d+)[.)])\s+(.*)$/;
const cells = (line) => line.trim().replace(/^\||\|$/g, '').split('|').map((c) => inline(c.trim()));

// Blocks: ['h', level, inline] | ['p', inline] | ['q', inline] | ['list', ordered, [{ kids: inline, sub: [list blocks] }], start]
// | ['table', [rows of cells]]
export function blocks(text) {
  const lines = String(text).split('\n');
  const out = [];
  let para = [];
  let lists = []; // open lists, outermost first: { indent, node }
  const flush = () => { if (para.length) out.push(['p', inline(para.join(' '))]); para = []; };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const item = ITEM.exec(line);
    const head = /^\s*(#{1,6})\s*(.*?)\s*#*\s*$/.exec(line);
    if (item) {
      flush();
      const indent = item[1].length;
      const ordered = item[3] !== undefined;
      while (lists.length && lists.at(-1).indent > indent) lists.pop();
      let top = lists.at(-1);
      if (!top || top.indent < indent || top.node[1] !== ordered) {
        if (top && top.indent === indent) lists.pop();
        const node = ['list', ordered, [], ordered ? +item[3] : 1];
        const parent = lists.at(-1);
        if (parent) parent.node[2].at(-1).sub.push(node); else out.push(node);
        top = { indent, node };
        lists.push(top);
      }
      top.node[2].push({ text: item[4], sub: [] });
    } else if (head) {
      flush(); lists = [];
      out.push(['h', head[1].length, inline(head[2])]);
    } else if (/^\s*>/.test(line)) {
      flush(); lists = [];
      const quote = line.replace(/^\s*>\s?/, '');
      if (out.at(-1)?.[0] === 'q' && /^\s*>/.test(lines[i - 1] || '')) out.at(-1)[1].push(['br'], ...inline(quote));
      else out.push(['q', inline(quote)]);
    } else if (/^\s*\|/.test(line)) {
      flush(); lists = [];
      const rows = [];
      for (; i < lines.length && /^\s*\|/.test(lines[i]); i++) if (!/^[\s|:-]+$/.test(lines[i])) rows.push(cells(lines[i]));
      i--;
      out.push(['table', rows]);
    } else if (!line.trim()) {
      flush(); // a blank line inside a list does not end it
    } else if (lists.length && /^\s/.test(line)) {
      lists.at(-1).node[2].at(-1).text += ` ${line.trim()}`;
    } else {
      lists = [];
      para.push(line.trim());
    }
  }
  flush();
  const finish = (list) => {
    for (const it of list[2]) { it.kids = inline(it.text); delete it.text; it.sub.forEach(finish); }
  };
  out.filter((b) => b[0] === 'list').forEach(finish);
  return out;
}

// What a link in a note or article leads to. `from` is { b, c } for a note, or { article: 'translate/figs-x' }.
export function target(url, from = {}) {
  const u = String(url).trim();
  if (/^https?:\/\/./i.test(u)) return { url: u };
  const verse = /^bible:(\w+)\.(\d+)\.(\d+)(?:-(\d+)\.(\d+))?$/.exec(u); // Biblica's notes (scripts/studynotes.py)
  if (verse) return { ref: { b: verse[1], c: +verse[2], v: +verse[3], ...(verse[4] === verse[2] ? { ve: +verse[5] } : {}) } };
  const term = /^dict:([\w-]+)\/([a-z0-9]+)$/.exec(u);
  if (term) return { dict: term[1], word: term[2] };
  const rc = /^rc:\/\/[^/]*\/ta\/man\/(\w+)\/\s*([\w-]+)/.exec(u);
  if (rc) return { article: `${rc[1]}/${rc[2].toLowerCase()}` };
  if (u.startsWith('rc:')) return null; // unfoldingWord works that are not on this site
  if (from.article) {
    const m = /^(?:\.\.\/(?:\.\.\/(\w+)\/)?)?([\w-]+)\/01\.md$/.exec(u);
    return m ? { article: `${m[1] || from.article.split('/')[0]}/${m[2]}` } : null;
  }
  const parts = u.replace(/\.?md\.?$|\.md\b.*$/, '').replace(/\.$/, '').split('/').filter((p) => p && p !== '.' && p !== '..');
  let b = from.b;
  if (parts.length && !/^(\d+|intro|front)$/i.test(parts[0])) {
    const i = USFM.indexOf(parts.shift().toLowerCase());
    if (i < 0) return null;
    b = OSIS[i];
  }
  const nums = parts.filter((p) => /^\d+$/.test(p)).map(Number);
  if (!b) return null;
  if (parts[0] === 'front') return { ref: { b, c: 1 } };
  if (parts.at(-1) === 'intro') return nums.length ? { ref: { b, c: nums[0] } } : null;
  if (nums.length === 2 && parts.length === 2) return { ref: { b, c: nums[0], v: nums[1] } };
  if (nums.length === 1 && parts.length === 1) return u.startsWith('./') ? { ref: { b, c: from.c, v: nums[0] } } : { ref: { b, c: nums[0] } };
  return null;
}

// The entries of one book's notes that belong to chapter c, or to verse v of it: [{ entry, chapter }] in reading order.
export function entriesFor(data, c, v) {
  const out = [];
  for (const [key, list] of Object.entries(data?.c || {})) {
    const chapter = +key;
    if (chapter > c) continue;
    for (const entry of list) {
      const end = entry.ec || chapter;
      if (end < c) continue;
      if (v) {
        if (entry.v === undefined) continue;
        const from = chapter < c ? 1 : entry.v;
        const to = end > c ? Infinity : entry.ve || entry.v;
        if (!((v >= from && v <= to) || (chapter === c && entry.also?.includes(v)))) continue;
      }
      out.push({ entry, chapter });
    }
  }
  const order = (x) => x.chapter * 1000 + (x.entry.v ?? 0);
  return out.sort((a, z) => order(a) - order(z)); // stable: the source's order within a verse
}

export function heading(entry, chapter, c) {
  if (entry.v === undefined) return tr('Chapter introduction');
  if (entry.title) return tr('Psalm title');
  if (entry.ec) return `${chapter}:${entry.v}–${entry.ec}:${entry.ve}`;
  const where = chapter === c ? '' : `${chapter}:`;
  if (entry.also) return tr('Verses {0}', `${where}${[entry.v, ...entry.also].join(', ')}`);
  return entry.ve ? tr('Verses {0}', `${where}${entry.v}–${entry.ve}`) : tr('Verse {0}', `${where}${entry.v}`);
}
