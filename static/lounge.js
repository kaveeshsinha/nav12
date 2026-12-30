/* The signed-in dashboard remains navigable, including saving and ranking, without JS. */
(() => {
  'use strict';
  const root = document.querySelector('[data-lounge]');
  if (!root) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const motion = () => !reduced.matches && !!Element.prototype.animate;
  const ease = 'cubic-bezier(.22,1,.36,1)';
  const intro = (element, start, duration, delay = 0) =>
    element.animate([start, {}], {duration, delay, easing:ease, fill:'backwards'});

  if (motion()) {
    intro(root.querySelector('.sr-light'), {opacity:0}, 1150);
    intro(root.querySelector('.dl-mark'), {opacity:0, translate:'0 28px'}, 1200, 100);
    intro(root.querySelector('.sr-scene .sr-model'), {opacity:0, translate:'6% 0', scale:'.955'}, 1100, 90);
    root.querySelectorAll('.dl-copy > *').forEach((item, i) =>
      intro(item, {opacity:0, translate:'0 16px'}, 650, 55 * i));
  }

  function countUp(section) {
    const counters = [...section.querySelectorAll('[data-counter]')];
    const ring = section.querySelector('[data-ring]');
    const format = new Intl.NumberFormat('en-US');
    const start = performance.now();
    function paint(now) {
      const time = Math.min(1, Math.max(0, (now - start) / 950));
      const progress = motion() ? 1 - (1 - time) ** 3 : 1;
      for (const item of counters) {
        item.textContent = format.format(Math.round(Number(item.dataset.counter) * progress));
      }
      if (ring) ring.style.strokeDasharray = parseFloat(ring.getAttribute('stroke-dasharray')) * progress + ' 100';
      if (progress < 1) requestAnimationFrame(paint);
    }
    requestAnimationFrame(paint);
  }

  if (motion() && 'IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const section = entry.target;
        observer.unobserve(section);
        if (!motion()) continue;
        const items = section.matches('.dl-grid,.dl-steps,.dl-stories') ? [...section.children] : [section];
        items.forEach((item, i) => intro(item, {opacity:0, translate:'0 20px'}, 710, i * 70));
        if (section.matches('.dl-stats')) countUp(section);
      }
    }, {rootMargin:'0px 0px 36px'});
    root.querySelectorAll('[data-reveal]').forEach(section => observer.observe(section));
  }

  const toggle = root.querySelector('[data-explode]');
  if (!toggle) return;
  const poster = root.querySelector('[data-poster]');
  const assembled = poster.getAttribute('src');
  const originalAlt = poster.alt;
  toggle.hidden = false;
  toggle.addEventListener('click', async () => {
    const explode = toggle.getAttribute('aria-pressed') !== 'true';
    const src = explode ? toggle.dataset.src : assembled;
    const next = new Image();
    next.src = src;
    toggle.disabled = true;
    try {
      await next.decode();
      poster.setAttribute('src', src);
      poster.alt = explode ? 'Exploded view · ' + originalAlt : originalAlt;
      toggle.setAttribute('aria-pressed', String(explode));
      toggle.querySelector('span').textContent = explode ? 'Assembled view' : 'Exploded view';
      if (motion()) intro(poster, {opacity:.3, scale:explode ? '.86' : '1.09'}, 600);
    } catch {
      toggle.querySelector('span').textContent = 'Retry view';
    } finally {
      toggle.disabled = false;
    }
  });
})();
