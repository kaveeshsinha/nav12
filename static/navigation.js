// Native disclosure handles activation and Tab order even without this script.
(() => {
  const profile = document.querySelector('#nv-header .nv-profile');
  if (!profile) return;

  const closeOutside = event => {
    if (profile.open && !profile.contains(event.target)) profile.open = false;
  };
  document.addEventListener('click', closeOutside);
  document.addEventListener('focusin', closeOutside);
  document.addEventListener('keydown', event => {
    if (!profile.open || event.key !== 'Escape') return;
    profile.open = false;
    profile.querySelector('summary').focus({preventScroll: true});
  });
  window.addEventListener('pagehide', () => { profile.open = false; });
})();
