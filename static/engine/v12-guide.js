import {createSection} from './v12-section.js';

const find = selector => document.querySelector(selector);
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

function lesson() {
  const svg = find('[data-v12-section]');
  const section = createSection(svg);
  const scrub = find('.v12-time input');
  const angle = find('[data-angle]');
  const strokes = [...document.querySelectorAll('[data-stroke]')];
  let degrees = 90, active = -1;
  function update(dt) {
    degrees = (degrees + dt * 90) % 720;
    section.update(degrees / 360);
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
  find('.v12-time').hidden = false;
}

function studio(scene, canvas) {
  const rpm = find('#v12-rpm');
  const display = find('[data-revs]');
  const rate = find('[data-rate]');
  const sweep = find('.v12-sweep');
  let view = 'assembled', turns = .25;
  const clock = player(find('[data-play="engine"]'), canvas, (elapsed, dt) => {
    // 60 seconds per minute and 120x slow motion. Keep rotations continuous.
    turns += elapsed * rpm.valueAsNumber / (60 * 120);
    return scene.draw(turns, dt, reduced.matches);
  });
  function throttle() {
    const speed = rpm.valueAsNumber;
    display.textContent = speed.toLocaleString('en-US');
    rate.textContent = speed / 10; // 12 cylinders / two turns / 60 seconds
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
    find('.v12-key').hidden = view !== 'cutaway';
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
    for (const selector of ['.v12-modes', '.v12-tools', '.v12-controls', '#v12-speed', '#v12-model']) {
      find(selector).hidden = !ready;
    }
    find('.v12-key').hidden = !ready || view !== 'cutaway';
    find('.v12-poster').hidden = ready;
    find('.v12-fallback').hidden = ready;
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
const canvas = find('#v12-model');
const context = canvas.getContext('webgl2', {alpha: true, antialias: true, powerPreference: 'low-power'});
if (context) {
  import('./v12-scene.js')
    .then(({createScene}) => studio(createScene(canvas, context), canvas))
    .catch(error => console.warn('Using the V12 illustration and stroke lesson.', error));
}
