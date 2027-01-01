(() => {
  'use strict';

  const photos = [...document.querySelectorAll('[data-gallery-image]')];
  const hero = document.querySelector('.sf-hero');
  const viewer = document.querySelector('.sf-viewer');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const step = (index, delta) => (index + delta + photos.length) % photos.length;
  const pad = number => String(number).padStart(2, '0');
  const match = document.getElementById('driver-match');
  if (match) {
    if (location.hash === '#driver-match') match.open = true;
    hero.querySelector('.nv-dna-jump').addEventListener('click', () => { match.open = true; });
  }

  // Each slide loads on demand. Keep the previous view until the new one decodes.
  const stage = hero.querySelector('.sf-stage');
  const photoLabel = hero.querySelector('[data-photo-label]');
  const slides = [stage.querySelector('picture')];
  let selection = 0;
  function select(index) {
    selection = index;
    hero.querySelector('[data-index]').textContent = pad(index + 1);
    hero.querySelector('.sf-meter').style.setProperty('--progress', (index + 1) / photos.length);
    if (!slides[index]) {
      const picture = photos[index].querySelector('picture').cloneNode(true);
      picture.className = 'sf-slide';
      const source = picture.querySelector('source');
      if (source) source.sizes = '(max-width:840px) 100vw, 72vw';
      const image = picture.querySelector('img');
      image.loading = 'eager';
      image.alt = '';
      slides[index] = picture;
      stage.append(picture);
    }
    const slide = slides[index];
    const reveal = () => {
      if (selection !== index) return;
      if (!slide.querySelector('img').naturalWidth) {
        if (index !== 0) select(0);
        return;
      }
      if (photoLabel) photoLabel.textContent = photos[index].dataset.view;
      slides.forEach(item => item.classList.toggle('is-current', item === slide));
    };
    const image = slide.querySelector('img');
    if (image.complete) reveal();
    else image.decode().then(reveal, reveal);
  }

  function controls(root, advance) {
    root.querySelectorAll('[data-step]').forEach(button => {
      button.addEventListener('click', () => advance(Number(button.dataset.step)));
    });
  }

  function swipe(element, advance) {
    let start;
    element.addEventListener('touchstart', event => {
      start = event.touches.length === 1 ? event.touches[0] : null;
    }, {passive: true});
    element.addEventListener('touchcancel', () => { start = null; }, {passive: true});
    element.addEventListener('touchend', event => {
      const first = start;
      start = null;
      if (!first || element.classList.contains('is-zoomed')) return;
      const end = event.changedTouches[0];
      const dx = end.clientX - first.clientX;
      if (Math.abs(dx) > Math.max(45, Math.abs(end.clientY - first.clientY) * 1.5)) {
        advance(dx < 0 ? 1 : -1);
      }
    }, {passive: true});
  }

  const moveHero = delta => select(step(selection, delta));
  select(0);
  controls(hero, moveHero);
  swipe(hero, moveHero);
  hero.querySelector('[data-controls]').hidden = false;

  const canvas = viewer.querySelector('.sf-canvas');
  const image = canvas.querySelector('img');
  const zoomButton = viewer.querySelector('[data-zoom]');
  const author = viewer.querySelector('[data-author]');
  let current = 0;
  let zoomMotion;
  function zoom(enabled, x = .5, y = .5, animate = true) {
    // Start a reversed zoom at the current frame, not the previous destination.
    const before = image.getBoundingClientRect();
    zoomMotion?.cancel();
    canvas.classList.toggle('is-zoomed', enabled);
    zoomButton.setAttribute('aria-pressed', String(enabled));
    zoomButton.setAttribute('aria-label', enabled ? 'Zoom out' : 'Zoom in');
    canvas.scrollLeft = enabled ? canvas.clientWidth * x : 0;
    canvas.scrollTop = enabled ? canvas.clientHeight * y : 0;
    if (animate && !reduced.matches) {
      const after = image.getBoundingClientRect();
      const dx = before.left - after.left;
      const dy = before.top - after.top;
      const initial = `translate(${dx}px, ${dy}px) scale(${before.width / after.width})`;
      zoomMotion = image.animate([{transform: initial}, {transform: 'none'}],
        {duration: 300, easing: 'cubic-bezier(.22,.8,.22,1)'});
    }
  }

  function show(index) {
    const switching = viewer.open;
    current = index;
    image.getAnimations().forEach(animation => animation.cancel());
    zoom(false, .5, .5, false);
    const photo = photos[index];
    image.alt = photo.querySelector('img').alt;
    image.onerror = () => {
      image.onerror = null;
      image.src = photo.href;
    };
    image.onload = () => {
      if (switching && viewer.open && !reduced.matches) {
        image.animate([{opacity: .62}, {opacity: 1}], {duration: 210, easing: 'ease-out'});
      }
    };
    image.src = photo.dataset.webp;
    viewer.querySelector('[data-gallery-counter]').textContent = (index + 1) + ' / ' + photos.length;
    viewer.querySelector('[data-caption]').textContent = photo.dataset.view;
    author.textContent = photo.dataset.credit;
    author.href = photo.closest('figure').querySelector('figcaption a').href;
  }

  if (viewer.showModal) {
    document.querySelectorAll('[data-open], [data-gallery-image]').forEach(link => {
      link.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        const key = link.dataset.open || link.dataset.key;
        const index = key === 'current' ? selection : photos.findIndex(photo => photo.dataset.key === key);
        if (index < 0) return;
        event.preventDefault();
        show(index);
        viewer.showModal();
      });
    });
    const advance = delta => show(step(current, delta));
    controls(viewer, advance);
    swipe(canvas, advance);
    viewer.addEventListener('keydown', event => {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        advance(event.key === 'ArrowLeft' ? -1 : 1);
      }
    });
    reduced.addEventListener('change', () => {
      if (reduced.matches) image.getAnimations().forEach(animation => animation.cancel());
    });
    viewer.querySelector('[data-close]').addEventListener('click', () => viewer.close());
    author.addEventListener('click', () => viewer.close());
    zoomButton.addEventListener('click', () => zoom(!canvas.classList.contains('is-zoomed')));
    image.addEventListener('click', event => zoom(!canvas.classList.contains('is-zoomed'),
      event.offsetX / image.clientWidth, event.offsetY / image.clientHeight));
  }

  // The source HTML always contains the final figures, even with scripting disabled.
  const stats = document.querySelector('.sf-stats');
  function animateFigures() {
    const figures = [...stats.querySelectorAll('[data-value]')].map(node => {
      const value = node.dataset.value;
      const prefix = value.startsWith('>') ? '>' : '';
      const places = value.includes('.') ? 1 : 0;
      const format = new Intl.NumberFormat('en-US', {minimumFractionDigits: places, maximumFractionDigits: places});
      return {node, prefix, value: Number(value.slice(prefix.length)), format};
    });
    const start = performance.now();
    function frame(now) {
      const progress = reduced.matches ? 1 : Math.min(1, Math.max(0, now - start) / 650);
      for (const {node, prefix, value, format} of figures) {
        node.textContent = prefix + format.format(value * (1 - (1 - progress) ** 4));
      }
      if (progress < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  if ('IntersectionObserver' in window) {
    const reveal = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        reveal.unobserve(entry.target);
        if (reduced.matches) continue;
        if (entry.target === stats) animateFigures();
        else entry.target.classList.add('is-visible');
      }
    });
    if (location.hash !== '#performance') reveal.observe(stats);
    document.querySelectorAll('[data-reveal]').forEach(element => reveal.observe(element));
  }

  const links = [...document.querySelectorAll('.sf-dock div a')];
  const chapters = links.map(link => document.querySelector(link.hash));
  let pending = false;
  let active = -1;
  function updateDock() {
    const threshold = window.innerHeight * .35;
    let next = -1;
    chapters.forEach((section, index) => {
      if (section.getBoundingClientRect().top < threshold) next = index;
    });
    if (next !== active) {
      if (active >= 0) links[active].removeAttribute('aria-current');
      if (next >= 0) links[next].setAttribute('aria-current', 'location');
      active = next;
    }
    pending = false;
  }
  function schedule() {
    if (!pending) requestAnimationFrame(updateDock);
    pending = true;
  }
  window.addEventListener('scroll', schedule, {passive: true});
  window.addEventListener('resize', schedule);
  updateDock();
})();
