(() => {
  'use strict';

  const root = document.querySelector('[data-xray]');
  if (!root) return;

  const find = selector => root.querySelector(selector);
  const all = selector => root.querySelectorAll(selector);
  const points = all('[data-xr-select]');
  const modes = all('[data-xr-view]');
  const leaders = all('[data-xr-line]');
  const motion = find('[data-xr-motion]');
  const opacity = find('[data-xr-shell]');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

  function select(part) {
    root.dataset.selected = part;
    points.forEach(button => button.setAttribute('aria-pressed', button.dataset.xrSelect === part));
    all('[data-xr-part]').forEach(item => item.classList.toggle('is-lit', item.dataset.xrPart === part));
    leaders.forEach(line => line.classList.toggle('is-lit', line.dataset.xrLine === part));
    all('[data-xr-info]').forEach(note => { note.hidden = note.dataset.xrInfo !== part; });
  }

  // Keep each label tethered to its own moving component across view changes.
  const anchors = Array.from(leaders, group => {
    const dot = group.querySelector('circle');
    const name = group.dataset.xrLine;
    const button = find('[data-xr-select="' + name + '"]');
    return {
      dot, path: group.querySelector('path'),
      dx: Number(group.dataset.dx), dy: Number(group.dataset.dy),
      x: Number(dot.getAttribute('cx')), y: Number(dot.getAttribute('cy')),
      labelX: parseFloat(button.style.left) * 10,
      above: button.classList.contains('xr-top')
    };
  });

  function setView(view) {
    const exploded = view === 'exploded';
    root.classList.toggle('is-exploded', exploded);
    modes.forEach(button => button.setAttribute('aria-pressed', button.dataset.xrView === view));
    anchors.forEach(anchor => {
      const {dot, path, above, labelX} = anchor;
      const x = anchor.x + (exploded ? anchor.dx : 0);
      const y = anchor.y + (exploded ? anchor.dy : 0);
      dot.setAttribute('cx', x);
      dot.setAttribute('cy', y);
      path.setAttribute('d', `M${labelX} ${above ? 0 : 400}V${above ? 38 : 360}L${x} ${y + (above ? -17 : 19)}V${y}`);
    });
  }

  function setPlaying(playing) {
    root.classList.toggle('is-playing', playing);
    motion.setAttribute('aria-label', (playing ? 'Pause' : 'Play') + ' power flow');
  }

  function setOpacity() {
    const value = opacity.value;
    root.style.setProperty('--xr-opacity', Number(value) / 100);
    opacity.setAttribute('aria-valuetext', value + '%');
    find('.xr-shell output').value = value + '%';
  }

  find('.xr-controls').hidden = false;
  points.forEach(button => {
    button.hidden = false;
    button.addEventListener('click', () => select(button.dataset.xrSelect));
  });
  all('[data-xr-part]').forEach(component => {
    component.addEventListener('click', () => select(component.dataset.xrPart));
  });
  modes.forEach(button => button.addEventListener('click', () => setView(button.dataset.xrView)));
  opacity.addEventListener('input', setOpacity);
  motion.addEventListener('click', () => setPlaying(!root.classList.contains('is-playing')));
  reduced.addEventListener('change', () => setPlaying(!reduced.matches));

  setOpacity();
  select('engine');
  setPlaying(!reduced.matches);
  root.classList.add('is-ready');
})();
