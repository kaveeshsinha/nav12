/* The server renders a complete GET form and result. Motion is optional. */
(() => {
  'use strict';
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const motion = () => !reduce.matches && !!Element.prototype.animate;
  const ease = 'cubic-bezier(.22,1,.36,1)';
  function reveal(node, start, duration, delay = 0) {
    if (motion()) node.animate([start, {}], {duration, delay, easing:ease, fill:'backwards'});
  }

  function quiz(form) {
    const steps = [...form.querySelectorAll('fieldset')];
    const back = form.querySelector('[data-back]');
    const next = form.querySelector('[data-next]');
    const submit = form.querySelector('[data-submit]');
    const progress = form.querySelector('[data-progress]');
    const selected = step => step.querySelector('input:checked');
    let index = 0;
    function updateButtons() {
      back.disabled = index === 0;
      next.hidden = index === steps.length - 1;
      submit.hidden = !next.hidden;
      next.disabled = !selected(steps[index]);
      submit.disabled = !steps.every(selected);
    }
    function show(position, initial = false) {
      const direction = Math.sign(position - index);
      index = position;
      steps.forEach((step, n) => { step.hidden = n !== index; });
      progress.querySelector('[data-position]').textContent = String(index + 1).padStart(2, '0');
      progress.querySelectorAll('i').forEach((line, n) => line.classList.toggle('is-set', n <= index));
      updateButtons();
      const step = steps[index];
      const heading = step.querySelector('.fd-heading');
      if (!initial) {
        heading.focus({preventScroll:true});
        if (heading.getBoundingClientRect().top < 65) window.scrollTo({top:0, behavior:'instant'});
      }
      reveal(heading, {opacity:0, translate:'0 12px'}, 530);
      step.querySelectorAll('.fd-card').forEach((card, n) => {
        reveal(card, {opacity:0, translate:direction * 22 + 'px 14px', scale:'.98'}, 630, 45 + n * 48);
      });
      // Decode the next four images while the visitor considers this step.
      steps[index + 1]?.querySelectorAll('img').forEach(img => { img.loading = 'eager'; });
    }
    function move(position) {
      if (motion() && document.startViewTransition) {
        const transition = document.startViewTransition(() => show(position));
        // A quick second tap can supersede the first animation before it paints.
        // The browser still runs the update callbacks in order.
        transition.ready.catch(error => {
          if (error.name !== 'AbortError') throw error;
        });
      } else {
        show(position);
      }
    }
    form.classList.add('is-ready');
    back.hidden = progress.hidden = false;
    form.addEventListener('change', updateButtons);
    back.addEventListener('click', () => move(index - 1));
    next.addEventListener('click', () => move(index + 1));
    window.addEventListener('pageshow', updateButtons);
    show(Math.max(0, steps.findIndex(step => !selected(step))), true);
  }

  function result(root) {
    if (!motion()) return;
    const get = selector => root.querySelector(selector);
    reveal(get('.sr-light'), {opacity:0}, 1480);
    reveal(get('.fd-halo'), {opacity:0, scale:'.85'}, 1450, 130);
    reveal(get('.sr-scene .sr-model'), {opacity:0, translate:'6% 0', scale:'.95'}, 1350, 180);
    reveal(get('.fd-badge'), {opacity:0, translate:'0 10px'}, 620, 160);
    reveal(get('h1'), {opacity:0, translate:'0 16px'}, 800, 300);
    get('.fd-specs').querySelectorAll('div').forEach((stat, n) =>
      reveal(stat, {opacity:0, translate:'0 12px'}, 590, 480 + n * 85));
    reveal(get('.fd-reason'), {opacity:0}, 740, 690);
    reveal(get('.fd-actions'), {opacity:0, translate:'0 10px'}, 640, 760);

    const score = get('[data-score]');
    const target = Number(score.textContent);
    const ring = get('[data-ring]');
    const start = performance.now();
    function paint(now) {
      const t = motion() ? Math.min(1, Math.max(0, (now - start) / 1280)) : 1;
      const value = target * (1 - (1 - t) ** 3);
      score.textContent = Math.round(value);
      ring.style.strokeDasharray = value + ' 100';
      if (t < 1) requestAnimationFrame(paint);
    }
    requestAnimationFrame(paint);
    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          observer.unobserve(entry.target);
          reveal(entry.target, {opacity:0, translate:'0 20px'}, 840);
        }
      });
      root.querySelectorAll('[data-appear]').forEach(node => observer.observe(node));
    }
  }

  const form = document.querySelector('[data-quiz]');
  const winner = document.querySelector('[data-winner]');
  if (form) quiz(form);
  if (winner) result(winner);
})();
