/* Native forms remain the source of truth for ranking and comparing. */
(() => {
  'use strict';
  const root = document.querySelector('[data-showroom]');
  if (!root) return;
  const rail = root.querySelector('[data-rail]');
  if (!rail) return;
  const slots = () => [...rail.querySelectorAll('[data-slot]')];
  const slides = new Map([...root.querySelectorAll('[data-slide]')].map(s => [s.dataset.slide, s]));
  const stage = root.querySelector('.sr-stage');
  const pager = root.querySelector('.sr-pager');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const motion = () => !reduced.matches && !!Element.prototype.animate;
  const ease = 'cubic-bezier(.22, 1, .36, 1)';
  const behaviour = () => reduced.matches ? 'instant' : 'smooth';
  const number = n => String(n).padStart(2, '0');
  const speak = message => root.querySelector('[data-announcement]').textContent = message;
  let current = slots()[0].dataset.slot;
  let pendingPhoto;

  const comparison = root.querySelector('#garage-compare');
  const engines = comparison.querySelector('[data-engine-compare]');
  const defaultLink = engines.href;
  const hint = root.querySelector('#garage-compare-hint');
  function compare() {
    const picked = slots().filter(card => card.querySelector('[data-compare-car]').checked);
    const count = picked.length;
    const pair = count === 2 && picked.every(card => card.dataset.guide);
    const url = new URL(defaultLink);
    if (pair) {
      url.searchParams.set('left', picked[0].dataset.guide);
      url.searchParams.set('right', picked[1].dataset.guide);
    }
    engines.setAttribute('href', url.pathname + url.search);
    engines.classList.toggle('sr-pair', pair);
    engines.hidden = count > 1 && !pair;
    comparison.querySelector('[type=submit]').disabled = count < 2 || count > 4;
    comparison.querySelector('[data-count]').textContent = count ? ' (' + count + ')' : '';
    if (slides.size === 1) return;
    if (count > 4) hint.textContent = 'Deselect ' + (count - 4) + ' to compare up to four cars.';
    else if (pair) hint.textContent = 'Open The Duel with Compare cars, or see both engines in 3D.';
    else if (count === 2) hint.textContent = 'Compare these cars in The Duel. Only pairs with two dedicated models can open a 3D engine comparison.';
    else if (count === 1) hint.textContent = 'Select one more car to compare specifications.';
    else hint.textContent = 'Select 2–4 cars and choose Compare cars to open The Duel.';
  }
  rail.addEventListener('change', event => {
    if (event.target.matches('[data-compare-car]')) compare();
  });
  window.addEventListener('pageshow', compare);
  compare();

  function reveal(slide, direction) {
    if (!motion()) return;
    const wall = slide.querySelector('.sr-lighting');
    if (wall) wall.animate([{opacity:0, scale:'.93 1'}, {}],
      {duration:940, easing:ease});
    const shift = direction * 5;
    slide.querySelector('.sr-scene').animate([
      {opacity:0, translate:shift + '% 0', scale:'.96'},
      {opacity:1, translate:'0 0', scale:'1'}
    ], {duration:760, easing:ease});
    for (const [i, part] of [...slide.querySelectorAll('.sr-copy > *')].entries()) {
      part.animate([{opacity:0, translate:'0 13px'}, {opacity:1, translate:'0 0'}],
        {duration:550, delay:40 + i * 38, easing:ease, fill:'backwards'});
    }
  }

  function pageNumber() {
    if (!pager) return;
    const n = slots().findIndex(s => s.dataset.slot === current) + 1;
    pager.querySelector('[data-current]').textContent = number(n);
    pager.style.setProperty('--progress', n / slides.size);
  }

  function scrollRail(slug) {
    if (rail.scrollWidth <= rail.clientWidth) return;
    // Layout offsets stay stable while reordering temporarily translates cards.
    const card = slots().find(card => card.dataset.slot === slug);
    rail.scrollTo({left:card.offsetLeft - rail.firstElementChild.offsetLeft, behavior:behaviour()});
  }

  // Retain the thumbnail until the larger source is ready. A failed request
  // leaves the shared image intact and can be retried on the next selection.
  function loadPhoto(slug) {
    const photo = document.getElementById('art-' + slug)?.querySelector('image[data-full]');
    if (!photo) return;
    const url = photo.dataset.full;
    delete photo.dataset.full;
    const large = new Image();
    large.onload = () => photo.setAttribute('href', url);
    large.onerror = () => photo.dataset.full = url;
    large.src = url;
  }

  function show(slug, direction = 1) {
    scrollRail(slug);
    if (slug === current) return;
    // Skip large downloads for cars passed over while holding an arrow key.
    clearTimeout(pendingPhoto);
    pendingPhoto = setTimeout(() => loadPhoto(slug), 100);
    const previous = slides.get(current);
    const next = slides.get(slug);
    // Animate a decorative copy only. The outgoing actions cannot receive focus.
    stage.querySelector('.sr-outgoing')?.remove();
    if (motion()) {
      const old = document.createElement('div');
      old.className = 'sr-outgoing';
      old.dataset.model = current;
      old.style.cssText = previous.style.cssText;
      old.setAttribute('aria-hidden', 'true');
      old.append(previous.querySelector('.sr-light').cloneNode(true));
      const scene = previous.querySelector('.sr-scene');
      const box = scene.getBoundingClientRect();
      const model = scene.firstElementChild?.cloneNode(true);
      if (model) {
        const frame = stage.getBoundingClientRect();
        const holder = document.createElement('div');
        holder.className = 'sr-ghost';
        Object.assign(holder.style, {left:box.left-frame.left+'px', top:box.top-frame.top+'px', width:box.width+'px'});
        holder.append(model);
        old.append(holder);
      }
      stage.append(old);
      old.animate([{opacity:1}, {opacity:0}], {duration:430, easing:'ease-out'}).onfinish = () => old.remove();
    }
    previous.hidden = true;
    next.hidden = false;
    current = slug;
    for (const card of slots()) {
      const selected = card.dataset.slot === current;
      card.toggleAttribute('data-selected', selected);
      card.querySelector('[data-preview]').setAttribute('aria-pressed', String(selected));
    }
    pageNumber();
    reveal(next, direction);
    speak(next.getAttribute('aria-label'));
  }

  function step(direction) {
    const cards = slots();
    const index = cards.findIndex(card => card.dataset.slot === current);
    show(cards[(index + cards.length + direction) % cards.length].dataset.slot, direction);
  }

  if (pager) {
    pager.hidden = false;
    pageNumber();
    pager.querySelector('[data-prev]').addEventListener('click', () => step(-1));
    pager.querySelector('[data-next]').addEventListener('click', () => step(1));
    stage.addEventListener('keydown', event => {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      if (!pager.contains(event.target)) pager.querySelector('[data-next]').focus({preventScroll:true});
      step(event.key === 'ArrowLeft' ? -1 : 1);
    });
    let swipe;
    stage.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button || !event.target.closest('[data-scene]')) return;
      stage.setPointerCapture(event.pointerId);
      swipe = event;
    });
    stage.addEventListener('pointerup', event => {
      if (swipe?.pointerId !== event.pointerId) return;
      const dx = event.clientX - swipe.clientX;
      if (Math.abs(dx) > Math.max(40, Math.abs(event.clientY - swipe.clientY))) step(dx < 0 ? 1 : -1);
      swipe = null;
    });
    stage.addEventListener('lostpointercapture', () => swipe = null);
  }
  for (const card of slots()) {
    const preview = card.querySelector('[data-preview]');
    preview.disabled = false;
    preview.addEventListener('click', event => {
      const previous = rail.querySelector('[data-selected]');
      show(card.dataset.slot, card.compareDocumentPosition(previous) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
      if (!event.detail) slides.get(current).querySelector('.sr-white').focus({preventScroll:true});
      if (stage.getBoundingClientRect().top < 0) stage.scrollIntoView({behavior:behaviour(),block:'start'});
    });
  }

  // The rank POST redirects to the member's updated garage. Read only the
  // canonical order, keeping the live controls, scroll and comparison intact.
  async function saveRank(form) {
    const response = await fetch(form.action, {method:'POST', body:new FormData(form), mode:'same-origin'});
    if (!response.ok || !response.redirected || new URL(response.url).pathname !== location.pathname) return null;
    const template = document.createElement('template');
    template.innerHTML = await response.text();
    return [...template.content.querySelectorAll('[data-slot]')].map(card => card.dataset.slot);
  }

  function arrange(order, focusCar) {
    const cards = new Map(slots().map(card => [card.dataset.slot, card]));
    if (order.length !== cards.size || new Set(order).size !== cards.size || !order.every(slug => cards.has(slug))) {
      location.reload();
      return;
    }
    const offsets = new Map(slots().map(card => [card, card.getBoundingClientRect().left]));
    for (const [i, slug] of order.entries()) {
      const card = cards.get(slug);
      const slide = slides.get(slug);
      card.querySelector('[data-position]').textContent = number(i + 1);
      card.querySelector('select').value = i + 1;
      card.querySelector('[data-dream]').hidden = i !== 0;
      slide.querySelector('[data-dream]').hidden = i !== 0;
      slide.querySelector('[data-promote]').hidden = i === 0;
      if (rail.children[i] !== card) rail.insertBefore(card, rail.children[i]);
    }
    if (motion()) for (const card of slots()) {
      const dx = offsets.get(card) - card.getBoundingClientRect().left;
      if (dx) card.animate([{transform:'translateX(' + dx + 'px)'}, {transform:'none'}], {duration:520, easing:ease});
    }
    show(focusCar);
    pageNumber();
    compare();
    speak(slides.get(focusCar).getAttribute('aria-label') + ' is now ranked ' + (order.indexOf(focusCar) + 1) + '.');
  }

  let saving = false;
  rail.addEventListener('submit', async event => {
    const form = event.target;
    if (!form.matches('[data-rank], .sr-promote')) return;
    event.preventDefault();
    if (saving) return;
    saving = true;
    const card = form.closest('[data-slot]');
    const focus = document.activeElement;
    const feedback = root.querySelector('[data-feedback]');
    feedback.hidden = true;
    const controls = root.querySelectorAll('[data-handle], [data-promote], [data-rank] button, [data-remove] button');
    controls.forEach(el => el.disabled = true);
    rail.setAttribute('aria-busy','true');
    try {
      const order = await saveRank(form);
      if (!order) { location.reload(); return; }
      arrange(order, card.dataset.slot);
    } catch {
      card.querySelector('select').value = slots().indexOf(card) + 1;
      feedback.textContent = 'We couldn’t confirm this ranking. Refresh your garage to check the saved order.';
      feedback.hidden = false;
    } finally {
      saving = false;
      rail.removeAttribute('aria-busy');
      controls.forEach(el => el.disabled = false);
      if (document.activeElement === document.body && focus) {
        const target = focus.hidden ? pager?.querySelector('[data-next]') : focus;
        target?.focus({preventScroll:true});
      }
    }
  });

  reveal(slides.get(current), 0);
  const stats = root.querySelector('.sr-insights');
  if (motion() && window.IntersectionObserver) {
    const watcher = new IntersectionObserver(entries => {
      if (!entries[0].isIntersecting) return;
      watcher.disconnect();
      if (!motion()) return;
      stats.querySelectorAll('dl > div').forEach((item, i) => {
        item.animate([{opacity:0,translate:'0 14px'}, {opacity:1,translate:'0 0'}],
          {duration:680,delay:i*65,fill:'backwards',easing:ease});
      });
    });
    watcher.observe(stats);
  }
})();
