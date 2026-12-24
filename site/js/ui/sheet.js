// A dialog over the page (book picker, help). The caller decides how it closes, so that the phone's Back button can.
import { el } from '../core/dom.js';
import { tr } from '../core/i18n.js';

export function sheet(title, body, onClose) {
  const opener = document.activeElement;
  const head = el('h2', { id: 'sheet-title', tabindex: -1 }, title);
  const d = el('dialog', { class: 'sheet', 'aria-labelledby': 'sheet-title' },
    el('div', { class: 'sheethead' }, head, el('button', { class: 'btn', type: 'button', onclick: onClose }, tr('Close'))),
    el('div', { class: 'sheetbody' }, body));
  d.addEventListener('cancel', (e) => { e.preventDefault(); onClose(); });
  d.addEventListener('close', () => { if (d.isConnected) onClose(); });
  d.addEventListener('click', (e) => { if (e.target === d) onClose(); }); // outside the box
  document.body.append(d);
  if (d.showModal) d.showModal(); else d.setAttribute('open', '');
  head.focus();
  return {
    remove() {
      if (!d.isConnected) return;
      d.remove();
      if (opener?.isConnected) opener.focus({ preventScroll: true });
    },
  };
}
