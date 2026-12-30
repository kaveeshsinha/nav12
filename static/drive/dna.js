/* The server renders a complete profile. Motion adds no new information. */
(() => {
  'use strict';
  const root = document.querySelector('[data-profile]');
  if (!root) return;
  const find = selector => root.querySelector(selector);
  const all = selector => [...root.querySelectorAll(selector)];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const motion = () => !reduced.matches && !!Element.prototype.animate;
  const ease = 'cubic-bezier(.2,.8,.22,1)';
  function reveal(node, from, duration, delay = 0) {
    if (node && motion()) node.animate([from, {}], {duration, delay, easing:ease, fill:'backwards'});
  }

  // Match the native disclosures to the six chart points and labelled controls.
  const traits = all('.dn-trait');
  const axes = all('.dn-axis');
  const points = all('.dn-point');
  function highlight(active) {
    axes.forEach((axis, i) => {
      axis.setAttribute('aria-pressed', String(i === active));
      points[i].classList.toggle('is-active', i === active);
    });
  }
  traits.forEach((trait, index) => {
    const axis = axes[index];
    axis.disabled = false;
    axis.addEventListener('click', () => { trait.open = !trait.open; });
    trait.addEventListener('toggle', () => {
      if (trait.open) {
        traits.forEach(other => { if (other !== trait) other.open = false; });
        reveal(trait.querySelector('p'), {opacity:0, translate:'0 -5px'}, 320);
      }
      highlight(traits.findIndex(item => item.open));
    });
  });
  highlight(traits.findIndex(item => item.open));
  if (!motion()) return;
  reduced.addEventListener('change', () => {
    if (reduced.matches) root.getAnimations({subtree:true}).forEach(a => a.cancel());
  }, {once:true});
  reveal(find('.dn-waves'), {opacity:0, translate:'-4% 0', scale:'1 .75'}, 1760);
  reveal(find('.dn-scene .sr-model'), {opacity:0, translate:'6% 0', scale:'.95'}, 1250, 140);
  all('.dn-headline > *, .dn-hero-match, .dn-lower .dn-actions, .dn-choices').forEach(
    (node,i) => reveal(node, {opacity:0, translate:'0 16px'}, 820, 80 + i*100)
  );
  const counter = find('[data-points]');
  if (counter) {
    const target = Number(counter.textContent);
    const dial = find('[data-dial]');
    const start = performance.now();
    function paint(now) {
      const fraction = motion() ? Math.min(1, Math.max(0, (now-start-300)/1200)) : 1;
      const score = target * (1 - (1-fraction)**3);
      dial.style.strokeDasharray = score + ' 100';
      counter.textContent = Math.round(score);
      if (fraction < 1) requestAnimationFrame(paint);
    }
    requestAnimationFrame(paint);
  }
  function enter(section) {
    if (section.classList.contains('dn-traits')) {
      reveal(find('.dn-shape'), {opacity:0, scale:'.12',strokeDasharray:'0 100'}, 1050, 120);
      points.forEach((node,i) => reveal(node, {opacity:0}, 470, 600 + i*45));
      all('.dn-meter i').forEach((node,i) => reveal(node, {scale:'0 1'}, 990, i*70));
    } else {
      all('.dn-side .sr-model,.dn-perfect .sr-model').forEach((car,i) =>
        reveal(car, {opacity:0, translate:(i ? '10%' : '-10%')+' 0',scale:'.92'}, 1280, 90 + i*140));
      all('.dn-orbit').forEach((ring,i) =>
        reveal(ring,{translate:(i ? '35%' : '-35%')+' 0', opacity:0}, 1420));
      reveal(find('.dn-emblem'), {scale:'.68', opacity:0}, 750, 580);
      reveal(find('.dn-message'), {translate:'0 10px', opacity:0}, 760, 470);
    }
  }
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          observer.unobserve(entry.target);
          enter(entry.target);
        }
      }
    }, {rootMargin:'0px 0px -18% 0px', threshold:.15});
    all('[data-section]').forEach(section => observer.observe(section));
  }
})();
