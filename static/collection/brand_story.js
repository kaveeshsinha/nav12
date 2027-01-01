/* Without scripting, the timeline and both layouts are ordinary consecutive sections. */
(() => {
  'use strict';

  function onSwipe(surface, move) {
    let start;
    surface.addEventListener('touchstart', event => {
      start = event.touches.length === 1 ? event.touches[0] : null;
    }, {passive: true});
    surface.addEventListener('touchcancel', () => { start = null; }, {passive: true});
    surface.addEventListener('touchend', event => {
      if (!start) return;
      const dx = event.changedTouches[0].clientX - start.clientX;
      const dy = event.changedTouches[0].clientY - start.clientY;
      start = null;
      if (Math.abs(dx) > Math.max(50, 1.5 * Math.abs(dy))) move(dx < 0 ? 1 : -1);
    });
  }

  function prepareImage(frame) {
    const image = frame.querySelector('img');
    image.loading = 'eager';
    // The catalogue's error handler supplies a readable fallback if decoding fails.
    return image.decode().catch(() => {});
  }

  document.querySelectorAll('[data-switcher]').forEach(section => {
    const list = section.querySelector('[data-tabs]');
    const tabs = [...list.querySelectorAll('button')];
    const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
    const controls = section.querySelector('.ms-controls');
    const panelGroup = section.querySelector('.ms-panels');
    let current = 0;

    async function select(index, focus = false) {
      current = (index + tabs.length) % tabs.length;
      if (focus) tabs[current].focus({preventScroll: true});
      const panel = panels[current];
      // Move the year marker immediately. Keep the previous photograph in
      // place until the latest selection has decoded, even on rapid swipes.
      list.style.setProperty('--current', current);
      if (panel.hidden && panel.querySelector('img')) {
        panelGroup.setAttribute('aria-busy', 'true');
        await prepareImage(panel);
        if (panel !== panels[current]) return;
      }
      panelGroup.removeAttribute('aria-busy');
      tabs.forEach((tab, i) => {
        tab.setAttribute('aria-selected', i === current);
        tab.tabIndex = i === current ? 0 : -1;
        panels[i].hidden = i !== current;
      });
    }

    list.hidden = false;
    list.setAttribute('role', 'tablist');
    list.style.setProperty('--step', 100 / tabs.length + '%');
    tabs.forEach((tab, i) => {
      tab.id = 'tab-' + panels[i].id;
      tab.setAttribute('role', 'tab');
      panels[i].setAttribute('role', 'tabpanel');
      panels[i].setAttribute('aria-labelledby', tab.id);
      tab.addEventListener('click', () => select(i));
    });
    list.addEventListener('keydown', event => {
      const keys = {ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: tabs.length - 1};
      if (!Object.hasOwn(keys, event.key)) return;
      event.preventDefault();
      select(keys[event.key], true);
    });
    if (controls) {
      controls.hidden = false;
      if ('IntersectionObserver' in window && !navigator.connection?.saveData) {
        const warm = new IntersectionObserver(entries => {
          if (!entries.some(entry => entry.isIntersecting)) return;
          warm.disconnect();
          panels.forEach(prepareImage);
        });
        warm.observe(list);
      }
      section.querySelectorAll('.nv-photo').forEach(frame => {
        onSwipe(frame, step => select(current + step));
      });
      controls.querySelectorAll('button').forEach(button => {
        button.addEventListener('click', () => select(current + Number(button.dataset.step)));
      });
    }

    // Reveal a linked year before the browser attempts to scroll to a hidden panel.
    function selectFragment(hash, behavior = 'auto') {
      const index = panels.findIndex(panel => '#' + panel.id === hash);
      if (index < 0) return;
      select(index);
      section.scrollIntoView({block: 'start', behavior});
    }
    select(Math.max(0, panels.findIndex(panel => '#' + panel.id === location.hash)));
    // Native fragment scrolling lands on the panel. Keep its controls in view too.
    if (location.hash) {
      window.addEventListener('load', () => {
        requestAnimationFrame(() => selectFragment(location.hash, 'instant'));
      }, {once: true});
    }
    window.addEventListener('hashchange', () => selectFragment(location.hash));
    document.querySelectorAll('.ms-subject').forEach(link => {
      link.addEventListener('click', event => {
        if (!panels.some(panel => '#' + panel.id === link.hash) || event.ctrlKey || event.metaKey ||
            event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (location.hash !== link.hash) history.pushState(null, '', link.hash);
        selectFragment(link.hash);
        tabs[current].focus({preventScroll: true});
      });
    });
  });

  document.querySelectorAll('.ms-gallery').forEach(gallery => {
    const photos = [...gallery.querySelectorAll('.ms-angle')];
    if (photos.length < 2) return;
    const counter = gallery.querySelector('.ms-counter');
    const controls = gallery.querySelector('.ms-controls');
    let photo = 0;
    async function show(step) {
      photo = (photo + step + photos.length) % photos.length;
      const next = photos[photo];
      if (next.hidden) {
        gallery.setAttribute('aria-busy', 'true');
        await prepareImage(next);
        if (next !== photos[photo]) return;
      }
      gallery.removeAttribute('aria-busy');
      photos.forEach((item, index) => { item.hidden = index !== photo; });
      counter.textContent = (photo + 1) + ' / ' + photos.length;
    }
    show(0);
    onSwipe(gallery, show);
    controls.hidden = counter.hidden = false;
    controls.querySelectorAll('button').forEach(button => {
      button.addEventListener('click', () => show(Number(button.dataset.step)));
    });
  });

  if (!('IntersectionObserver' in window)) return;
  const enter = new IntersectionObserver(entries => {
    entries.forEach(({target, isIntersecting}) => {
      if (!isIntersecting) return;
      target.classList.add('ms-in');
      enter.unobserve(target);
    });
  });
  document.querySelectorAll('[data-enter]').forEach(item => enter.observe(item));

  const nav = document.querySelector('.ms-nav');
  const chapters = new IntersectionObserver(entries => {
    entries.forEach(({target, isIntersecting}) => {
      if (!isIntersecting) return;
      nav.querySelector('[aria-current]')?.removeAttribute('aria-current');
      nav.querySelector('a[href="#' + target.id + '"]').setAttribute('aria-current', 'location');
    });
  }, {rootMargin: '-18% 0px -60% 0px'});
  nav.querySelectorAll('a').forEach(link => chapters.observe(document.querySelector(link.hash)));
})();
