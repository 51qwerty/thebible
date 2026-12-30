// Which translators' notes (scripts/studynotes.py) are about the phrase a word of the Hebrew or Greek belongs to. A note
// quotes the words it explains; they are looked for in the verse as the open text has it, letter by letter, without
// accents, vowel points or punctuation. No DOM here, so tests/phrases.test.mjs can run it.

// The kinds of note worth a reader's tap, best first: figures of speech and idioms, then what joins one clause to the next
// and who a pronoun is. The others (names, passive forms, weights ...) mostly help translators, and stay in the notes pane.
const FIGURES = 'metaphor metonymy idiom rquestion synecdoche ellipsis parallelism personification doublet simile hyperbole euphemism merism hendiadys litotes irony exmetaphor doublenegatives'
  .split(' ').map((x) => `figs-${x}`).concat('translate-symaction');
const JOINS = /^(grammar-connect-|writing-pronouns$)/;
const kindOf = (entry) => /\/([\w-]+)\s*$/.exec(entry.sr || '')?.[1]?.toLowerCase() || '';
export function rank(entry) {
  const kind = kindOf(entry);
  return FIGURES.includes(kind) ? 1 : JOINS.test(kind) ? 2 : 0;
}
export const articleOf = (entry) => /\/man\/(\w+\/[\w-]+)\s*$/.exec(entry.sr || '')?.[1]?.toLowerCase() || null;

const letters = (s) => String(s).normalize('NFD').replace(/[^\p{L}]/gu, '').toLowerCase().replace(/ς/g, 'σ');

// The indexes of the verse's words that a note quotes, or null when the quotation is not in this text. tokens: [[text, ...]]
export function quoted(tokens, entry) {
  const parts = String(entry.q || '').split(/&|…|\.\.\./).map(letters).filter(Boolean);
  if (!parts.length || !parts.every((p) => /^[\p{sc=Greek}\p{sc=Hebrew}]+$/u.test(p))) return null;
  const starts = []; // where each word begins in the verse's letters
  let all = '';
  for (const t of tokens) { starts.push(all.length); all += letters(t[0]); }
  const ends = new Set([...starts.slice(1), all.length]);
  const greek = /\p{sc=Greek}/u.test(parts[0]);
  // The places a part stands at. Greek is quoted in whole words; Hebrew also without a prefix or suffix.
  const places = (p) => {
    const out = [];
    for (let i = all.indexOf(p); i >= 0; i = all.indexOf(p, i + 1)) out.push(i);
    const whole = out.filter((i) => starts.includes(i) && ends.has(i + p.length));
    return whole.length || greek ? whole : out;
  };
  const found = new Set();
  let from = 0;
  for (const [k, p] of parts.entries()) {
    const at = places(p).filter((i) => i >= from);
    const i = k ? at[0] : at[Math.max(0, (entry.o || 1) - 1)] ?? (at.length === 1 ? at[0] : undefined);
    if (i === undefined) return null;
    from = i + p.length;
    starts.forEach((s, n) => { if (s < from && (starts[n + 1] ?? all.length) > i) found.add(n); });
  }
  return found;
}

// The notes of a verse that quote one of the words `at` (a Set of indexes), the best first: the kind, then the shortest
// phrase. entries: from entriesFor() of notesmd.js. -> [{ entry, chapter, words }]
export function phrasesAt(entries, tokens, at) {
  return entries.flatMap((x) => {
    if (!rank(x.entry)) return [];
    const words = quoted(tokens, x.entry);
    return words && [...words].some((i) => at.has(i)) ? [{ ...x, words }] : [];
  }).sort((a, z) => rank(a.entry) - rank(z.entry) || a.words.size - z.words.size);
}
