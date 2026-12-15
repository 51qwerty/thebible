// Phone layout: study tools (everything but Bible text) open as a bottom sheet over the reading, with a
// "Back to reading" button, instead of stacking below the Bible. The layout itself is CSS (@media in app.css);
// this module only toggles classes. On wide screens none of it has any effect.
import { el } from '../core/dom.js';

const narrow = () => window.matchMedia('(max-width: 56rem)').matches;

export function closeSheets() {
  document.querySelectorAll('.pane.sheet-open').forEach((p) => p.classList.remove('sheet-open'));
  document.body.classList.remove('sheet-on');
}
export function showSheet(root) {
  closeSheets();
  root.classList.add('sheet-open');
  document.body.classList.add('sheet-on');
  root.querySelector('.pbody')?.scrollTo?.(0, 0);
}
export function decorate(root) {
  if (!root.classList.contains('tool')) return;
  root.prepend(el('button', { class: 'btn back', type: 'button', onclick: closeSheets }, '‹ Back to reading'));
}
export const isTool = (root) => root.classList.contains('tool');

export function initSheets(panesEl) {
  const tray = el('button', { class: 'btn tray', type: 'button', onclick: () => {
    const tools = [...document.querySelectorAll('.pane.tool')];
    if (tools.length === 1) { tools[0].classList.remove('min'); showSheet(tools[0]); return; }
    document.querySelector('.traymenu')?.remove();
    const m = el('div', { class: 'traymenu', role: 'menu' }, ...tools.map((t) => el('button', { type: 'button', role: 'menuitem', onclick: () => { m.remove(); t.classList.remove('min'); showSheet(t); } }, t.getAttribute('aria-label'))));
    document.body.append(m);
    setTimeout(() => document.addEventListener('click', () => m.remove(), { once: true }));
  } }, 'Study tools');
  document.body.append(tray);
  const sync = () => {
    const n = document.querySelectorAll('.pane.tool').length;
    document.body.classList.toggle('has-tools', n > 0);
    tray.textContent = n > 1 ? `Study tools (${n})` : 'Study tools';
    if (!document.querySelector('.pane.sheet-open')) document.body.classList.remove('sheet-on');
  };
  new MutationObserver(sync).observe(panesEl, { childList: true });
  sync();
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && narrow()) closeSheets(); });
}
