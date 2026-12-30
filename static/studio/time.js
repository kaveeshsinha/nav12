(() => {
  const run = document.querySelector('.tm-run');
  const deck = run.querySelector('.tm-deck');
  const header = document.querySelector('.site-header');
  const eras = [...run.querySelectorAll('.tm-era')];
  const links = [...run.querySelectorAll('.tm-track a')];
  const controls = run.querySelector('.tm-transport');
  const play = controls.querySelector('[data-play]');
  const hint = run.querySelector('.tm-hint');
  const compare = run.querySelector('.tm-compare');
  const dialog = document.querySelector('.tm-dialog');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let current = -1, step = 0, start = 0, timer;
  const last = eras.length - 1;
  const fromHash = () => links.findIndex(link => link.hash === location.hash);
  function syncHash() {
    if (location.hash !== links[current].hash) history.replaceState(null, '', links[current].hash);
  }
  function pause() {
    clearInterval(timer);
    timer = null;
    play.setAttribute('aria-label', 'Play timeline');
    play.classList.remove('is-playing');
  }
  function show(index) {
    if (current === index) return;
    current = index;
    eras.forEach((era, i) => {
      era.inert = i !== index;
      era.classList.toggle('is-active', i === index);
      if (i === index) links[i].setAttribute('aria-current', 'step');
      else links[i].removeAttribute('aria-current');
    });
    controls.querySelector('[data-move="-1"]').disabled = index === 0;
    controls.querySelector('[data-move="1"]').disabled = index === last;
    run.querySelector('[data-tm-status]').textContent = links[index].getAttribute('aria-label');
    if (index === last) pause();
  }
  function seek(index, manual = true) {
    if (manual) pause();
    if (index < 0 || index > last) return;
    show(index);
    if (step) window.scrollTo({top:start + index * step, behavior:'instant'});
    if (manual || timer) syncHash();
  }
  function measure() {
    const height = header.offsetHeight;
    run.style.setProperty('--header', height + 'px');
    const old = step;
    // Short screens retain normal document flow and the same year controls.
    step = !reduced.matches && deck.offsetHeight + height <= innerHeight + 1
      ? Math.round(deck.offsetHeight * .65) : 0;
    start = run.getBoundingClientRect().top + scrollY - height;
    run.style.setProperty('--distance', step * last + 'px');
    hint.hidden = !step;
    if (step && step !== old && scrollY <= start + old * last + 1) seek(current, false);
  }
  run.classList.add('is-ready');
  controls.hidden = compare.hidden = false;
  show(Math.max(0, fromHash()));
  measure();
  // Settle the initial slide before transitions can reveal inactive years.
  run.classList.add('tm-motion');
  function followFragment() {
    const index = fromHash();
    if (index < 0) return;
    seek(index);
    if (!step) window.scrollTo({top:start, behavior:'instant'});
  }
  window.addEventListener('hashchange', followFragment);
  window.addEventListener('load', followFragment, {once:true});
  new ResizeObserver(measure).observe(header);
  new ResizeObserver(measure).observe(deck);
  reduced.addEventListener('change', measure);
  window.addEventListener('scroll', () => {
    if (!step) return;
    const i = Math.max(0, Math.min(last, Math.round((scrollY - start) / step)));
    if (i !== current) {
      pause();
      show(i);
      syncHash();
    }
  }, {passive:true});
  run.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#year-"]');
    const move = event.target.closest('[data-move]');
    if (link && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
      event.preventDefault();
      const index = links.findIndex(item => item.hash === link.hash);
      if (link.classList.contains('tm-jump')) links[index].focus({preventScroll:true});
      seek(index);
    }
    if (move) seek(current + Number(move.dataset.move));
  });
  document.addEventListener('keydown', event => {
    if (dialog.open || event.altKey || event.ctrlKey || event.metaKey ||
        run.querySelector('details[open]') || deck.getBoundingClientRect().bottom < innerHeight / 2) return;
    const index = {ArrowLeft:current - 1, ArrowRight:current + 1}[event.key];
    if (index === undefined || index < 0 || index > last) return;
    event.preventDefault();
    seek(index);
    if (event.target.closest('.tm-track,.tm-era')) links[index].focus({preventScroll:true});
  });
  play.addEventListener('click', () => {
    if (timer) return pause();
    if (current === last) seek(0, false);
    play.setAttribute('aria-label', 'Pause timeline');
    play.classList.add('is-playing');
    timer = setInterval(() => seek(current + 1, false), 10000);
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
  run.querySelector('.st-choose').addEventListener('toggle', pause);

  const selectors = [...dialog.querySelectorAll('select')];
  function updatePair() {
    const years = selectors.map((select, i) => {
      const other = +selectors[1-i].value;
      for (const item of select.options) item.disabled = +item.value === other;
      const box = select.parentElement;
      const era = eras[+select.value];
      const photo = era.querySelector('img');
      const caption = era.querySelector('figcaption a');
      box.querySelector('img').src = photo.currentSrc || photo.src;
      box.querySelector('img').alt = photo.alt;
      box.querySelector('h3').textContent = era.dataset.title;
      box.querySelector('p').textContent = era.querySelector('.tm-text').textContent;
      box.querySelector('a').href = caption.getAttribute('href');
      box.querySelector('a').textContent = caption.textContent;
      return +era.querySelector('time').textContent;
    });
    const gap = Math.abs(years[0] - years[1]);
    dialog.querySelector('.tm-years').textContent = gap + (gap === 1 ? ' year apart' : ' years apart');
  }
  if (!dialog.showModal) compare.hidden = true;
  compare.addEventListener('click', () => {
    pause();
    selectors[0].value = current === last ? 0 : current;
    selectors[1].value = last;
    updatePair();
    dialog.showModal();
    dialog.scrollTop = 0;
  });
  dialog.addEventListener('change', updatePair);
})();
