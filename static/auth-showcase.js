/* Progressive enhancement for the split-screen auth quote & car showcase. */
(() => {
  'use strict';
  const slides = [...document.querySelectorAll('[data-auth-slide]')];
  const captions = [...document.querySelectorAll('[data-auth-caption]')];
  const dotsWrap = document.querySelector('[data-auth-dots]');
  if (slides.length < 2 || slides.length !== captions.length || !dotsWrap) return;

  const dots = [...dotsWrap.querySelectorAll('[data-auth-dot]')];
  if (dots.length !== slides.length) return;
  dotsWrap.hidden = false;

  let index = Math.max(0, slides.findIndex(slide => slide.classList.contains('is-active')));

  const show = next => {
    index = (next + slides.length) % slides.length;
    slides.forEach((slide, i) => slide.classList.toggle('is-active', i === index));
    captions.forEach((caption, i) => { caption.hidden = i !== index; });
    dots.forEach((dot, i) => dot.setAttribute('aria-selected', i === index ? 'true' : 'false'));
  };

  dots.forEach((dot, i) => {
    dot.addEventListener('click', () => {
      stopAuto();
      show(i);
    });
  });

  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let timer = null;
  const stopAuto = () => {
    if (timer) {
      window.clearInterval(timer);
      timer = null;
    }
  };
  if (!reduced) {
    timer = window.setInterval(() => {
      if (!document.hidden) show(index + 1);
    }, 8000);
  }
})();
