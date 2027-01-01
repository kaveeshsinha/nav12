/* Cross-document transitions keep real links, history and scroll restoration.
   Pair only the photograph being opened. The rest of the page can dissolve. */
(() => {
  'use strict';
  if (!('onpagereveal' in window) || !window.navigation) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const root = document.documentElement;
  const modelPath = /^\/cars\/[a-z0-9-]+$/;

  function cardPhoto(path) {
    // The featured model also appears in the grid. Prefer the visible cover
    // when the visitor opens it, and the matching card for fragment returns.
    const cover = document.querySelector(`.nv-cover a[href="${path}"]`)?.closest('.nv-cover');
    const link = document.querySelector(`.nv-card-link[href="${path}"], .dl-card > a[href="${path}"]`);
    if (cover && !location.hash.startsWith('#car-') && cover.getBoundingClientRect().bottom > 0 &&
        (cover.contains(document.activeElement) || !link || link.getBoundingClientRect().top >= innerHeight)) {
      return cover.querySelector('.nv-photo');
    }
    return link?.querySelector('.nv-photo') ||
      link?.closest('.ms-model')?.querySelector('.ms-angle:not([hidden]) .nv-photo');
  }

  function transition(event, other, leaving) {
    const view = event.viewTransition;
    if (!view) return;
    // A skipped transition (including a link to a non-participating page)
    // rejects ready even though ordinary navigation succeeded.
    view.ready.catch(() => {});
    if (!other?.url || reduced.matches) {
      view.skipTransition();
      return;
    }
    const path = new URL(other.url).pathname;
    // Same-list filtering and changes to the sort order stay immediate.
    if (path === location.pathname) {
      view.skipTransition();
      return;
    }
    const here = modelPath.test(location.pathname);
    const there = modelPath.test(path);
    if (here === there) return;
    let photo;
    if (here) {
      // Full-bleed covers include the gradient over the car, unlike cut-outs.
      photo = document.querySelector('.edition .sf-slide.is-current img') ||
        document.querySelector('.sf-stage');
    } else {
      photo = cardPhoto(path);
      // Capture the final geometry even when the browser applies the fragment
      // after pagereveal (brand timelines collapse during initial layout).
      if (!leaving && location.hash === '#car-' + path.slice('/cars/'.length)) {
        document.getElementById(location.hash.slice(1))?.scrollIntoView({behavior:'instant'});
      }
    }
    if (!photo) return;
    const rect = photo.getBoundingClientRect();
    if (rect.width === 0 || rect.bottom <= 0 || rect.top >= innerHeight) return;
    photo.style.viewTransitionName = 'nv-car';
    if (!leaving) {
      root.dataset.journey = here ? 'open' : 'return';
    }
    // The browser keeps the outgoing document alive for Back. Remove the
    // temporary name after capture so another card can own it next time.
    (leaving ? view.finished : view.ready).finally(() => {
      photo.style.removeProperty('view-transition-name');
    }).catch(() => {});
  }

  window.addEventListener('pageswap', event => {
    transition(event, event.activation?.entry, true);
  });
  window.addEventListener('pagereveal', event => {
    delete root.dataset.journey;
    transition(event, navigation.activation?.from, false);
  });
})();
