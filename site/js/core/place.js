// Where the reader is: the verse at the top of a panel, going back to it, and the list of recent passages.
const RECENT = 8;

export const sameChapter = (a, b) => !!a && !!b && a.b === b.b && a.c === b.c;
export const samePassage = (a, b) => sameChapter(a, b) && (a.v ?? null) === (b.v ?? null) && a.ve === b.ve;

// Put `p` first. While reading on, it replaces the newest entry, so scrolling does not fill the list.
export function remember(list, p, reading = false) {
  const rest = reading ? list.slice(1) : list;
  return [{ b: p.b, c: p.c, v: p.v ?? null }, ...rest.filter((x) => !sameChapter(x, p))].slice(0, RECENT);
}

// How far down the window the panel's text can be seen: under the panel's own top edge and the sticky bar.
const edge = (body, header) => Math.max(body.getBoundingClientRect().top, header);

export function topVerse(body, header = 0) {
  const line = edge(body, header) + 4;
  for (const v of body.querySelectorAll('.verse')) {
    if (v.getBoundingClientRect().bottom <= line) continue;
    const [b, c, n] = v.dataset.ref.split('.');
    return { b, c: +c, v: +n };
  }
  return null;
}

// Scroll a panel so the verse is at the top, once its chapter has (again) loaded. Call it right after asking for the
// chapter: a copy of the verse that is already there is about to be replaced, so it is not the one to scroll to.
export function scrollToVerse(body, at, header = 0) {
  const find = () => body.querySelector(`[data-ref="${at.b}.${at.c}.${at.v}"]`);
  const old = find();
  let tries = 50;
  const look = () => {
    const v = find();
    if (!v || v === old) {
      if (--tries > 0 && body.isConnected !== false) setTimeout(look, 100);
      return;
    }
    const by = v.getBoundingClientRect().top - edge(body, header);
    if (body.scrollHeight > body.clientHeight) body.scrollTop += by;
    else window.scrollBy?.(0, by); // on a phone without continuous scrolling the page is what scrolls
  };
  look();
}
