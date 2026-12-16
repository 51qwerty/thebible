// Groups of parallel passages (scripts/parallels.py) that hold a verse.
// groups: [[{ r: ['Gen.1.27', 'Gen.5.2-Gen.5.3'] }, ...], ...]; at: { b, c, v }.
import { parseOsis } from './refs.js';

const covers = (ref, at) => {
  const r = parseOsis(ref);
  const n = at.c * 1000 + at.v;
  return r.b === at.b && n >= r.c * 1000 + r.v && n <= (r.ec || r.c) * 1000 + (r.ve || r.v);
};

// For each such group, in the source's order: the group's references that hold the verse, and the others.
export function parallelsFor(groups, at) {
  const found = [];
  for (const group of groups) {
    const refs = [...new Set(group.flatMap((m) => m.r))];
    const here = refs.filter((r) => covers(r, at));
    const others = refs.filter((r) => !here.includes(r));
    if (here.length && others.length) found.push({ here, others });
  }
  return found;
}
