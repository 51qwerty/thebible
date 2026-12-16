// Which deployment is this page? Cloudflare serves production from the Worker `thebible` and stage from `thebible-stage`,
// each at its own host. The interim GitHub Pages and bucket layouts used a /stage/ or /staging/ path; still recognised.
const STAGE_HOST = /^thebible-stage\./;
export const IS_STAGE = STAGE_HOST.test(location.hostname) || /\/stage(?:ing)?\/(?:index\.html)?$/.test(location.pathname);
// The other copy's address, or null where it cannot be told (a custom domain).
export function otherCopy() {
  const u = new URL(location.href);
  if (/\.workers\.dev$/.test(u.hostname)) {
    const host = STAGE_HOST.test(u.hostname) ? u.hostname.replace(STAGE_HOST, 'thebible.') : u.hostname.replace(/^thebible\./, 'thebible-stage.');
    return host === u.hostname ? null : `${u.protocol}//${host}/`;
  }
  return null;
}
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
