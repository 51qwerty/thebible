// "Make available offline": store the app and one Bible version on this device, through the service worker (sw.js),
// which keeps the files in its own cache. Only the text of the chosen version is stored; word meanings, maps and
// commentaries are available offline only after they have been opened once.
import { el } from '../core/dom.js';
import { itemsOf, item } from '../core/data.js';
import { suffix } from '../core/env.js';

const KEY = `thebible:offline:v1${suffix}`;
const saved = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
const remember = (id) => { try { localStorage.setItem(KEY, JSON.stringify({ ...saved(), [id]: new Date().toISOString().slice(0, 10) })); } catch { /* storage unavailable */ } };
const abs = (rel) => new URL(rel, document.baseURI).href;

// Every file of one Bible version, with the same ?v= hash the reader uses, so the stored copy is the one it asks for.
export function filesOf(id) {
  const it = item(id);
  if (!it) return [];
  const f = (name) => abs(`data/text/${id}/${name}?v=${it.h}`);
  return [...(it.books || []).map((b) => f(`${b}.json`)), ...(it.features?.red ? [f('red.json')] : []), ...(it.features?.native ? [f('native.json')] : [])];
}
// The page itself and everything it has loaded so far (scripts, style sheet, manifest).
function shellFiles() {
  const own = performance.getEntriesByType('resource').map((r) => r.name).filter((n) => n.startsWith(location.origin) && !n.includes('build-info.json'));
  return [...new Set([abs('./'), location.href.split('#')[0], abs('data/manifest.json'), ...own])];
}

export function offlineSection() {
  const opts = itemsOf('bible', 'translation', 'original');
  const sel = el('select', { id: 'off-pick', 'aria-label': 'Version to keep offline' }, ...opts.map((i) => el('option', { value: i.id }, i.name)));
  const status = el('p', { class: 'muted', role: 'status', 'aria-live': 'polite' });
  const bar = el('progress', { max: '1', value: '0', hidden: true, 'aria-label': 'Download progress' });
  const go = el('button', { class: 'btn', type: 'button' }, 'Make available offline');
  const stop = el('button', { class: 'btn', type: 'button', hidden: true }, 'Stop');
  let cancel = null;

  const paint = () => {
    const when = saved()[sel.value];
    status.textContent = when ? `Saved on this device (${when}). Run it again to refresh.` : 'Not saved yet. This stores the text and the app on this device (a few megabytes).';
  };
  sel.addEventListener('change', paint);
  paint();

  go.addEventListener('click', async () => {
    if (!('serviceWorker' in navigator)) { status.textContent = 'This browser cannot keep the site for offline use (it needs a secure connection).'; return; }
    const id = sel.value;
    const files = [...shellFiles(), ...filesOf(id)];
    go.disabled = true; stop.hidden = false; bar.hidden = false; bar.value = 0;
    status.textContent = 'Starting…';
    const end = (msg) => { go.disabled = false; stop.hidden = true; bar.hidden = true; cancel = null; status.textContent = msg; };
    try {
      const reg = await Promise.race([navigator.serviceWorker.ready, new Promise((_, no) => setTimeout(() => no(new Error('timeout')), 8000))]);
      const ch = new MessageChannel();
      cancel = () => ch.port1.postMessage('cancel');
      ch.port1.onmessage = (m) => {
        const { done, total, failed, finished, cancelled } = m.data;
        bar.max = total || 1; bar.value = done;
        if (!finished) { status.textContent = `Saving ${done} of ${total} files…`; return; }
        if (cancelled) end('Stopped. What was saved so far will still work offline.');
        else if (failed) end(`${failed} of ${total} files could not be saved. Check your connection and try again.`);
        else { remember(id); paint(); end(`Done. ${item(id).name} is saved for offline use.`); }
      };
      (reg.active || navigator.serviceWorker.controller).postMessage({ type: 'precache', urls: files }, [ch.port2]);
    } catch { end('Could not start. Reload the page once while online, then try again.'); }
  });
  stop.addEventListener('click', () => cancel?.());

  return el('section', { class: 'offline', 'aria-label': 'Use without internet' },
    el('h3', {}, 'Use without internet'),
    el('label', {}, 'Version ', sel), el('div', { class: 'row' }, go, stop), bar, status);
}
