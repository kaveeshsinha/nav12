import {guideSpec} from './guide-spec.js';
import {crankpins} from './guide-mechanism.js';
import {createSection} from './guide-section.js';

const find = selector => document.querySelector(selector);
const guide = find('[data-guide]');
const spec = guideSpec(guide.dataset.guide);
guide.style.setProperty('--signal', spec.accent);
const reduced = matchMedia('(prefers-reduced-motion: reduce)');

// Independent clocks: the single-cylinder lesson stays slow enough to read at
// every throttle setting. Neither clock needs to tick while out of sight.
function player(button, stage, draw) {
  let playing = !reduced.matches;
  let visible = false, frame = 0, previous = 0;
  function request() {
    if (!frame && visible && !document.hidden) frame = requestAnimationFrame(tick);
  }
  function tick(now) {
    frame = 0;
    const dt = previous ? (now - previous) / 1000 : 0;
    previous = now;
    const moving = draw(playing ? dt : 0, dt);
    if (playing || moving) request();
    else previous = 0;
  }
  function setPlaying(value) {
    playing = value;
    button.toggleAttribute('data-running', playing);
    const action = (playing ? 'Pause ' : 'Play ') + button.dataset.play;
    button.setAttribute('aria-label', action);
    button.title = action;
    request();
  }
  function sync() {
    previous = 0;
    cancelAnimationFrame(frame);
    frame = 0;
    request();
  }
  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  });
  observer.observe(stage);
  document.addEventListener('visibilitychange', sync);
  button.addEventListener('click', () => setPlaying(!playing));
  reduced.addEventListener('change', () => setPlaying(!reduced.matches));
  setPlaying(playing);
  return {request, pause: () => setPlaying(false)};
}

function progress(input) {
  const fraction = (input.valueAsNumber - Number(input.min)) / (input.max - input.min);
  input.style.setProperty('--progress', fraction * 100 + '%');
  return fraction;
}

// A schematic plan, timed from the same journals as the 3D cutaway. Select
// another cylinder without turning the shaft. The dial is local to that piston.
function cylinderMap(select) {
  const bores = crankpins(spec).flatMap(pin => pin.bores);
  const buttons = [];
  const banks = find('.eg-banks');
  const follow = find('[data-follow]');
  let offset = 0;
  for (const [row, {angle, z}] of spec.rows.entries()) {
    const strip = document.createElement('div');
    banks.append(strip);
    for (const [index, station] of z.entries()) {
      const bore = bores.find(b => b.angle === angle && b.z === station);
      const name = (spec.rows.length > 1 ? 'Row ' + (row + 1) + ' · ' : '') + 'Piston ' + (index + 1);
      const button = document.createElement('button');
      const start = Math.round(bore.start * 360);
      button.type = 'button';
      button.setAttribute('aria-label', name);
      button.title = name;
      button.setAttribute('aria-pressed', start === 0);
      if (start === 0) follow.textContent = name;
      button.addEventListener('click', () => {
        const change = offset - start;
        offset = start;
        follow.textContent = name;
        for (const item of buttons) item.button.setAttribute('aria-pressed', item.button === button);
        select(change);
      });
      strip.append(button);
      buttons.push({button, start});
    }
  }
  find('.eg-trace').hidden = false;
  return degrees => {
    for (const item of buttons) {
      const phase = Math.floor(((degrees + offset - item.start + 1440) % 720) / 180);
      if (phase !== item.phase) {
        item.phase = phase;
        item.button.dataset.phase = phase;
      }
    }
  };
}

function lesson() {
  const svg = find('[data-eg-section]');
  const section = createSection(svg);
  const scrub = find('.eg-time input');
  const angle = find('[data-angle]');
  const strokes = [...document.querySelectorAll('[data-stroke]')];
  let degrees = 90, active = -1;
  const updateMap = cylinderMap(delta => jump((degrees + delta + 1440) % 720));
  function update(dt) {
    degrees = (degrees + dt * 90) % 720;
    section.update(degrees / 360);
    updateMap(degrees);
    const stroke = Math.floor(degrees / 180);
    if (stroke !== active) {
      active = stroke;
      strokes.forEach((item, i) => item.setAttribute('aria-pressed', i === stroke));
    }
    scrub.value = Math.floor(degrees);
    angle.textContent = scrub.value + '°';
    scrub.setAttribute('aria-valuetext', strokes[stroke].dataset.name + ', ' + scrub.value + ' degrees');
    progress(scrub);
  }
  const clock = player(find('[data-play="cycle"]'), svg, update);
  function jump(value) {
    clock.pause();
    degrees = value;
    update(0);
  }
  strokes.forEach((item, index) => {
    item.disabled = false;
    item.addEventListener('click', () => jump(index * 180 + 90));
  });
  scrub.addEventListener('input', () => jump(scrub.valueAsNumber));
  update(0);
  find('.eg-time').hidden = false;
}

function studio(scene, canvas) {
  const rpm = find('#eg-rpm');
  const display = find('[data-revs]');
  const rate = find('[data-rate]');
  const sweep = find('.eg-sweep');
  let view = 'assembled', turns = .25;
  const clock = player(find('[data-play="engine"]'), canvas, (elapsed, dt) => {
    // 60 seconds per minute and 120x slow motion. Keep rotations continuous.
    turns += elapsed * rpm.valueAsNumber / (60 * 120);
    const moving = scene.draw(turns, dt, reduced.matches);
    find('.eg-poster').hidden = true;
    return moving;
  });
  const average = new Intl.NumberFormat('en-US', {maximumFractionDigits: 1});
  function throttle() {
    const speed = rpm.valueAsNumber;
    display.textContent = speed.toLocaleString('en-US');
    // Each cylinder fires once in two turns. Display a mean, including
    // fractional strokes per second on engines with fewer cylinders.
    rate.textContent = average.format(speed * spec.count / 120);
    sweep.setAttribute('stroke-dashoffset', 230 * (1 - progress(rpm)));
  }
  rpm.addEventListener('input', throttle);
  throttle();
  const buttons = document.querySelectorAll('[data-view]');
  const captions = document.querySelectorAll('[data-caption]');
  function reset() {
    scene.select(view);
    clock.request();
  }
  buttons.forEach(button => button.addEventListener('click', () => {
    view = button.dataset.view;
    find('.eg-key').hidden = view !== 'cutaway';
    buttons.forEach(item => item.setAttribute('aria-pressed', item === button));
    captions.forEach(item => item.hidden = item.dataset.caption !== view);
    reset();
  }));
  find('[data-reset]').addEventListener('click', reset);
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
    scene.rotate((drag.clientX - event.clientX) * scale, (event.clientY - drag.clientY) * scale);
    drag = event;
    clock.request();
  });
  const arrows = {ArrowLeft: [.2, 0], ArrowRight: [-.2, 0], ArrowUp: [0, .15], ArrowDown: [0, -.15]};
  canvas.addEventListener('keydown', event => {
    if (event.key === 'Home') reset();
    else if (arrows[event.key]) scene.rotate(...arrows[event.key]);
    else return;
    event.preventDefault();
    clock.request();
  });
  const resize = new ResizeObserver(() => {
    scene.resize();
    clock.request();
  });
  resize.observe(canvas);

  function showModel(ready) {
    for (const selector of ['.eg-modes', '.eg-tools', '.eg-controls', '#eg-speed', '#eg-model']) {
      find(selector).hidden = !ready;
    }
    find('.eg-key').hidden = !ready || view !== 'cutaway';
    if (!ready) find('.eg-poster').hidden = false;
    find('.eg-fallback').hidden = ready;
  }
  canvas.addEventListener('webglcontextlost', () => {
    clock.pause();
    showModel(false);
  });
  canvas.addEventListener('webglcontextrestored', () => {
    showModel(true);
    clock.request();
  });
  window.addEventListener('pagehide', event => {
    if (!event.persisted) scene.dispose();
  });
  showModel(true);
}

lesson();
const canvas = find('#eg-model');
const context = canvas.getContext('webgl2', {alpha: true, antialias: true, powerPreference: 'low-power'});
if (context) {
  import('./guide-scene.js')
    .then(({createScene}) => studio(createScene(canvas, context, spec), canvas))
    .catch(error => console.warn('Using the engine illustration and stroke lesson.', error));
}
