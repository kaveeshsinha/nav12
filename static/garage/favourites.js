/* The same member-only POST works with or without this enhancement. */
(() => {
  'use strict';
  const toast = document.querySelector('[data-garage-toast]');
  if (!toast || !window.fetch) return;
  const undo = toast.querySelector('[data-undo]');
  const login = toast.querySelector('a');
  const image = toast.querySelector('img');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let current, timer;

  // Native fragment navigation works without JS. Keep keyboard focus with the
  // requested car even when returning from a different authentication tab.
  if (location.hash.startsWith('#save-')) {
    const button = document.getElementById(location.hash.slice(1));
    if (button?.matches('.nv-favourite-button')) button.focus({preventScroll:true});
  }

  function dismiss() {
    clearTimeout(timer);
    if (toast.contains(document.activeElement)) current?.form.querySelector('button').focus({preventScroll:true});
    current = null;
    toast.hidden = true;
  }

  function scheduleDismiss() {
    clearTimeout(timer);
    if (!toast.matches(':hover, :focus-within')) timer = setTimeout(dismiss, 8000);
  }

  function animate(element, frames, duration) {
    if (!reduced.matches && element?.animate) {
      element.animate(frames, {duration, easing:'cubic-bezier(.22,.8,.24,1)'});
    }
  }

  function notify(form, message, {revert = false, position, expired = false} = {}) {
    const {thumb, label} = form.dataset;
    current = {form, position};
    image.hidden = !thumb;
    if (thumb) image.src = thumb;
    undo.hidden = !revert;
    login.hidden = !expired;
    if (expired) login.href = '/login?' + new URLSearchParams({next:form.elements.next.value});
    // Keep the tapped heart visible when it sits at the bottom of a phone.
    toast.classList.toggle('nv-feedback-high', form.getBoundingClientRect().bottom > innerHeight - 126);
    toast.hidden = false;
    toast.querySelector('strong').textContent = label;
    toast.querySelector('span').textContent = message;
    animate(toast, [{opacity:0, transform:'translateY(14px) scale(.97)'}, {opacity:1, transform:'none'}], 330);
    scheduleDismiss();
  }

  function update(form, result) {
    const {slug, saved, count} = result;
    const button = form.querySelector('button');
    form.setAttribute('action', saved ? form.dataset.remove : form.dataset.add);
    button.classList.toggle('is-saved', saved);
    button.setAttribute('aria-pressed', String(saved));
    button.querySelector('span').textContent = saved ? 'Saved to garage' : 'Save to garage';
    animate(button.querySelector('svg'), [{scale:'.82'}, {scale:'1.26',offset:.4}, {scale:'1'}], 440);
    const badge = document.querySelector('.nv-garage-count');
    if (badge) {
      badge.textContent = count;
      animate(badge, [{scale:'.85'}, {scale:'1.17',offset:.4}, {scale:'1'}], 390);
    }
    const shortcut = document.querySelector('[data-saved-link]');
    if (shortcut?.dataset.savedLink === slug) {
      shortcut.hidden = !saved;
      document.querySelector('[data-compare-save]').hidden = saved;
    }
    if (result.changed) document.dispatchEvent(new CustomEvent('garage:changed'));
  }

  async function submit(form, reversing, rank) {
    const body = new FormData(form);
    if (rank) body.set('restore_position', rank);
    try {
      const response = await fetch(form.action, {
        method:'POST', mode:'same-origin', body, headers:{Accept:'application/json'}
      });
      if (response.redirected || response.status === 401) {
        notify(form, 'Log in again to update your garage.', {expired:true});
        return;
      }
      if (!response.ok) throw new Error();
      const result = await response.json();
      if (result.slug !== form.dataset.slug || typeof result.saved !== 'boolean' ||
          !Number.isInteger(result.count)) throw new Error();
      update(form, result);
      const message = result.saved ? 'Saved to My Garage' : 'Removed from My Garage';
      notify(form, reversing ? 'Change undone' : message, {
        revert:result.changed && !reversing, position:result.saved ? null : result.position
      });
    } catch {
      notify(form, 'Update unconfirmed. Refresh to check your garage.');
    } finally {
      form.removeAttribute('aria-busy');
    }
  }

  // Apply mutations in tap order. A slow first response must never roll the
  // badge back, and double taps must never turn a save into a removal.
  let sequence = Promise.resolve();
  function enqueue(form, reversing = false, rank = null) {
    if (form.hasAttribute('aria-busy')) return;
    form.setAttribute('aria-busy', 'true');
    dismiss();
    sequence = sequence.then(() => submit(form, reversing, rank));
  }
  document.addEventListener('submit', event => {
    if (!event.target.matches('.nv-favourite-form')) return;
    event.preventDefault();
    enqueue(event.target);
  });
  undo.addEventListener('click', () => {
    if (current) enqueue(current.form, true, current.position);
  });
  toast.querySelector('[data-dismiss]').addEventListener('click', dismiss);
  toast.addEventListener('keydown', event => { if (event.key === 'Escape') dismiss(); });
  toast.addEventListener('focusin', () => clearTimeout(timer));
  toast.addEventListener('focusout', () => requestAnimationFrame(scheduleDismiss));
  toast.addEventListener('pointerenter', () => clearTimeout(timer));
  toast.addEventListener('pointerleave', scheduleDismiss);
  window.addEventListener('pagehide', dismiss);
})();
