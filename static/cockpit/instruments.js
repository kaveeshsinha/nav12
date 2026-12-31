(() => {
  const cluster = document.querySelector('.cp-cluster');
  if (!cluster) return;

  const all = selector => Array.from(cluster.querySelectorAll(selector));
  const pointers = all('[data-ci-pointer]').map(node => ({
    node,
    key: node.dataset.ciPointer,
    max: Number(node.dataset.ciMax),
    start: Number(node.dataset.ciStart),
    span: Number(node.dataset.ciEnd) - Number(node.dataset.ciStart)
  }));
  const values = all('[data-ci-value]');
  const bars = all('[data-ci-bar]');
  const arcs = all('[data-ci-arc]');
  const lamps = all('[data-ci-lamp]');
  const blades = all('.ci-blade');
  const limit = Number(cluster.dataset.ciLimit);
  const maxima = {
    rpm: limit,
    speed: Number(document.querySelector('[data-telemetry]').dataset.vmax),
    throttle: 1, brake: 1
  };
  const tracks = all('[data-ci-track]').map(node => ({
    node, key: node.dataset.ciTrack,
    max: Number(node.dataset.ciMax) || maxima[node.dataset.ciTrack]
  }));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const clamp = n => Math.min(1, Math.max(0, n));
  const rpmFormat = new Intl.NumberFormat('en-US', {maximumFractionDigits:0});
  const update = (node, name, value) => {
    if (node.getAttribute(name) !== value) node.setAttribute(name, value);
  };
  let lit = 0, gear = 0, blinkUntil = 0;

  window.paintCluster = state => {
    const sweep = reduced.matches ? 0 : state.sweep || 0;
    cluster.classList.toggle('ci-running', !!state.running || sweep > 0);
    for (const {node, key, max, start, span} of pointers) {
      const fraction = clamp(Math.max(sweep, state[key] / max));
      update(node, 'transform', 'rotate(' + (start + span * fraction) + ')');
    }
    for (const {node, key, max} of tracks) {
      const startup = key === 'rpm' || key === 'speed' ? sweep : 0;
      const fraction = clamp(Math.max(startup, state[key] / max));
      update(node, 'stroke-dasharray', fraction + ' 1');
    }
    for (const node of bars) {
      update(node, 'transform', 'scale(' + clamp(state[node.dataset.ciBar]) + ' 1)');
    }
    for (const node of arcs) {
      update(node, 'stroke-dasharray', (93 * clamp(state[node.dataset.ciArc])) + ' 360');
    }
    const readout = {
      rpm:rpmFormat.format(state.rpm),
      speed:String(Math.round(state.speed)),
      gear:state.gear ? String(state.gear) : 'N',
      brake:Math.round(state.brake * 100) + '%',
      throttle:Math.round(state.throttle * 100) + '%'
    };
    for (const node of values) {
      const text = readout[node.dataset.ciValue];
      if (node.textContent !== text) node.textContent = text;
    }
    const count = Math.round(lamps.length * clamp(Math.max(sweep, (state.rpm / limit - .55) / .43)));
    if (count !== lit) {
      lamps.forEach((lamp, i) => lamp.setAttribute('opacity', i < count ? '1' : '0'));
      lit = count;
    }
    if (state.gear !== gear && state.running && !reduced.matches) {
      blinkUntil = performance.now() + 155;
      blades.forEach((blade, i) => blade.classList.toggle('ci-pulse', i === Number(state.gear > gear)));
    }
    gear = state.gear;
    if (blinkUntil && (performance.now() >= blinkUntil || !state.running)) {
      blades.forEach(blade => blade.classList.remove('ci-pulse'));
      blinkUntil = 0;
    }
  };
})();
