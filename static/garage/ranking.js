/* A drop uses the same validated POST as the native rank selector. */
(() => {
  'use strict';
  const rail = document.querySelector('[data-rail]');
  if (!rail || !HTMLFormElement.prototype.requestSubmit) return;
  const slots = () => [...rail.querySelectorAll('[data-slot]')];
  if (slots().length < 2) return;
  const status = document.querySelector('[data-rank-status]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let drag, frame, suppressClick;

  function announce(text) {
    if (status) status.textContent = text;
  }

  function rank(slot, target) {
    const form = slot.querySelector('form[data-rank]');
    const select = form.elements.position;
    if (select.matches(':disabled') || target === slots().indexOf(slot)) return;
    select.value = String(target + 1);
    announce('Moving to rank ' + select.value + '.');
    form.requestSubmit();
  }

  // Keep the list in its original order until the server accepts the drop.
  function highlight() {
    const {x, y, items} = drag;
    const box = rail.getBoundingClientRect();
    const inside = y >= box.top && y <= box.bottom && x >= box.left && x <= box.right;
    let nearest = -1, distance = Infinity;
    if (inside) items.forEach((item, i) => {
      const rect = item.getBoundingClientRect();
      const delta = Math.abs(x - (rect.left + rect.right) / 2);
      if (delta < distance) { distance = delta; nearest = i; }
    });
    if (nearest !== drag.target) {
      items[drag.target]?.classList.remove('is-target');
      items[nearest]?.classList.add('is-target');
      drag.target = nearest;
      announce(inside ? 'Drop at rank ' + (nearest + 1) + '.' : 'Release to cancel.');
    }
    const edge = Math.min(60, box.width / 5);
    return inside ? (Math.max(0, x - box.right + edge) - Math.max(0, box.left + edge - x)) / edge : 0;
  }

  function track(now) {
    const speed = highlight();
    const elapsed = drag.time ? Math.min(32, now - drag.time) : 16;
    drag.time = now;
    frame = 0;
    if (!speed) return;
    const before = rail.scrollLeft;
    rail.scrollLeft += Math.sign(speed) * Math.max(1, Math.abs(speed) * elapsed * (reduced.matches ? .25 : .62));
    if (rail.scrollLeft !== before) frame = requestAnimationFrame(track);
  }

  function finish(event) {
    if (!drag || (event.pointerId != null && event.pointerId !== drag.id)) return;
    const {handle, id, slot, items, active} = drag;
    const drop = event.type === 'pointerup';
    if (active && drop) {
      drag.x = event.clientX;
      drag.y = event.clientY;
      highlight();
    }
    const target = drag.target;
    drag = null;
    if (handle.hasPointerCapture(id)) handle.releasePointerCapture(id);
    if (active || !drop) suppressClick = handle;
    if (!active) return;
    cancelAnimationFrame(frame);
    frame = 0;
    rail.classList.remove('is-ranking');
    slot.classList.remove('is-dragging');
    items[target]?.classList.remove('is-target');
    if (drop && target >= 0 && items[target] !== slot) rank(slot, target);
    else announce('Ranking unchanged.');
  }

  rail.addEventListener('pointerdown', event => {
    const handle = event.target.closest('[data-handle]');
    if (!handle || handle.disabled || drag || !event.isPrimary || event.button !== 0) return;
    suppressClick = null;
    handle.setPointerCapture(event.pointerId);
    drag = {id: event.pointerId, handle, slot: handle.closest('[data-slot]'), items: slots(), start: event.clientX};
  });
  rail.addEventListener('pointermove', event => {
    if (event.pointerId !== drag?.id) return;
    drag.x = event.clientX;
    drag.y = event.clientY;
    if (!drag.active) {
      if (Math.abs(drag.x - drag.start) < 6) return;
      drag.active = true;
      rail.classList.add('is-ranking');
      drag.slot.classList.add('is-dragging');
    }
    if (!frame) frame = requestAnimationFrame(track);
  });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) rail.addEventListener(type, finish);
  window.addEventListener('blur', finish);
  document.addEventListener('keydown', event => {
    if (drag && event.key === 'Escape') finish(event);
  });

  for (const handle of rail.querySelectorAll('[data-handle]')) {
    const slot = handle.closest('[data-slot]');
    handle.hidden = false;
    handle.setAttribute('aria-keyshortcuts', 'ArrowLeft ArrowRight Home End');
    handle.addEventListener('click', event => {
      if (event.detail && suppressClick === handle) return;
      const select = slot.querySelector('form[data-rank] select[name="position"]');
      const details = select.closest('details');
      if (details) details.open = true;
      select.focus();
    });
    handle.addEventListener('keydown', event => {
      if (drag || event.altKey || event.ctrlKey || event.metaKey) return;
      const items = slots(), index = items.indexOf(slot);
      const moves = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: items.length - 1};
      if (!Object.hasOwn(moves, event.key)) return;
      event.preventDefault();
      if (!event.repeat) rank(slot, Math.max(0, Math.min(items.length - 1, moves[event.key])));
    });
  }
})();
