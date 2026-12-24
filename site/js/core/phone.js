// The phone layout applies to touch screens of phone size only, upright or sideways. Tablets (from 600px wide with more
// than 500px of height) and desktop windows of any width keep their own layout: see css/phone.css and ui/phone.js.
export const PHONE = '(pointer: coarse) and (max-width: 37.4375rem), (pointer: coarse) and (max-height: 31.25rem) and (max-width: 62.5rem)';
export const phoneQuery = () => globalThis.matchMedia?.(PHONE);
export const isPhone = () => !!phoneQuery()?.matches;
