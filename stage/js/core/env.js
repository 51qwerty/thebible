// Which deployment is this page? The deploy workflow serves production at prod/ and stage at stage/ of the bucket (earlier: GitHub Pages /<repo>/ and /<repo>/staging/).
// Both live on the same origin, so anything kept in localStorage or the cache gets a stage suffix.
export const IS_STAGE = /\/stage(?:ing)?\/(?:index\.html)?$/.test(location.pathname);
export const suffix = IS_STAGE ? ':stage' : '';

let info = null;
// build-info.json is written by the deploy workflow: { env, tag, sha, built }. Local builds do not have one.
export async function buildInfo() {
  if (info) return info;
  try {
    const r = await fetch('build-info.json', { cache: 'no-store' });
    info = r.ok ? await r.json() : {};
  } catch { info = {}; }
  return info;
}
