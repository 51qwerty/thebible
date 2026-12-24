// The who's who (scripts/people.py): pure helpers, kept apart from the page so they can be tested.
// An index row is [title, lookup id, verses, other names, father, first verse, sex, name]; a person's number is their row.

// The source numbers years as ISO 8601 does: 0 is 1 BC. Returns [year, isBC].
export function eraYear(iso) {
  const y = Number(iso);
  return y <= 0 ? [1 - y, true] : [y, false];
}

// Numbers of the people whose title, name or other names hold the search, those whose name starts with it first, then by
// the number of verses. Without a search: everyone, most named first. `only` (a Set) narrows it to those numbers.
export function findPeople(rows, query, fold, only = null) {
  const q = fold(query.trim());
  const rank = (n) => (fold(rows[n][7]) === q ? 0 : fold(rows[n][7]).startsWith(q) || fold(rows[n][0]).startsWith(q) ? 1 : 2);
  const found = rows.map((_, n) => n).filter((n) => (!only || only.has(n)) && (!q || fold(`${rows[n][0]}\n${rows[n][7]}\n${rows[n][3]}`).includes(q)));
  return found.sort((a, b) => (q ? rank(a) - rank(b) : 0) || rows[b][2] - rows[a][2] || a - b);
}

// The names that more than one person has: these need a word on who is meant.
export function sharedNames(rows) {
  const seen = new Set();
  const shared = new Set();
  for (const r of rows) { if (seen.has(r[7])) shared.add(r[7]); seen.add(r[7]); }
  return shared;
}

// The father, his father, and so on, as far as the data goes. `get` returns a person's record.
export async function fatherLine(n, get, max = 200) {
  const line = [];
  const seen = new Set([n]);
  let r = await get(n);
  while (r?.f?.length && line.length < max && !seen.has(r.f[0])) {
    const next = r.f[0];
    seen.add(next);
    line.push({ n: next, legal: r.lf?.[0] === next });
    r = await get(next);
  }
  return line;
}
