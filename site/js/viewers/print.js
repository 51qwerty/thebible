// Printing. The layout is in css/app.css (@media print); this handles what CSS cannot.

// Print one pane alone (a handout), then put things back.
export function printOnly(pane) {
  if (!pane) return window.print();
  document.body.classList.add('print-one');
  pane.classList.add('printme');
  const done = () => {
    document.body.classList.remove('print-one');
    pane.classList.remove('printme');
    window.removeEventListener('afterprint', done);
    window.removeEventListener('pointerdown', done);
  };
  window.addEventListener('afterprint', done);
  window.addEventListener('pointerdown', done); // for a browser that never says it has finished
  window.print();
}
