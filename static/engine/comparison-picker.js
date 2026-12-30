// Keep the two native GET selectors usable if the richer picker isn't supported.
// The URL represents only the chosen engines. Playback remains local to the tab.
export function installPicker(root, initial, choose) {
  const form = root.querySelector('.ec-form');
  const dialog = root.querySelector('.ec-picker');
  if (typeof dialog.showModal !== 'function') return;
  const buttons = [...root.querySelectorAll('[data-pick]')];
  const swap = root.querySelector('.ec-swap');
  const options = [...dialog.querySelectorAll('[data-choice]')];
  const available = new Set(options.map(item => item.dataset.choice));
  let pair = initial;
  let editing;
  // Guide links may specify just one side. Keep the server's resolved pair
  // with its history entry so Back still works after reloading a later pair.
  history.replaceState({...history.state, engines: initial}, '');

  function setPair(next, push = true) {
    if (next[0] === next[1] || !next.every(slug => available.has(slug))) return;
    if (pair.every((slug, i) => slug === next[i])) return;
    pair = next;
    if (push) {
      const url = new URL(form.action);
      url.searchParams.set('left', pair[0]);
      url.searchParams.set('right', pair[1]);
      history.pushState({engines: pair}, '', url);
    }
    choose(pair);
  }

  function open(index) {
    editing = index;
    const side = buttons[index].dataset.pick;
    dialog.querySelector('h2').textContent = 'Choose the ' + side + ' engine';
    for (const button of options) {
      const current = button.dataset.choice === pair[index];
      button.disabled = button.dataset.choice === pair[1 - index];
      button.setAttribute('aria-pressed', String(current));
      button.querySelector('small').textContent = current ? 'Selected' :
        (button.disabled ? 'On ' + buttons[1 - index].dataset.pick : '');
    }
    dialog.showModal();
    dialog.querySelector('.ec-catalogue').scrollTop = 0;
  }

  for (const [i, button] of buttons.entries()) {
    button.hidden = false;
    button.addEventListener('click', () => open(i));
  }
  for (const option of options) {
    option.addEventListener('click', () => {
      const next = pair.slice();
      next[editing] = option.dataset.choice;
      dialog.close();
      setPair(next);
    });
  }
  dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target === dialog) dialog.close();
  });
  swap.hidden = false;
  swap.addEventListener('click', () => setPair([pair[1], pair[0]]));
  window.addEventListener('popstate', event => {
    if (dialog.open) dialog.close();
    if (event.state?.engines) setPair(event.state.engines, false);
  });
  form.hidden = true;
}
