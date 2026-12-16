// Places named in a verse or chapter: an index built from the map item's places.json, and plain outbound links to
// Google Maps and OpenStreetMap (no embed, no key, no tracking script).
import { itemsOf, getPlaces } from './data.js';
import { emit } from './bus.js';

let byVerse = null;
let byChapter = null;
let byBook = null;
let loading = null;

export const mapItem = () => itemsOf('map')[0] || null;

export function loadPlaces() {
  const it = mapItem();
  if (!it) return Promise.resolve([]);
  return (loading ??= getPlaces(it.id).then((d) => {
    byVerse = new Map();
    byChapter = new Map();
    byBook = new Map();
    for (const p of d.places || []) {
      for (const r of p.refs || []) {
        const [b, c] = r.split('.');
        (byVerse.get(r) ?? byVerse.set(r, []).get(r)).push(p);
        const ch = `${b}.${c}`;
        const l = byChapter.get(ch) ?? byChapter.set(ch, []).get(ch);
        if (l.at(-1) !== p) l.push(p);
        const bl = byBook.get(b) ?? byBook.set(b, []).get(b);
        if (bl.at(-1) !== p) bl.push(p);
      }
    }
    return d.places || [];
  }));
}

// Synchronous: empty until loadPlaces() has finished.
export const placesInVerse = (b, c, v) => byVerse?.get(`${b}.${c}.${v}`) || [];
export const placesInBook = (b) => byBook?.get(b) || [];
export const placesInChapter = (b, c) => byChapter?.get(`${b}.${c}`) || [];

export const googleMapsUrl = (p) => `https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lon}`;
export const osmUrl = (p, z = 12) => `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=${z}/${p.lat}/${p.lon}`;

// Open the Places map showing these places (ids) for a verse or chapter.
export function showOnMap(open, ids, ref, scope) {
  const it = mapItem();
  if (!it) return;
  open(it.id); // mounts the map if it is not open yet, so it is listening when we emit
  emit('mapFocus', { ids, ref, scope }); // scope { b } or { b, c }: also draws the journey segments in it
}
