import { guideSpec } from './guide-spec.js';
import { crankpins } from './guide-mechanism.js';

const root = document.querySelector('[data-comparison]');
const find = selector => root.querySelector(selector);
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const modes = [...root.querySelectorAll('[data-view]')];
const playButtons = [...root.querySelectorAll('.ec-action')];
const rpm = find('#ec-rpm');
const angle = find('#ec-angle');
const link = find('.ec-link');
const hint = find('[data-hint]');
const speed = find('[data-speed]');
const degrees = find('[data-degrees]');
const average = new Intl.NumberFormat('en-US', {maximumFractionDigits: 1});

// Both crankshafts, both cylinder maps and the 720° scrubber use one clock.
// Turns are measured from top dead centre of each model's reference piston.
let turns = angle.valueAsNumber / 360;
let playing = !reduced.matches;
let linked = true;
let view = 'assembled';
let frame = 0, previous = 0;
let inView = false, stageVisible = false;

function cylinderMap(spec) {
  const plan = find('[data-banks="' + spec.slug + '"]');
  const bores = crankpins(spec).flatMap(pin => pin.bores);
  const lamps = [];
  for (const row of spec.rows) {
    const strip = document.createElement('div');
    for (const z of row.z) {
      const {start} = bores.find(bore => bore.angle === row.angle && bore.z === z);
      const lamp = document.createElement('i');
      strip.append(lamp);
      lamps.push({lamp, start});
    }
    plan.append(strip);
  }
  return () => {
    for (const item of lamps) {
      const phase = Math.floor(((turns - item.start + 4) % 2) * 2);
      if (phase !== item.phase) {
        item.lamp.dataset.phase = phase;
        item.phase = phase;
      }
    }
  };
}

const engines = [...root.querySelectorAll('[data-engine]')].map(panel => {
  const spec = guideSpec(panel.dataset.engine);
  const image = panel.querySelector('[data-still]');
  const canvas = panel.querySelector('canvas');
  const rate = panel.querySelector('[data-rate]');
  const update = cylinderMap(spec);
  const pulse = panel.querySelector('.ec-rate path').cloneNode();
  pulse.classList.add('ec-trace');
  panel.querySelector('.ec-rate svg').append(pulse);
  image.dataset.assembled = image.getAttribute('src');
  const description = panel.querySelector('.ec-car').textContent.trim() + ' engine';
  return {image, canvas, rate, pulse, update, spec, description, scene: null};
});

function fill(control) {
  const progress = (control.valueAsNumber - control.min) / (control.max - control.min);
  control.style.setProperty('--pct', progress * 100 + '%');
}

function throttle() {
  const value = rpm.valueAsNumber;
  speed.textContent = value.toLocaleString('en-US');
  fill(rpm);
  const rates = engines.map(({rate, spec}) => {
    rate.textContent = average.format(value * spec.count / 120);
    return rate.textContent;
  });
  rpm.setAttribute('aria-valuetext', speed.textContent + ' RPM. Power strokes per second, W16 ' +
    rates[0] + ', flat-six ' + rates[1] + '.');
}

function updateCycle() {
  const position = Math.round(turns * 360);
  if (degrees.textContent !== position + '°' || !angle.hasAttribute('aria-valuetext')) {
    angle.value = position;
    angle.setAttribute('aria-valuetext', position + ' degrees');
    degrees.textContent = position + '°';
    fill(angle);
  }
  for (const engine of engines) {
    engine.update();
    if (stageVisible) engine.pulse.setAttribute('stroke-dashoffset', 5 - (turns % 1) * 100);
  }
}

function request() {
  if (!frame && inView && !document.hidden) frame = requestAnimationFrame(draw);
}

function draw(now) {
  frame = 0;
  const dt = previous ? (now - previous) / 1000 : 0;
  previous = now;
  // Show 1/120 speed, independent of the display's frame rate.
  if (playing) turns = (turns + dt * rpm.valueAsNumber / (60 * 120)) % 2;
  updateCycle();
  let moving = false;
  if (stageVisible) {
    for (const engine of engines) {
      if (engine.scene?.draw(turns, dt, reduced.matches)) moving = true;
    }
  }
  if (moving || playing) request();
  else previous = 0;
}

function sync() {
  previous = 0;
  cancelAnimationFrame(frame);
  frame = 0;
  request();
}

function run(value) {
  playing = value;
  root.toggleAttribute('data-playing', value);
  for (const button of playButtons) {
    const label = (value ? 'Pause' : 'Play') + ' engines';
    button.setAttribute('aria-label', label);
    button.title = label;
  }
  sync();
}

function rotation(value) {
  linked = value;
  link.setAttribute('aria-pressed', String(linked));
  link.title = linked ? 'Unlink rotation' : 'Link rotation';
  hint.textContent = linked ? 'Drag either engine to rotate both.' : 'Drag each engine independently.';
}

function showImage(engine) {
  const {image, canvas} = engine;
  canvas.hidden = true;
  image.src = image.dataset[view];
  image.alt = engine.description + ', ' + view;
  image.hidden = false;
}

function select(mode) {
  view = mode;
  root.dataset.mode = mode;
  for (const button of modes) button.setAttribute('aria-pressed', String(button.dataset.view === mode));
  for (const engine of engines) {
    if (engine.scene) engine.scene.select(view);
    else showImage(engine);
  }
  request();
}

function gestures(engine) {
  const {canvas} = engine;
  function rotate(x, y) {
    for (const other of engines) {
      if (linked || engine === other) other.scene?.rotate(x, y);
    }
    request();
  }
  let drag;
  canvas.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    canvas.setPointerCapture(event.pointerId);
    drag = event;
  });
  canvas.addEventListener('lostpointercapture', () => drag = null);
  canvas.addEventListener('pointermove', event => {
    if (event.pointerId !== drag?.pointerId) return;
    const scale = 5 / canvas.clientWidth;
    rotate((drag.clientX - event.clientX) * scale, (event.clientY - drag.clientY) * scale);
    drag = event;
  });
  const arrows = {ArrowLeft: [.18,0], ArrowRight: [-.18,0], ArrowUp: [0,.14], ArrowDown: [0,-.14]};
  canvas.addEventListener('keydown', event => {
    if (event.key === 'Home') {
      if (linked) select(view);
      else engine.scene.select(view);
    } else if (arrows[event.key]) rotate(...arrows[event.key]);
    else return;
    event.preventDefault();
    request();
  });
}

// Use the same representation on both sides if either graphics context fails.
function fallback() {
  for (const engine of engines) {
    engine.scene?.dispose();
    engine.scene = null;
    showImage(engine);
  }
  link.hidden = true;
  hint.textContent = 'Static views. Follow the cylinder cycle below.';
}

async function studio() {
  const contexts = engines.map(({canvas}) => canvas.getContext('webgl2', {
    alpha: true, antialias: true, powerPreference: 'low-power',
  }));
  if (!contexts.every(Boolean)) return fallback();
  const {createScene} = await import('./guide-scene.js');
  for (const [index, engine] of engines.entries()) {
    const {canvas, spec, image} = engine;
    const scene = createScene(canvas, contexts[index], spec);
    engine.scene = scene;
    canvas.hidden = false;
    scene.resize();
    scene.select(view);
    scene.draw(turns, 0, true);
    image.hidden = true;
    gestures(engine);
    canvas.addEventListener('webglcontextlost', fallback, {once: true});
  }
  const resize = new ResizeObserver(() => {
    for (const engine of engines) engine.scene?.resize();
    request();
  });
  resize.observe(find('.ec-theatre'));
  link.hidden = false;
  rotation(true);
  sync();
}

for (const button of modes) button.addEventListener('click', () => select(button.dataset.view));
for (const button of playButtons) button.addEventListener('click', () => run(!playing));
link.addEventListener('click', () => {
  rotation(!linked);
  if (linked) select(view);
});
rpm.addEventListener('input', throttle);
angle.addEventListener('input', () => {
  run(false);
  turns = angle.valueAsNumber / 360;
  updateCycle();
});
find('.ec-reset').addEventListener('click', () => {
  rpm.value = rpm.defaultValue;
  throttle();
  turns = Number(angle.defaultValue) / 360;
  updateCycle();
  if (!link.hidden) rotation(true);
  select('assembled');
  run(!reduced.matches);
});
const viewport = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (entry.target === root) inView = entry.isIntersecting;
    else stageVisible = entry.isIntersecting;
  }
  sync();
});
viewport.observe(root);
viewport.observe(find('.ec-theatre'));
document.addEventListener('visibilitychange', sync);
reduced.addEventListener('change', () => { if (reduced.matches) run(false); });
window.addEventListener('pagehide', event => {
  if (!event.persisted) {
    cancelAnimationFrame(frame);
    for (const engine of engines) engine.scene?.dispose();
  }
});
for (const selector of ['.ec-modes', '.ec-console', '.ec-note', '.ec-cycle']) find(selector).hidden = false;
throttle();
updateCycle();
run(playing);
studio().catch(fallback);
