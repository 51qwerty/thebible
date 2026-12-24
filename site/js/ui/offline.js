// "Make available offline": read every file of one Bible version now, with a progress bar, so the worker (sw.js)
// has stored it. The app itself is already kept whole by the worker; this only adds a chosen version's text.
// Commentaries, maps and word meanings work offline only after they have been opened once.
import { el } from '../core/dom.js';
import { itemsOf, item, dataUrl } from '../core/data.js';
import { suffix } from '../core/env.js';
import { realUrls } from '../core/bundles.js';
import { mineFirst } from '../core/lang.js';
import { tr } from '../core/i18n.js';

const KEY = `thebible:offline:v1${suffix}`;
const saved = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
const remember = (id) => { try { localStorage.setItem(KEY, JSON.stringify({ ...saved(), [id]: new Date().toISOString().slice(0, 10) })); } catch { /* storage unavailable */ } };
const abs = (rel) => new URL(dataUrl(rel), document.baseURI).href; // dataUrl is already absolute for the bucket copy

// The same addresses (with the ?v= hash) that the reader asks for.
export function filesOf(id) {
  const it = item(id);
  if (!it) return [];
  const f = (name) => abs(`data/text/${id}/${name}?v=${it.h}`);
  return [...(it.books || []).map((b) => f(`${b}.json${it.features?.packed ? '.gz' : ''}`)), ...(it.features?.red ? [f('red.json')] : []), ...(it.features?.native ? [f('native.json')] : [])];
}

export function offlineSection() {
  const opts = mineFirst(itemsOf('bible', 'translation', 'original'));
  const sel = el('select', { 'aria-label': tr('Version to keep offline') }, ...opts.map((i) => el('option', { value: i.id }, i.name)));
  const status = el('p', { class: 'muted', role: 'status', 'aria-live': 'polite' });
  const bar = el('progress', { max: '1', value: '0', hidden: true, 'aria-label': tr('Download progress') });
  const go = el('button', { class: 'btn', type: 'button' }, tr('Make available offline'));
  const stop = el('button', { class: 'btn', type: 'button', hidden: true }, tr('Stop'));
  let cancelled = false;

  const paint = () => {
    const when = saved()[sel.value];
    status.textContent = when ? tr('Saved on this device ({0}). Choose it again to refresh.', when) : tr('Not saved yet. This keeps the whole text of this version on this device (a few megabytes).');
  };
  sel.addEventListener('change', paint);
  paint();

  go.addEventListener('click', async () => {
    const id = sel.value;
    const wanted = filesOf(id);
    if (!wanted.length) return;
    cancelled = false; go.disabled = true; stop.hidden = false;
    let files;
    try { files = [...new Set((await Promise.all(wanted.map(realUrls))).flat())]; } catch {
      go.disabled = false; stop.hidden = true; status.textContent = tr('Could not start. Check your connection and try again.'); return;
    }
    bar.hidden = false; bar.max = files.length; bar.value = 0;
    let done = 0; let failed = 0; let next = 0;
    const worker = async () => {
      while (!cancelled && next < files.length) {
        const u = files[next++];
        try { if (!(await fetch(u)).ok) throw new Error('bad status'); } catch { failed++; }
        bar.value = ++done;
        status.textContent = tr('Saving {0} of {1} files…', done, files.length);
      }
    };
    await Promise.all([worker(), worker(), worker(), worker()]);
    // If the worker was not yet in control of this page, hand it the addresses so it stores them too.
    try { const reg = await navigator.serviceWorker?.ready; if (!navigator.serviceWorker.controller || failed === 0) reg?.active?.postMessage({ keep: files }); } catch { /* no worker */ }
    go.disabled = false; stop.hidden = true; bar.hidden = true;
    if (cancelled) status.textContent = tr('Stopped. What was saved so far will still work offline.');
    else if (failed) status.textContent = tr('{0} of {1} files could not be saved. Check your connection and try again.', failed, files.length);
    else { remember(id); paint(); status.textContent = tr('Done. {0} is saved for offline use.', item(id).name); }
  });
  stop.addEventListener('click', () => { cancelled = true; });

  return el('section', { class: 'offline', 'aria-label': tr('Use without internet') },
    el('h3', {}, tr('Use without internet')), el('label', {}, tr('Version '), sel), el('div', { class: 'row' }, go, stop), bar, status);
}
