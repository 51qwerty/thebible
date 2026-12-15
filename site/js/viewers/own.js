// Shared by the panes that keep their own place (reading plans, handouts). They do not show the shared passage, so
// they have no use for the follow button, and a link in them must always move the reader.
export function alwaysLinked(ctx) {
  ctx.pane.linked = true;
  delete ctx.pane.local;
  const button = ctx.host.closest?.('.pane')?.querySelector('.lk');
  if (button) button.hidden = true;
}
