// Continuous reading: keeps a window of chapter sections in a scrolling element, loads the neighbors as the reader
// approaches either end, holds the reading position while content above changes, and reports the chapter in view.
//
//   build(p)      -> Promise<Element> for the chapter p = { b, c }; rejects if its data cannot be loaded
//   step(p, dir)  -> the chapter before or after p, or null at either end
//   enabled()     -> false shows one chapter at a time
//   limit()       -> how many sections to keep before dropping far-away ones
//   onRead(p)     -> called when the reader (not the program) scrolls into another chapter

const IDLE = 120; // ms without scrolling before adding above: moving scrollTop mid-fling makes touch browsers jump
const same = (a, b) => !!a && !!b && a.b === b.b && a.c === b.c;

export function createScroller({ host, container, build, step, enabled, limit, onRead, errorNode }) {
  let sections = []; // [{ p, el }] in reading order
  let seq = 0; // bumps on every jump; stale loads are dropped
  let byUser = false; // only scrolling the reader caused is reported, so panes that follow never answer back
  let filling = false;
  let queued = false; // "also load above" asked for while a load was running
  let loading = false; // a jump is in progress: the sections on screen are about to be replaced
  let pending = null; // position to apply once a collapsed pane is opened
  let spot = null; // the verse at the top, restored when the pane changes width
  let read = null;
  let idle = 0;
  let timer = 0;
  let width = host.clientWidth;

  const hidden = () => !host.clientHeight;
  const margin = () => Math.max(400, host.clientHeight);
  const top = (n) => n.getBoundingClientRect().top - host.getBoundingClientRect().top; // relative to the viewport
  const height = (n) => n.getBoundingClientRect().height;
  const below = () => host.scrollHeight - host.scrollTop - host.clientHeight;

  // Change the content, then move scrollTop so that `anchor` stays where it was on screen.
  function hold(anchor, change) {
    const before = top(anchor);
    change();
    host.scrollTop += top(anchor) - before;
  }

  const inView = () => {
    if (!sections.length) return null;
    if (sections.length > 1 && below() < 2) return sections[sections.length - 1];
    const line = host.clientHeight * 0.25;
    return [...sections].reverse().find((s) => top(s.el) <= line) || sections[0];
  };

  function topVerse() {
    for (const s of sections) {
      for (const v of s.el.querySelectorAll('.verse')) {
        if (top(v) + height(v) > 0) return { p: s.p, ref: v.dataset.ref, offset: top(v) };
      }
    }
    return null;
  }

  // Where to put a freshly loaded chapter: a kept verse, else the requested verse in the middle, else the heading.
  function position({ sec, p, keep }) {
    const kept = keep && container.querySelector(`[data-ref="${keep.ref}"]`);
    if (kept) { host.scrollTop += top(kept) - keep.offset; return; }
    const verse = p.v && sec.el.querySelector(`[data-ref="${p.b}.${p.c}.${p.v}"]`);
    if (verse) host.scrollTop += top(verse) - (host.clientHeight - height(verse)) / 2;
    else if (sec === sections[0]) host.scrollTop = 0;
    else host.scrollTop += top(sec.el);
  }

  async function load(p) {
    try { return { p, el: await build(p) }; } catch { return null; }
  }

  // Jump to a chapter. With `keep`, reload in place (the texts or layout changed).
  async function show(p, { keep = false } = {}) {
    const my = ++seq;
    byUser = false;
    filling = false;
    queued = false;
    loading = true;
    clearTimeout(idle);
    const kept = keep ? topVerse() : null;
    const target = { b: p.b, c: p.c };
    const want = kept ? kept.p : target; // a kept verse may sit in a neighbor of the current chapter
    const around = enabled() ? [step(want, -1), want, step(want, 1)] : [want];
    const loaded = await Promise.all(around.map((q) => (q ? load(q) : null)));
    if (my !== seq) return;
    loading = false;
    const sec = loaded.find((s) => s && same(s.p, want));
    if (!sec) {
      sections = [];
      container.replaceChildren(errorNode(() => show(p, { keep })));
      return;
    }
    // Keep only the run of loaded chapters that is unbroken around the target.
    const at = loaded.indexOf(sec);
    let a = at;
    let z = at;
    while (a > 0 && loaded[a - 1]) a--;
    while (z < loaded.length - 1 && loaded[z + 1]) z++;
    sections = loaded.slice(a, z + 1);
    container.replaceChildren(...sections.map((s) => s.el));
    read = want;
    const where = { sec, p: same(want, target) ? p : want, keep: kept };
    spot = null;
    if (hidden()) pending = where;
    else { pending = null; position(where); spot = topVerse(); fill(true); }
  }

  // Move to a chapter another pane scrolled to: no reload if it is already here.
  function follow(p) {
    const sec = enabled() && !loading && sections.find((s) => same(s.p, p));
    if (!sec || hidden()) return show(p);
    byUser = false;
    read = sec.p;
    host.scrollTop += top(sec.el);
    return fill(true);
  }

  function trim(end) {
    while (sections.length > Math.max(3, limit())) {
      if (end === 'start') {
        const s = sections[0];
        if (top(s.el) + height(s.el) > -margin()) return;
        hold(sections[1].el, () => s.el.remove());
        sections.shift();
      } else {
        const s = sections[sections.length - 1];
        if (top(s.el) < host.clientHeight + margin()) return;
        s.el.remove();
        sections.pop();
      }
    }
  }

  async function extend(dir, my) {
    const edge = sections[dir < 0 ? 0 : sections.length - 1];
    const p = step(edge.p, dir);
    if (!p) return false;
    const s = await load(p);
    if (my !== seq || !s) return false; // a failed load is retried on the next scroll
    if (dir < 0) {
      hold(sections[0].el, () => container.prepend(s.el));
      sections.unshift(s);
      trim('end');
    } else {
      container.append(s.el);
      sections.push(s);
      trim('start');
    }
    return true;
  }

  async function fill(above) {
    if (loading || !enabled() || hidden() || !sections.length) return;
    if (filling) { queued ||= above; return; }
    const my = seq;
    filling = true;
    for (let i = 0; i < 12 && my === seq; i++) { // bounded: very short chapters need several
      if (below() < margin() && (await extend(1, my))) continue;
      if (above && my === seq && host.scrollTop < margin() && (await extend(-1, my))) continue;
      if (!queued) break;
      queued = false;
      above = true;
    }
    if (my === seq) filling = false;
  }

  function report() {
    timer = 0;
    if (loading || hidden()) return;
    spot = topVerse();
    if (!byUser) return;
    const s = inView();
    if (s && !same(s.p, read)) { read = s.p; onRead(s.p); }
  }

  const user = () => { byUser = true; };
  for (const e of ['wheel', 'touchstart', 'pointerdown', 'keydown']) host.addEventListener(e, user, { passive: true });
  host.addEventListener('scroll', () => {
    if (!enabled()) return;
    if (!timer) timer = setTimeout(report, 100);
    fill(false);
    clearTimeout(idle);
    idle = setTimeout(() => fill(true), IDLE);
  }, { passive: true });

  const sized = typeof ResizeObserver === 'function' ? new ResizeObserver(() => {
    if (hidden()) return;
    const changed = width !== host.clientWidth;
    width = host.clientWidth;
    if (pending) { position(pending); pending = null; }
    else if (changed && enabled() && spot) {
      const v = container.querySelector(`[data-ref="${spot.ref}"]`);
      if (v) host.scrollTop += top(v) - spot.offset;
    }
    fill(true);
  }) : null;
  sized?.observe(host);

  return {
    show,
    follow,
    destroy() { seq++; clearTimeout(idle); clearTimeout(timer); sized?.disconnect(); },
  };
}
