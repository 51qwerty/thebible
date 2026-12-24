// A passcode-protected copy of the personal data, for backup files only: PBKDF2-SHA-256 and AES-256-GCM from the
// browser's WebCrypto. The notes in this browser are never encrypted or replaced by this, so a forgotten passcode
// loses the file, not the notes.
import { tr } from '../core/i18n.js';

const ITERATIONS = 600000;
export const canEncrypt = () => !!globalThis.crypto?.subtle; // only on https and localhost

const b64 = (bytes) => {
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
};
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

async function keyFrom(passcode, salt, iterations) {
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(passcode.normalize('NFC')), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}

export async function encrypt(text, passcode) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await keyFrom(passcode, salt, ITERATIONS);
  const data = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(text)));
  return JSON.stringify({ app: 'thebible', encrypted: { v: 1, kdf: 'PBKDF2-SHA256', cipher: 'AES-256-GCM', iterations: ITERATIONS, salt: b64(salt), iv: b64(iv), data: b64(data) } });
}

export const isEncrypted = (text) => {
  try { const d = JSON.parse(text); return d?.app === 'thebible' && !!d.encrypted; } catch { return false; }
};

// Throws if the passcode is wrong or the file has been changed.
export async function decrypt(text, passcode) {
  const e = JSON.parse(text).encrypted;
  if (e?.v !== 1 || !(e.iterations >= 100000 && e.iterations <= 5000000)) throw new Error(tr('this backup was made in a way this version cannot read'));
  try {
    const key = await keyFrom(passcode, bytes(e.salt), e.iterations);
    return new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes(e.iv) }, key, bytes(e.data)));
  } catch { throw new Error(tr('wrong passcode, or the file is damaged')); }
}
