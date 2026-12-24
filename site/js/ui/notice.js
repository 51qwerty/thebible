// A one-time notice about verses that were renumbered.
import { el, $ } from '../core/dom.js';
import { store } from '../core/store.js';
import { suffix } from '../core/env.js';
import { tr } from '../core/i18n.js';

// Texts were converted to one verse numbering (the KJV's) in the build. Anything saved before that, in a version
// whose own numbering differs (some Psalms, Daniel, Joel and other books), can now sit on a different verse.
const SEEN = `thebible:notice:renumber:v1${suffix}`;
export function renumberNotice() {
  try {
    if (localStorage.getItem(SEEN)) return;
    const mine = JSON.parse(store.export());
    if (!Object.keys(mine.highlights || {}).length && !Object.keys(mine.notes || {}).length) { localStorage.setItem(SEEN, 'none'); return; }
  } catch { return; }
  const done = () => { try { localStorage.setItem(SEEN, 'dismissed'); } catch { /* storage unavailable */ } box.remove(); };
  const box = el('div', { class: 'notice', role: 'note' },
    el('p', {}, el('strong', {}, tr('Please check your highlights and notes. ')),
      tr('Verse numbers in some versions were corrected to match the usual English numbering. A highlight or note you saved earlier on a verse in the Psalms or another renumbered passage may now sit on a different verse.')),
    el('button', { class: 'btn', type: 'button', onclick: done }, tr('Got it')));
  $('.shell')?.before(box);
}
