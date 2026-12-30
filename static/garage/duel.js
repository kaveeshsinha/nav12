/* All readings and sources are rendered by Flask. Enhance the comparison in place. */
(() => {
  'use strict';
  const root = document.querySelector('[data-duel]');
  if (!root) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const ease = 'cubic-bezier(.22,1,.36,1)';
  const motion = () => !reduced.matches && !!Element.prototype.animate;
  const tabs = [...root.querySelectorAll('[data-tab]')];
  const panels = [...root.querySelectorAll('[data-panel]')];
  const clock = root.querySelector('[data-clock]');
  const play = root.querySelector('[data-play]');
  const lanes = [...root.querySelectorAll('[data-lane]')].filter(lane => lane.dataset.seconds);
  let frame = 0;

  // The range is the single source of time. Its hundredths precision keeps
  // keyboard stepping, scrubbing and the on-screen clock on the same boundary.
  function displayTime(seconds) {
    clock.value = seconds;
    const time = clock.valueAsNumber;
    root.querySelector('[data-time]').textContent = time.toFixed(2) + ' s';
    for (const lane of lanes) {
      const target = Number(lane.dataset.seconds);
      const finished = time >= target;
      lane.toggleAttribute('data-finished', finished);
      const progress = reduced.matches && frame ? Number(finished) : Math.min(time / target, 1);
      lane.style.setProperty('--progress', progress);
    }
  }

  function pause() {
    if (!clock) return;
    cancelAnimationFrame(frame);
    frame = 0;
    play.removeAttribute('data-running');
    const time = clock.valueAsNumber;
    play.querySelector('span').textContent = time === 0 ? 'Start' : time >= Number(clock.max) ? 'Replay' : 'Resume';
    displayTime(time);
  }

  if (clock) {
    const limit = Number(clock.max);
    const message = root.querySelector('[data-message]');
    const intro = message.textContent;
    root.querySelector('[data-controls]').hidden = false;
    function seek(time) {
      displayTime(time);
      pause();
      message.textContent = intro;
    }
    play.addEventListener('click', () => {
      if (frame) return pause();
      if (clock.valueAsNumber >= limit) displayTime(0);
      message.textContent = intro;
      const start = performance.now() - clock.valueAsNumber * 1000;
      function tick(now) {
        displayTime(Math.min((now - start) / 1000, limit));
        if (clock.valueAsNumber >= limit) {
          pause();
          message.textContent = 'Replay complete. ' + lanes.map(lane =>
            lane.querySelector('span').textContent + ' in ' + lane.dataset.seconds + ' s').join(' · ');
        } else {
          frame = requestAnimationFrame(tick);
        }
      }
      play.setAttribute('data-running', '');
      play.querySelector('span').textContent = 'Pause';
      frame = requestAnimationFrame(tick);
    });
    clock.addEventListener('input', () => seek(clock.valueAsNumber));
    root.querySelector('[data-reset]').addEventListener('click', () => seek(0));
    document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
    window.addEventListener('pagehide', pause);
    seek(0);
  }

  function selectTab(index) {
    pause();
    tabs.forEach((tab, i) => {
      const current = i === index;
      tab.tabIndex = current ? 0 : -1;
      tab.setAttribute('aria-selected', String(current));
      panels[i].hidden = !current;
    });
    if (!motion()) return;
    const panel = panels[index];
    panel.animate([{opacity:0, translate:'0 9px'}, {opacity:1, translate:'0 0'}], {duration:420, easing:ease});
    panel.querySelectorAll('.du-metric').forEach((row, i) => {
      for (const bar of row.querySelectorAll('.du-bar')) {
        bar.animate([{transform:'scaleX(0)'}, {}], {duration:800, delay:i*70, fill:'backwards', easing:ease});
      }
    });
  }

  tabs.forEach((tab, i) => {
    panels[i].setAttribute('role', 'tabpanel');
    panels[i].setAttribute('aria-labelledby', tab.id);
    panels[i].tabIndex = 0;
    tab.addEventListener('click', () => { if (panels[i].hidden) selectTab(i); });
    tab.addEventListener('keydown', event => {
      const target = {Home:0, End:tabs.length - 1, ArrowLeft:(i + tabs.length - 1) % tabs.length,
                      ArrowRight:(i + 1) % tabs.length}[event.key];
      if (target === undefined) return;
      event.preventDefault();
      tabs[target].focus();
      selectTab(target);
    });
  });
  root.setAttribute('data-enhanced', '');
  root.querySelector('[role=tablist]').hidden = false;
  selectTab(0);
  if (motion()) {
    root.querySelectorAll('.du-bay').forEach((bay, i) => {
      const scene = bay.querySelector('.sr-scene');
      scene.animate([{opacity:0, transform:'translateX(var(--entry)) scale(.94)'}, {opacity:1, transform:'none'}],
        {duration:950, delay:i*50, easing:ease, fill:'backwards'});
      bay.querySelector('.sr-light').animate([{opacity:0}, {opacity:1}], {duration:1050, easing:ease});
    });
  }

  const picker = root.querySelector('dialog');
  if (typeof picker.showModal === 'function') {
    const edit = root.querySelector('[data-edit]');
    const form = picker.querySelector('form');
    const total = picker.querySelector('[data-total]');
    function validate() {
      const n = form.querySelectorAll('input:checked').length;
      form.querySelector('[type=submit]').disabled = n < 2 || n > 4;
      total.textContent = n > 4 ? 'Deselect ' + (n - 4) + ' to continue' : n + ' of 4 selected';
    }
    edit.hidden = false;
    edit.addEventListener('click', () => {
      pause();
      form.reset();
      validate();
      picker.showModal();
      picker.querySelector('.du-options').scrollTop = 0;
    });
    picker.querySelector('[data-close]').addEventListener('click', () => picker.close());
    form.addEventListener('change', validate);
  }
})();
