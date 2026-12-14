import { el } from '../core/dom.js';
import * as bus from '../core/bus.js';
import { itemsOf, getStrongs, getGlosses, parseStrongs, reverse, stem, originalVerse, getDictionary, dictionaryPrefix, getConcordance } from '../core/data.js';
import { parseOsis, fmtRef, bookOf } from '../core/refs.js';
import { refList } from '../ui/reflist.js';

const sourceNote = {
  tagged: 'This word carries its Strong’s number in the text itself, so the link is exact.',
  matched: 'The text you clicked is not word-tagged. These were matched by finding original words in this verse whose KJV usage includes the English word, so treat them as a strong hint, not a certainty.',
  possible: 'This verse’s original text has no word that matches, so these are only possibilities based on KJV usage.',
};

function bibleSelect(onchange) {
  const opts = itemsOf('bible', 'translation');
  return el('select', { class: 'mini', 'aria-label': 'Show verses from', onchange }, ...opts.map((i) => el('option', { value: i.id }, i.short)));
}

async function entryCard(ctx, sid, layer) {
  const e = await getStrongs(sid);
  const p = parseStrongs(sid);
  const card = el('article', { class: 'entry' });
  if (!e) {
    card.append(el('h3', {}, sid), el('p', { class: 'muted' }, 'No lexicon entry found for this number.'));
    return card;
  }
  card.append(...[
    el('h3', {}, el('span', { class: 'orig', lang: p.L === 'H' ? 'he' : 'grc', dir: p.L === 'H' ? 'rtl' : 'ltr' }, e.lemma || ''), ' ',
      el('span', { class: 'sn' }, sid), e.xlit ? el('span', { class: 'muted' }, ` ${e.xlit}`) : null),
    e.pron || e.pos ? el('p', { class: 'muted' }, [e.pron, e.pos].filter(Boolean).join(' · ')) : null,
    e.def ? el('p', {}, e.def) : null,
    e.use ? el('p', {}, el('strong', {}, 'All KJV renderings (alphabetical, not by frequency): '), e.use) : null,
    e.src ? el('p', { class: 'muted' }, `Origin: ${e.src}`) : null,
  ].filter(Boolean));
  const conc = el('div', { class: 'conc' });
  const btn = el('button', {
    class: 'btn', type: 'button',
    onclick: async () => {
      btn.disabled = true;
      const refs = await getConcordance(sid);
      if (!refs) { conc.append(el('p', { class: 'muted' }, 'No original-language text is installed to build a concordance.')); return; }
      const list = refList(refs, { layer, onOpen: (r) => ctx.goto(r) });
      conc.replaceChildren(el('p', { class: 'muted' }, `Used in ${refs.length} verses${p.L === 'H' ? ' (Hebrew Old Testament)' : ' (Greek New Testament)'}.`), list);
    },
  }, 'Where else is this word used?');
  card.append(btn, conc);
  return card;
}

function study(ctx) {
  const { host, bar } = ctx;
  let layer = itemsOf('bible')[0]?.id;
  let seq = 0;
  const input = el('input', { type: 'search', placeholder: 'Strong’s number (H430, G26) or an English word', 'aria-label': 'Look up a word or Strong’s number' });
  bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); lookup(input.value); } }, input, el('button', { class: 'btn', type: 'submit' }, 'Look up')));
  const body = el('div', { class: 'ws' });
  host.append(body);

  async function lookup(q) {
    q = q.trim();
    if (!q) return;
    const s = parseStrongs(q);
    show(s ? { text: s.id, strongs: [s.id], typed: true } : { text: q, typed: true });
  }

  async function show(w) {
    const my = ++seq;
    body.replaceChildren(el('p', { class: 'muted' }, 'Looking up…'));
    let ids = [];
    let mode = 'tagged';
    const layerPick = bibleSelect((e) => { layer = e.target.value; body.querySelectorAll('.reflist').forEach((r) => r.refresh()); });
    layerPick.value = layer;

    if (w.strongs?.length) {
      ids = w.strongs;
    } else if (!w.typed && w.lang && w.lang !== 'en' && w.lang !== 'he' && w.lang !== 'grc') {
      body.replaceChildren(el('p', { class: 'muted' }, 'Word lookups work in English texts and in texts that carry Strong’s numbers. Open the Hebrew or Greek text, or search a Strong’s number above.'));
      return;
    } else {
      const verse = w.ref ? await originalVerse(parseOsis(w.ref)) : null;
      let matched = [];
      if (verse) {
        // Original words of this verse whose KJV renderings include the clicked English word.
        const here = [...new Set(verse.flatMap((t) => (t[2] || '').split(' ').filter(Boolean)))];
        const gl = Object.assign({}, ...(await Promise.all(['H', 'G'].map(getGlosses))));
        const st = stem(w.text);
        const hit = (id, k) => (gl[id]?.[k] || []).some((h) => stem(h) === st);
        const strong = here.filter((id) => hit(id, 2));
        matched = strong.length ? strong : here.filter((id) => hit(id, 3));
      }
      if (matched.length) {
        ids = matched.slice(0, 4);
        mode = 'matched';
      } else {
        const testament = w.ref ? bookOf(parseOsis(w.ref).b)?.t : null; // Old Testament verses only suggest Hebrew, New Testament only Greek
        const L = testament === 'OT' ? 'H' : testament === 'NT' ? 'G' : null;
        ids = (await reverse(w.text)).filter((id) => !L || id[0] === L).slice(0, 6);
        mode = 'possible';
      }
    }
    const cards = await Promise.all(ids.map((id) => entryCard(ctx, id, () => layer)));
    const english = w.typed ? !w.strongs : w.lang === 'en';
    const dict = english ? await getDictionary(w.text) : null;
    if (my !== seq) return;

    const out = [el('header', { class: 'wh' }, el('h2', {}, w.text), w.ref ? el('span', { class: 'muted' }, `in ${fmtRef(parseOsis(w.ref))}`) : null, layerPick)];
    if (w.gloss) out.push(el('p', {}, el('strong', {}, 'In this verse: '), w.gloss));
    if (ids.length) {
      out.push(el('p', { class: 'basis' }, sourceNote[mode]), ...cards);
    } else if (!w.typed || !dict) {
      out.push(el('p', { class: 'muted' }, 'No original-language match found. Try the Webster’s entry below, or look up a Strong’s number directly.'));
    }
    if (dict) {
      out.push(el('details', { class: 'dict', open: !ids.length }, el('summary', {}, `${dict.word} in ${dict.source}`), ...dict.text.split('\n').map((t) => el('p', {}, t))));
    }
    body.replaceChildren(...out);
  }

  const un = bus.on('word', show);
  const prev = bus.last('word');
  if (prev) show(prev);
  else body.append(el('p', { class: 'muted' }, 'Select any word in a Bible pane to see its original Hebrew or Greek word, its Strong’s number and its meaning. You can also search above.'));
  return { refresh() {}, destroy: un };
}

function dictionary(ctx) {
  const { host, bar } = ctx;
  const list = el('div', { class: 'sugg' });
  const out = el('div', { class: 'ws' });
  const input = el('input', { type: 'search', placeholder: 'Look up a word', 'aria-label': 'Look up a word', autocomplete: 'off' });
  async function define(w) {
    const d = await getDictionary(w, ctx.item.id);
    out.replaceChildren(d ? el('article', { class: 'entry' }, el('h3', {}, d.word), ...d.text.split('\n').map((t) => el('p', {}, t)), el('p', { class: 'muted' }, d.source))
      : el('p', { class: 'muted' }, `No entry for “${w}”.`));
  }
  input.addEventListener('input', async () => {
    const hits = await dictionaryPrefix(input.value, ctx.item.id);
    list.replaceChildren(...hits.slice(0, 12).map((h) => el('button', { class: 'link', type: 'button', onclick: () => { input.value = h; list.replaceChildren(); define(h); } }, h)));
  });
  bar.append(el('form', { class: 'searchbar', onsubmit: (e) => { e.preventDefault(); list.replaceChildren(); define(input.value); } }, input, el('button', { class: 'btn', type: 'submit' }, 'Define')));
  host.append(list, out);
  const un = bus.on('word', (w) => { if (!w.strongs && w.lang !== 'he' && w.lang !== 'grc') { input.value = w.text; define(w.text); } });
  out.append(el('p', { class: 'muted' }, 'Type a word, or click a word in the text.'));
  return { refresh() {}, destroy: un };
}

export default { mount: (ctx) => (ctx.item.kind === 'dictionary' ? dictionary(ctx) : study(ctx)) };
