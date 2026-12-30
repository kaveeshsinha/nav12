import { installPicker } from './comparison-picker.js';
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

function cylinderMap(spec, plan) {
  plan.replaceChildren();
  plan.dataset.banks = spec.slug;
  plan.dataset.layout = spec.layout;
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

const cards = new Map([...root.querySelectorAll('[data-choice]')].map(card => [card.dataset.choice, card]));
const plans = root.querySelectorAll('.ec-plans article');
const engines = [...root.querySelectorAll('[data-engine]')].map((panel, i) => {
  const pulse = panel.querySelector('.ec-rate path').cloneNode();
  pulse.classList.add('ec-trace');
  panel.querySelector('.ec-rate svg').append(pulse);
  return {
    panel, pulse, plan: plans[i], scene: null,
    image: panel.querySelector('[data-still]'), canvas: panel.querySelector('canvas'),
    rate: panel.querySelector('[data-rate]'),
  };
});

// One pulse per power stroke in an average crank revolution.
function trace(count) {
  const half = 192 / count;
  return 'M0 20' + ('h' + (half - 6) + 'l2-4 2 6 2-19 3 33 2-19 2 3h' + (half - 7)).repeat(count / 2);
}

function populate(engine, slug) {
  const {panel, canvas, image, plan} = engine;
  const card = cards.get(slug);
  const {name, induction, pitch, guideUrl} = card.dataset;
  const car = card.querySelector('[data-car]').textContent;
  const spec = guideSpec(slug);
  engine.spec = spec;
  engine.car = car;
  engine.limit = Number(card.dataset.rpm);
  engine.update = cylinderMap(spec, plan.querySelector('.ec-map'));
  panel.dataset.engine = slug;
  panel.style.setProperty('--tone', spec.accent);
  panel.style.setProperty('--halo', spec.alloy);
  const pick = panel.querySelector('[data-pick]');
  pick.querySelector('span').textContent = car;
  pick.setAttribute('aria-label', 'Choose ' + pick.dataset.pick + ' engine, currently ' + car);
  panel.querySelector('h2').textContent = name;
  panel.querySelector('p').textContent = induction;
  for (const path of panel.querySelectorAll('.ec-rate path')) path.setAttribute('d', trace(spec.count));
  const poster = card.querySelector('img').getAttribute('src');
  image.dataset.assembled = poster;
  for (const mode of ['cutaway', 'exploded']) image.dataset[mode] = poster.replace(/\.webp$/, '-' + mode + '.webp');
  canvas.setAttribute('aria-label', car + ' engine. Drag or use the arrow keys to rotate. Home restores the view.');
  plan.querySelector('h3 [data-layout]').textContent = name;
  plan.querySelector('[data-turn]').textContent = spec.count / 2;
  plan.querySelector('p').textContent = pitch;
  const guide = plan.querySelector('a');
  guide.href = guideUrl;
  guide.querySelector('span').textContent = car;
}

function pairDetails() {
  const [more, fewer] = [...engines].sort((a, b) => b.spec.count - a.spec.count);
  const ratio = more.spec.count / fewer.spec.count;
  find('[data-difference]').textContent = ratio === 1 ?
    'At the same RPM, both engines deliver the same number of power strokes per second.' :
    'At the same RPM, the ' + more.car + ' delivers ' + Number(ratio.toFixed(2)) +
      ' times as many power strokes as the ' + fewer.car + '.';

  // Stay within the reference range shared by both guides.
  const maximum = Math.min(...engines.map(engine => engine.limit));
  rpm.max = maximum;
  const marks = find('.ec-marks');
  marks.replaceChildren();
  const mark = (value, label) => {
    const tick = document.createElement('span');
    tick.style.left = ((value - rpm.min) / (maximum - rpm.min) * 100) + '%';
    tick.textContent = label;
    marks.append(tick);
  };
  mark(Number(rpm.min), rpm.min);
  for (let n = 2000; n <= maximum - 900; n += 1000) mark(n, n / 1000 + 'k');
  mark(maximum, maximum.toLocaleString('en-US'));
  throttle();
  updateCycle();
}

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
  rpm.setAttribute('aria-valuetext', speed.textContent + ' RPM. Power strokes per second, ' +
    engines.map((engine, i) => engine.car + ' ' + rates[i]).join(', ') + '.');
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
  image.alt = engine.car + ' engine, ' + view;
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
  buildScene = null;
  for (const engine of engines) {
    engine.scene?.dispose();
    engine.scene = null;
    showImage(engine);
  }
  link.hidden = true;
  hint.textContent = 'Static views. Follow the cylinder cycle below.';
}

let buildScene;
function mount(engine) {
  const {canvas, image} = engine;
  engine.scene = buildScene(canvas, engine.context, engine.spec);
  canvas.hidden = false;
  engine.scene.resize();
  engine.scene.select(view);
  engine.scene.draw(turns, 0, true);
  image.hidden = true;
}

function changePair(pair) {
  const oldSpeed = rpm.valueAsNumber;
  const changed = engines.filter((engine, i) => engine.spec.slug !== pair[i]);
  // Retain the two canvases and their listeners across every selection.
  engines.forEach((engine, i) => {
    if (changed.includes(engine)) {
      engine.scene?.dispose();
      engine.scene = null;
      populate(engine, pair[i]);
    }
  });
  pairDetails();
  try {
    for (const engine of changed) {
      if (buildScene) mount(engine);
      else showImage(engine);
      if (!reduced.matches) engine.panel.querySelector('.ec-space').animate(
        [{opacity: .3, transform: 'scale(.94)'}, {opacity: 1, transform: 'none'}],
        {duration: 550, easing: 'cubic-bezier(.22,1,.36,1)'});
    }
  } catch {
    fallback();
  }
  if (linked) select(view);
  const message = engines.map(engine => engine.car).join(' and ');
  find('[data-status]').textContent = 'Comparing ' + message +
    (rpm.valueAsNumber < oldSpeed ? '. Speed limited to ' + rpm.max + ' RPM.' : '.');
  sync();
}

async function studio() {
  for (const engine of engines) {
    engine.context = engine.canvas.getContext('webgl2', {
      alpha: true, antialias: true, powerPreference: 'low-power',
    });
    if (!engine.context) return fallback();
  }
  const {createScene} = await import('./guide-scene.js');
  buildScene = createScene;
  for (const engine of engines) {
    mount(engine);
    gestures(engine);
    engine.canvas.addEventListener('webglcontextlost', fallback, {once: true});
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
for (const engine of engines) populate(engine, engine.panel.dataset.engine);
pairDetails();
installPicker(root, engines.map(engine => engine.spec.slug), changePair);
run(playing);
studio().catch(fallback);
