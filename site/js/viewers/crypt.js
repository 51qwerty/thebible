// Passcode encryption for notes (WebCrypto: PBKDF2-SHA256 -> AES-GCM). No dependencies; also runs in Node 18+.
const ITER = 250000;
const enc = new TextEncoder();
const dec = new TextDecoder();
const subtle = () => globalThis.crypto.subtle;
const b64 = (u8) => { let s = ''; for (const b of u8) s += String.fromCharCode(b); return btoa(s); };
const unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

export const available = () => !!globalThis.crypto?.subtle;

export async function deriveKey(passcode, salt, iter = ITER) {
  const base = await subtle().importKey('raw', enc.encode(passcode), 'PBKDF2', false, ['deriveKey']);
  return subtle().deriveKey({ name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}
export const newSalt = () => globalThis.crypto.getRandomValues(new Uint8Array(16));

// Returns { v, iter, salt, iv, data } (all strings/numbers, safe for JSON) for any JSON-able value.
export async function seal(value, key, salt) {
  const iv = globalThis.crypto.getRandomValues(new Uint8Array(12));
  const data = await subtle().encrypt({ name: 'AES-GCM', iv }, key, enc.encode(JSON.stringify(value)));
  return { v: 1, iter: ITER, salt: b64(salt), iv: b64(iv), data: b64(new Uint8Array(data)) };
}
// Throws on a wrong passcode or damaged data.
export async function open(blob, key) {
  const plain = await subtle().decrypt({ name: 'AES-GCM', iv: unb64(blob.iv) }, key, unb64(blob.data));
  return JSON.parse(dec.decode(plain));
}
export const keyFor = (blob, passcode) => deriveKey(passcode, unb64(blob.salt), blob.iter || ITER);
