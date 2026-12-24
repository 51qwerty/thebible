// Notes as a file to keep: plain text, a Word document (.docx) and the HTML that is printed to make a PDF.
// `list` is [{ ref: 'John 3:16', text }] in the order to write it. Private notes are never passed in.

import { tr } from './i18n.js';

export const asText = (list, date) => `${tr('My notes ({0})', date)}\n\n${list.map((n) => `${n.ref}\n${n.text}\n`).join('\n')}`;

// Characters that XML 1.0 does not allow are dropped.
const xml = (s) => String(s).replace(/[^\t\n\r\x20-퟿-�\u{10000}-\u{10FFFF}]/gu, '')
  .replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

const run = (text, props = '') => `<w:r>${props}<w:t xml:space="preserve">${xml(text)}</w:t></w:r>`;
const paragraph = (text, style) => `<w:p>${style ? `<w:pPr><w:pStyle w:val="${style}"/></w:pPr>` : ''}${String(text).split('\n').map((line) => run(line)).join('<w:r><w:br/></w:r>')}</w:p>`;
const heading = (id, name, level, size) => `<w:style w:type="paragraph" w:styleId="${id}"><w:name w:val="${name}"/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="${level}"/></w:pPr><w:rPr><w:b/><w:sz w:val="${size}"/></w:rPr></w:style>`;

const W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"';
const HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const TYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml';

export function docxParts(list, date) {
  const body = paragraph(tr('My notes ({0})', date), 'Heading1') + list.map((n) => paragraph(n.ref, 'Heading2') + n.text.split(/\n{2,}/).map((p) => paragraph(p)).join('')).join('');
  return {
    '[Content_Types].xml': `${HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="${TYPE}.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="${TYPE}.styles+xml"/></Types>`,
    '_rels/.rels': `${HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${REL}/officeDocument" Target="word/document.xml"/></Relationships>`,
    'word/_rels/document.xml.rels': `${HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${REL}/styles" Target="styles.xml"/></Relationships>`,
    'word/styles.xml': `${HEAD}<w:styles ${W}>${heading('Heading1', 'heading 1', 0, 32)}${heading('Heading2', 'heading 2', 1, 26)}</w:styles>`,
    'word/document.xml': `${HEAD}<w:document ${W}><w:body>${body}</w:body></w:document>`,
  };
}

// A .docx is a zip. The files are stored uncompressed, which needs only the CRC of each.
const CRC = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc32 = (bytes) => (bytes.reduce((c, b) => CRC[(c ^ b) & 255] ^ (c >>> 8), 0xFFFFFFFF) ^ 0xFFFFFFFF) >>> 0;
const le = (...fields) => fields.flatMap(([v, n]) => Array.from({ length: n }, (_, i) => (v >>> (8 * i)) & 255));

export function zip(files) {
  const enc = new TextEncoder();
  const parts = [];
  const central = [];
  let at = 0;
  for (const [name, text] of Object.entries(files)) {
    const n = enc.encode(name);
    const data = enc.encode(text);
    // version, flags (UTF-8 names), method (stored), time, date (1 Jan 1980), crc, sizes, name and extra lengths
    const common = le([20, 2], [0x0800, 2], [0, 2], [0, 2], [33, 2], [crc32(data), 4], [data.length, 4], [data.length, 4], [n.length, 2], [0, 2]);
    parts.push(new Uint8Array([...le([0x04034b50, 4]), ...common]), n, data);
    central.push(new Uint8Array([...le([0x02014b50, 4], [20, 2]), ...common, ...le([0, 2], [0, 2], [0, 2], [0, 4], [at, 4])]), n);
    at += 30 + n.length + data.length;
  }
  const size = central.reduce((s, p) => s + p.length, 0);
  const count = central.length / 2;
  const all = [...parts, ...central, new Uint8Array(le([0x06054b50, 4], [0, 2], [0, 2], [count, 2], [count, 2], [size, 4], [at, 4], [0, 2]))];
  const out = new Uint8Array(all.reduce((s, p) => s + p.length, 0));
  all.reduce((offset, p) => { out.set(p, offset); return offset + p.length; }, 0);
  return out;
}

export const asDocx = (list, date) => zip(docxParts(list, date));
