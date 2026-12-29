/* The four descriptions form a readable chapter before the controls are enabled. */
(() => {
  'use strict';
  const list = document.querySelector('.rv-parts');
  const tabs = [...list.querySelectorAll('[data-component]')];
  const parts = [...document.querySelectorAll('.rv-drivetrain [data-part]')];
  const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));

  function select(index) {
    tabs.forEach((tab, i) => {
      tab.setAttribute('aria-selected', i === index);
      tab.tabIndex = i === index ? 0 : -1;
      panels[i].hidden = i !== index;
    });
    for (const part of parts) {
      part.classList.toggle('is-active', part.dataset.part === tabs[index].dataset.component);
    }
  }

  tabs.forEach((tab, i) => {
    panels[i].setAttribute('role', 'tabpanel');
    panels[i].setAttribute('aria-labelledby', tab.id);
    panels[i].tabIndex = 0;
    tab.addEventListener('click', () => select(i));
    tab.addEventListener('keydown', event => {
      const keys = {ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: tabs.length - 1};
      if (!Object.hasOwn(keys, event.key)) return;
      event.preventDefault();
      const next = (keys[event.key] + tabs.length) % tabs.length;
      select(next);
      tabs[next].focus({preventScroll: true});
    });
  });
  for (const part of parts) {
    part.addEventListener('click', () => {
      const index = tabs.findIndex(tab => tab.dataset.component === part.dataset.part);
      select(index);
    });
  }
  select(0);
  list.hidden = false;
})();
