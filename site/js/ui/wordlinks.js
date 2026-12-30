// Who a word stands for ("he", "his", a verb's subject), from the published data of the Hebrew and Greek texts.
import { el } from '../core/dom.js';
import { getChapter, getSyntax, item, originalFor, syntaxOf } from '../core/data.js';
import { baseLang } from '../core/lang.js';
import { isTokens } from '../core/text.js';
import { fmtRef, parseOsis } from '../core/refs.js';
import { address, meaning } from '../core/syntax.js';
import * as bus from '../core/bus.js';
import { tr, textAttrs } from '../core/i18n.js';

const PRONOUNS = new Set('he him his himself she her hers herself it its itself they them their theirs themselves who whom whose'.split(' '));

// The words of the verse to say something about: the tapped word itself, or for an English pronoun the words of the
// original whose published meaning is that pronoun, when they all stand for the same.
function choose(w, verse) {
  if (item(w.layer)?.type === 'original') return { found: [verse[w.at]].filter(Boolean), sure: true };
  const said = String(w.text).toLowerCase();
  if (baseLang(w.lang || 'en') !== 'en' || !PRONOUNS.has(said)) return { found: [] };
  const found = verse.filter((x) => x && (x[2] || x[3]) && meaning(x).toLowerCase().split(/[^a-z]+/).includes(said));
  const same = new Set(found.map((x) => JSON.stringify(x[3] || x[2])));
  return { found: same.size === 1 ? found.slice(0, 1).map((x) => [x[0], 0, 0, x[3] || x[2]]) : [] };
}

async function links(w, go) {
  const ref = w.ref && parseOsis(w.ref);
  const text = ref?.v && (item(w.layer)?.type === 'original' ? item(w.layer) : originalFor(ref.b));
  const it = text && syntaxOf(text.id, ref.b);
  if (!it) return [];
  const { found: [x], sure } = choose(w, (await getSyntax(it.id, ref.b, ref.c)).w[ref.v - 1] || []);
  const nodes = [];
  const say = async (label, targets) => {
    const shown = await Promise.all((targets || []).map((t) => address(t, ref.b)).filter((t) => !(t.c === ref.c && t.v === ref.v && t.i === w.at)).map(async (t) => {
      const token = (await getChapter(text.id, t.b, t.c))[t.v - 1]?.[t.i];
      const data = (await getSyntax(it.id, t.b, t.c)).w[t.v - 1]?.[t.i];
      const at = { b: t.b, c: t.c, v: t.v };
      return token && [el('span', { class: 'orig', translate: 'no', lang: text.lang, dir: text.lang === 'he' ? 'rtl' : 'ltr' }, token[0]), ' ',
        el('span', textAttrs(), meaning(data)), ' (', el('button', { class: 'link', type: 'button', onclick: () => go.goto(at) }, fmtRef(at)), ')'];
    }));
    const list = shown.filter(Boolean);
    if (list.length) nodes.push(el('p', {}, el('strong', {}, label), ...list.flatMap((n, i) => (i ? ['; ', ...n] : n))));
  };
  if (x) {
    await say(tr('Stands for: '), x[3]);
    await say(tr('Who or what does it: '), x[2]);
    if (nodes.length) {
      nodes.push(el('p', { class: 'muted' }, sure ? '' : `${tr('That this word is the one meant in the Hebrew or Greek is matched by computer, and can be wrong.')} `, tr('From {0}.', it.short)));
    }
  }
  const verse = isTokens((await getChapter(text.id, ref.b, ref.c))[ref.v - 1]);
  if (sure && verse) nodes.push(el('p', {}, el('button', { class: 'link', type: 'button', onclick: () => showOutline(go.open, it, ref) }, tr('How this sentence is built'))));
  return nodes;
}

export function showOutline(open, it, ref) {
  open(it.id);
  bus.emit('outlineAt', { id: it.id, b: ref.b, c: ref.c, v: ref.v });
}

// An empty place that fills when there is something to say, like the slots of phrasenotes.js.
export function linkSlot(w, go, filled) {
  const box = el('section', { class: 'phrase ph-links', hidden: true });
  links(w, go).then((nodes) => {
    if (!nodes.length) return;
    box.append(...nodes);
    box.hidden = false;
    filled?.();
  }).catch(() => { /* an extra: the word's own study is shown without it */ });
  return box;
}
