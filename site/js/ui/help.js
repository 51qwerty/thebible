// A short help page in plain words, and a one-time notice about verses that were renumbered.
import { el, $ } from '../core/dom.js';
import { store } from '../core/store.js';
import { suffix } from '../core/env.js';

const SECTIONS = [
  ['Reading', [
    'Type a passage such as John 3:16 in the box at the top and press Go. Scroll to keep reading into the next chapter.',
    'Tap a verse number for a menu: highlight, add a note, copy the verse or a link, see cross references (other verses on the same subject) or commentary.',
  ]],
  ['Looking up a word', [
    'Tap any word in the text. A small box gives its short meaning. Choose “Study the Hebrew or Greek” to see the original word, what it means and where else it is used.',
    'The original words are listed by Strong’s numbers (for example H430 or G26). A Strong’s number is a code that gives every Hebrew or Greek word its own number, and James Strong’s old dictionary uses it. The “Strong’s” item in the Library is that word dictionary (also called a lexicon).',
  ]],
  ['Several versions at once', [
    'Each item you open from the Library appears in its own panel. On a computer panels can sit side by side and be dragged or resized. On a phone, study tools slide up over the reading; use “Back to reading” to return.',
    'The plus button next to a Bible version in the Library adds it under the text you are reading (a “layer”), either line by line or side by side. “Word by word” (also called interlinear) shows each Hebrew or Greek word with its English meaning underneath.',
    'The link button on a panel means it follows the passage box at the top. Select it and that panel can show a different passage on its own.',
  ]],
  ['Using it without internet', [
    'Open Settings and choose “Make available offline” for a version. The app and that version’s text are then kept on this device. Word meanings, maps and commentaries work offline only after you have opened them once while online.',
  ]],
  ['Your notes and highlights', [
    'They are kept only in this browser on this device. Nothing is sent anywhere, so clearing browser data erases them. Use the Notes panel to export a copy.',
  ]],
];

export function openHelp() {
  const back = document.activeElement;
  const close = () => { ov.remove(); back?.focus?.(); };
  const x = el('button', { class: 'btn', type: 'button', onclick: close }, 'Close');
  const ov = el('div', { class: 'overlay', onclick: (e) => { if (e.target === ov) close(); } },
    el('div', { class: 'helpcard', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'help-h' },
      el('h2', { id: 'help-h' }, 'Help'),
      ...SECTIONS.flatMap(([h, ps]) => [el('h3', {}, h), ...ps.map((t) => el('p', {}, t))]), x));
  ov.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { e.stopPropagation(); close(); return; }
    if (e.key !== 'Tab') return;
    const f = [...ov.querySelectorAll('button, a[href], input, select')];
    const first = f[0]; const last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });
  document.body.append(ov);
  x.focus();
}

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
    el('p', {}, el('strong', {}, 'Please check your highlights and notes. '),
      'Verse numbers in some versions were corrected to match the usual English numbering. A highlight or note you saved earlier on a verse in the Psalms or another renumbered passage may now sit on a different verse.'),
    el('button', { class: 'btn', type: 'button', onclick: done }, 'Got it'));
  $('.shell')?.before(box);
}
