// A verse is either a string or a list of tokens [text, post, strongs, morph, lemma].
export const WORD = /([\p{L}\p{M}][\p{L}\p{M}’'-]*)/u;
export const MAQAF = '\u05be';
export const isTokens = (v) => Array.isArray(v);
export const plain = (v) => (isTokens(v)
  ? v.map((t) => t[0] + (t[1] || '') + (t[1] && t[1].endsWith(MAQAF) ? '' : ' ')).join('').trim()
  : v || '');
