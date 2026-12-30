(() => {
  'use strict';
  const tunnel = document.querySelector('[data-wind]');
  if (!tunnel) return;
  const find = selector => tunnel.querySelector(selector);
  const canvas = find('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const speed = find('#wind-speed');
  const output = find('#wind-output');
  const pause = find('[data-wind-pause]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const title = find('#wt-title');
  const views = {
    side: ['Over the roof', 'Air sweeps up the windscreen and separates at the tail, leaving a swirling wake.'],
    overhead: ['Around the shoulders', 'The nose splits the oncoming air. Follow the two streams around the flanks as they rejoin behind the car.'],
    rear: ['Inside the wake', 'Seen from behind, rolling air forms pairs of vortices. A steeper wing turns more air upwards in this sketch.']
  };

  let wing = 0;
  let paused = reduced.matches;
  let visible = true;
  let frame = 0;
  let previous = 0;
  let distance = 0;
  let lines = [];

  // Use the exact same SVG outlines as the drawings. Cache points once so
  // slider changes and animation never read layout or sample the DOM.
  function sample(path) {
    const length = path.getTotalLength();
    return Array.from({length: 201}, (_, i) => path.getPointAtLength(length * i / 200));
  }
  const roof = sample(find('[data-roof]'));
  const body = sample(find('[data-outline]'));
  const halfWidth = Number(find('.wt-overhead').dataset.shoulder);
  const tail = Number(find('.wt-side').dataset.tail);

  // These are illustrative tracer paths. A rounded envelope anticipates
  // the approaching surface and smooths out sharp features in the drawing.
  function profile(points, height) {
    const result = [];
    for (let x = -300; x <= 1300; x += 8) {
      let bound = 0;
      for (const p of points) {
        bound = Math.max(bound, height(p) - (x - p.x) ** 2 / 540);
      }
      result.push(bound);
    }
    return result;
  }
  const top = profile(roof, p => 267 - p.y);
  const sides = profile(body, p => -p.y * halfWidth / 174);
  const smooth = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);

  function line(path, warm, intensity, rate) {
    const i = lines.length;
    lines.push({path, warm, intensity, rate, offset: (i * 79.93) % 181, gap: 135 + i % 5 * 21});
  }
  function stream(points, yAt, warm, intensity, rate) {
    const path = new Path2D();
    const y = points.map((height, i) => yAt(i * 8 - 300, height));
    // Blend adjacent height samples to avoid a sharp bend where the
    // incoming stream meets the envelope around the nose.
    y.forEach((height, i) => {
      const x = i * 8 - 300;
      let sum = height * 10;
      for (let k = 1; k < 10; k++) {
        sum += ((y[i - k] ?? height) + (y[i + k] ?? height)) * (10 - k);
      }
      if (i) path.lineTo(x, sum / 100);
      else path.moveTo(x, sum / 100);
    });
    line(path, warm, intensity, rate);
  }

  function sideView() {
    for (let i = 0; i < 13; i++) {
      stream(top, (x, height) => {
        if (wing) {
          const tip = 267 - tail + 59 + wing;
          height = Math.max(height, tip - (x - 947) ** 2 / 590);
        }
        // The upper stream separates at the tail instead of turning back
        // into the wake. With the wing fitted it turns upwards earlier.
        const exit = wing ? tail - 59 - wing * 1.8 : tail + 17;
        const bend = smooth((x - 923) / 217);
        const rise = height * (1 - bend) + (267 - exit) * bend;
        return 255 - i * 27 - rise * (1 - i * .067);
      }, false, 1 - i * .049, 1.1 - i * .021);
    }
    for (let i = 0; i < 3; i++) {
      stream(top, x => 273 + i * 21 + (43 - i * 14) * smooth((x + 180) / 225)
        - (24 - i * 7) * smooth((x - 935) / 194), false, .86, 1.18);
    }
    for (let i = 0; i < 8; i++) {
      const path = new Path2D();
      const y = tail + 11 + i * (300 - tail) / 8;
      path.moveTo(945, y);
      for (let x = 950; x <= 1310; x += 4) {
        const t = (x - 950) / 352;
        const ripple = Math.sin(i * .85 + t * 10) * 19 + Math.sin(i * 2 + t * 24) * 9;
        path.lineTo(x, y + t * (237 - y) * .5 + ripple * Math.sqrt(t) - wing * t);
      }
      line(path, true, .94 - i % 3 * .12, .51 + i * .04);
    }
  }

  function overheadView() {
    for (const sign of [-1, 1]) {
      for (let i = 0; i < 8; i++) {
        stream(sides, (x, height) => {
          const spread = Math.max(height, wing ? 182 - (x - 940) ** 2 / 520 : 0);
          const exit = smooth((x - 940) / 345);
          return 179 + sign * (12 + i * 31 + spread * (1 - i * .108) * (1 - exit * .6) + 42 * exit);
        }, false, 1 - i * .086, 1.12 - i * .032);
      }
      for (let i = 0; i < 6; i++) {
        const path = new Path2D();
        const y = 179 + sign * (20 + i * 24);
        path.moveTo(941, y);
        for (let x = 945; x <= 1310; x += 4) {
          const t = (x - 945) / 352;
          path.lineTo(x, y + (179 - y) * .51 * t + sign * Math.sin(i + t * 17) * t * (31 + wing));
        }
        line(path, true, .87, .6 + i * .065);
      }
    }
  }

  function rearView() {
    for (const sign of [-1, 1]) {
      for (let i = 0; i < 10; i++) {
        const path = new Path2D();
        const outer = 500 + sign * 812;
        const y = 60 + i * 30;
        path.moveTo(outer, y);
        path.bezierCurveTo(500 + sign * 467, y, 500 + sign * (345 + i * 18), 47 + i * 21 - wing,
          500 + sign * (91 + i * 36), 0 - wing - i * 7);
        line(path, false, .84, .8 + i * .037);
      }
      for (let i = 0; i < 8; i++) {
        const path = new Path2D();
        for (let j = 0; j <= 192; j++) {
          const t = j / 192;
          const a = t * 11.5 + i * .15;
          const radius = (152 + wing + i * 6) * (1 - t) + 3;
          const x = 500 + sign * (345 + Math.cos(a) * radius * 1.23);
          const y = 205 - wing * 1.9 + Math.sin(a) * radius * .74;
          if (j) path.lineTo(x, y);
          else path.moveTo(x, y);
        }
        line(path, true, .82, .71 + i * .024);
      }
    }
  }

  function rebuild() {
    lines = [];
    const view = tunnel.dataset.view;
    if (view === 'side') sideView();
    else if (view === 'overhead') overheadView();
    else rearView();
    title.textContent = view[0].toUpperCase() + view.slice(1) + ' view of the ' + title.dataset.vehicle;
    tunnel.classList.toggle('wt-has-wing', wing > 0);
    find('[data-blade]').setAttribute('transform', 'rotate(' + -wing + ')');
    update();
  }

  function render() {
    if (!canvas.width || !canvas.height) return;
    ctx.clearRect(-275, -104, 1550, 530);
    if (!speed.valueAsNumber) return;
    const strength = Math.sqrt(speed.valueAsNumber / 320);
    const stroke = Math.max(1.5, 1300 / canvas.width);
    for (const l of lines) {
      ctx.strokeStyle = l.warm ? '#ffac68' : '#96deff';
      ctx.globalAlpha = (.16 + strength * .26) * l.intensity;
      ctx.lineWidth = stroke;
      ctx.setLineDash([]);
      ctx.stroke(l.path);
      ctx.globalAlpha = (.56 + strength * .43) * l.intensity;
      ctx.lineWidth = stroke * 1.46;
      ctx.setLineDash([14 + strength * 43, l.gap]);
      ctx.lineDashOffset = -distance * l.rate - l.offset;
      ctx.stroke(l.path);
    }
  }

  function step(now) {
    distance += Math.min(60, now - previous) * speed.valueAsNumber * .0025;
    previous = now;
    render();
    frame = requestAnimationFrame(step);
  }

  function update() {
    const value = speed.valueAsNumber;
    // Qualitative directions only. Arrow lengths exaggerate low speeds
    // to keep the pair visible on the smallest screens.
    tunnel.classList.toggle('wt-loaded', wing > 0 && value > 0);
    const load = (value / 320) ** 2 * wing / 20;
    find('[data-drag]').setAttribute('d', 'M0 0H' + (44 + load * 97) + 'l-12 -8m12 8l-12 8');
    find('[data-down]').setAttribute('d', 'M0 0V' + (54 + load * 108) + 'l-8 -12m8 12l8 -12');
    output.value = value;
    speed.setAttribute('aria-valuetext', value + ' kilometres per hour');
    speed.style.setProperty('--speed', value / 3.2 + '%');
    tunnel.classList.toggle('wt-paused', paused);
    pause.setAttribute('aria-label', paused ? 'Resume airflow' : 'Pause airflow');
    const [heading, description] = views[tunnel.dataset.view];
    find('[data-wt-heading]').textContent = !value ? 'Still air' : heading;
    find('[data-wt-description]').textContent = !value ? 'Raise the wind speed to see air move around the body.' : description;
    find('[data-wt-load]').textContent = wing ? 'Test wing · ' + wing + '°' : 'Drag and downforce';
    find('[data-wt-wing]').textContent = !value ? 'With no wind, the air creates no drag or downforce.' : wing === 20 ?
      'A steeper test wing deflects the flow further upwards. The extra downforce comes with more drag.' : wing === 10 ?
      'The test wing turns air upwards. That pushes the rear down, increasing tyre load while adding drag.' :
      'Fit a test wing to turn air upwards. The reaction pushes the rear down and adds drag.';
    cancelAnimationFrame(frame);
    render();
    if (value && !paused && visible && !document.hidden) {
      previous = performance.now();
      frame = requestAnimationFrame(step);
    }
  }

  function resize() {
    const width = canvas.getBoundingClientRect().width;
    const scale = Math.min(width * Math.min(2, window.devicePixelRatio || 1), 2400) / 1550;
    canvas.width = Math.round(scale * 1550);
    canvas.height = Math.round(scale * 530);
    ctx.setTransform(scale, 0, 0, scale, 275 * scale, 104 * scale);
    ctx.lineCap = 'round';
    render();
  }

  for (const selector of ['[data-wind-view]', '[data-wing]']) {
    const buttons = tunnel.querySelectorAll(selector);
    buttons.forEach(button => button.addEventListener('click', () => {
      buttons.forEach(other => other.setAttribute('aria-pressed', String(button === other)));
      if (button.dataset.windView) tunnel.dataset.view = button.dataset.windView;
      else wing = Number(button.dataset.wing);
      rebuild();
    }));
  }
  pause.addEventListener('click', () => { paused = !paused; update(); });
  speed.addEventListener('input', update);
  reduced.addEventListener('change', () => { paused = reduced.matches; update(); });
  document.addEventListener('visibilitychange', update);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(canvas);
  new ResizeObserver(resize).observe(canvas);
  tunnel.classList.add('wt-ready');
  resize();
  rebuild();
})();
