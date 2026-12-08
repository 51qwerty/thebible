// Tiny pub/sub. `last` keeps the most recent payload so a viewer opened later can catch up.
const handlers = {};
const lastSeen = {};
export const on = (evt, fn) => {
  (handlers[evt] ??= new Set()).add(fn);
  return () => handlers[evt].delete(fn);
};
export const emit = (evt, detail) => {
  lastSeen[evt] = detail;
  [...(handlers[evt] || [])].forEach((fn) => fn(detail));
};
export const last = (evt) => lastSeen[evt];
