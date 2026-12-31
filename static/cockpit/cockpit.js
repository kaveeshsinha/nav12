(() => {
  'use strict';
  const root = document.querySelector('[data-cockpit]');
  const find = selector => root.querySelector(selector);
  const all = selector => [...root.querySelectorAll(selector)];
  const slug = root.dataset.car;
  const spec = JSON.parse(root.dataset.spec);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const drive = new CockpitModel(spec, down => engine?.shift(down));
  const road = makeRoad(find('.cp-road'), slug);
  const telemetry = new TelemetryPanel(review);
  const picker = find('#cp-cars');
  const search = picker.querySelector('input');
  const models = all('.cp-models a');
  const start = find('[data-start]');
  const auto = find('[data-auto]');
  const pedals = all('[data-pedal]');
  const shifters = all('[data-shift]');
  const hint = find('[data-hint]');
  const mute = find('[data-mute]');
  const unmute = find('[data-unmute]');
  const volume = find('[data-volume]');
  const monitor = find('.cp-monitor');
  const progress = find('[data-review]');
  const hold = find('[data-hold]');
  const compare = find('[data-compare]');
  const voices = all('[data-voice]');
  const sides = all('[data-side]');
  const test = find('#cp-test-rpm');
  const scope = find('[data-scope]');
  const wave = new Float32Array(1024);
  const hud = all('[data-hud]');
  const trace = find('[data-trace]');
  const input = new Map();
  let context, output, engine, sleepTimer, muted = false;
  let replay = null, comparing = false, side = 0, heardGear = 0;
  let frame = 0, lastTime, lastPanel, scopeVisible = false;
  const write = (el, value) => {
    if (el.textContent !== String(value)) el.textContent = value;
  };
  const press = (button, active) => button.setAttribute('aria-pressed', String(active));
  const selected = () => voices[side].selectedOptions[0];
  const defaultHint = hint.textContent;
  const activeHint = () => drive.auto
    ? 'Automatic shifting. Hold ↑ to accelerate or ↓ to brake. Use ← and → to shift.'
    : 'Manual shifting. Use − and + or ← and →. Tap Manual to return to Auto.';

  // Filter the server-rendered links locally, including accented model names.
  const normalize = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');
  const labels = models.map(el => normalize(el.textContent + el.dataset.engine));
  function filter() {
    const terms = search.value.trim().split(/\s+/).map(normalize);
    let count = 0;
    models.forEach((link, i) => {
      link.hidden = !terms.every(term => labels[i].includes(term));
      if (!link.hidden) count++;
    });
    write(find('[data-total]'), count + (count === 1 ? ' car' : ' cars'));
    find('.cp-empty').hidden = count !== 0;
    picker.scrollTop = 0;
  }
  search.addEventListener('input', filter);
  search.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.isComposing) models.find(link => !link.hidden)?.click();
  });
  find('[data-picker]').addEventListener('click', () => {
    hide();
    search.value = '';
    picker.showModal();
    filter();
    if (matchMedia('(pointer:fine)').matches) search.focus();
  });
  picker.addEventListener('click', event => {
    if (event.target === picker) picker.close();
  });
  picker.addEventListener('close', show);

  function updateVolume() {
    const silent = muted || !volume.valueAsNumber;
    if (output) output.gain.setTargetAtTime(silent ? 0 : volume.valueAsNumber / 100, context.currentTime, .015);
    press(mute, silent);
    unmute.hidden = !silent;
    mute.setAttribute('aria-label', silent ? 'Unmute engine sound' : 'Mute engine sound');
    volume.style.setProperty('--fill', volume.value + '%');
    volume.setAttribute('aria-valuetext', volume.value + '%');
    redraw();
  }

  // The first audio context is created synchronously inside a user gesture.
  function enableAudio() {
    clearTimeout(sleepTimer);
    const failed = () => {
      const message = 'Audio is unavailable in this browser. The instruments still work.';
      write(hint, message);
      write(find('[data-help]'), message);
    };
    try {
      if (!context) {
        context = new AudioContext();
        output = context.createGain();
        output.connect(context.destination);
        engine = new EngineSound(context, output);
        updateVolume();
      }
      if (context.state !== 'running') context.resume().catch(failed);
    } catch { failed(); }
  }
  function toggleMute() {
    muted = !muted && volume.valueAsNumber > 0;
    if (!volume.valueAsNumber) volume.value = 54;
    if (!muted && (replay ? replay.playing : drive.state.running || comparing)) enableAudio();
    updateVolume();
  }
  mute.addEventListener('click', toggleMute);
  unmute.addEventListener('click', toggleMute);
  volume.addEventListener('input', () => { muted = false; updateVolume(); });

  function drawScope() {
    const c = scope.getContext('2d');
    const width = scope.width, mid = scope.height / 2;
    c.clearRect(0,0,width,mid*2);
    if (engine && !muted && volume.valueAsNumber) engine.waveform(wave);
    else wave.fill(0);
    let peak = .12;
    for (const sample of wave) peak = Math.max(peak, Math.abs(sample));
    c.beginPath();
    for (let i = 0; i < wave.length; i++) {
      const f = i / (wave.length - 1);
      c.lineTo(f * width, mid + wave[i] / peak * mid * .9 * Math.min(1, f * 8, (1 - f) * 8));
    }
    c.strokeStyle = comparing ? selected().dataset.tone : spec.tone;
    c.shadowColor = c.strokeStyle;
    c.shadowBlur = 10;
    c.lineWidth = Math.max(1.6, width / 840);
    c.stroke();
  }
  new ResizeObserver(([entry]) => {
    const scale = Math.min(devicePixelRatio, 2);
    scope.width = Math.round(entry.contentRect.width * scale);
    scope.height = Math.round(entry.contentRect.height * scale);
    drawScope();
  }).observe(scope);
  new IntersectionObserver(([entry]) => {
    scopeVisible = entry.isIntersecting;
    if (scopeVisible) drawScope();
  }).observe(scope);

  function setControls() {
    const active = drive.state.running;
    root.classList.toggle('cp-running', active);
    root.classList.toggle('cp-drive', active && !replay && !comparing);
    press(start, active);
    write(start.querySelector('strong'), active ? 'Stop engine' : 'Start engine');
    press(auto, drive.auto);
    write(auto.querySelector('span'), drive.auto ? 'Auto' : 'Manual');
    for (const button of shifters) button.disabled = !active;
    press(compare, comparing);
    write(compare.querySelector('span'), comparing ? 'End comparison' : 'Compare sound');
    monitor.hidden = !replay && !comparing;
    find('.cp-live-controls').hidden = !monitor.hidden;
    progress.hidden = hold.hidden = !replay;
    if (!monitor.hidden) write(find('[data-mode]'), comparing ? 'Sound studio' : 'Replay');
    write(hint, comparing ? 'The cockpit is paused while you compare engines.'
      : replay ? 'Scrub the replay to inspect the gauges and telemetry together.'
      : active ? activeHint() : defaultHint);
    lastPanel = -Infinity;
    redraw();
  }

  function synchronizeInputs() {
    for (const button of pedals) press(button, [...input.values()].includes(button.dataset.pedal));
  }
  function release() {
    input.clear();
    synchronizeInputs();
  }
  function ignite() {
    if (drive.state.running) {
      drive.stop();
      release();
      engine?.stop();
    } else {
      drive.start();
      enableAudio();
      engine?.start(slug);
    }
    setControls();
  }
  start.addEventListener('click', ignite);
  auto.addEventListener('click', () => {
    drive.auto = !drive.auto;
    setControls();
  });
  function paddle(direction) {
    if (!drive.state.running || replay || comparing) return;
    if (!drive.shift(direction)) {
      const gear = drive.state.gear;
      write(hint, direction < 0 && gear === 1 ? 'Already in first gear.'
        : direction > 0 && gear === spec.gears.length ? 'Already in top gear.'
        : direction < 0 ? 'Slow down before shifting down.' : 'Shift in progress.');
      return;
    }
    drive.auto = false;
    setControls();
  }
  shifters.forEach(button => button.addEventListener('click', () => paddle(Number(button.dataset.shift))));

  for (const blade of all('[data-paddle]')) {
    blade.addEventListener('click', () => paddle(Number(blade.dataset.paddle)));
  }

  function pedal(key, action) {
    if (replay || comparing) return;
    if (!drive.state.running) {
      if (action === 'brake') return;
      ignite();
    }
    input.set(key, action);
    synchronizeInputs();
  }
  function endPedal(key) {
    if (input.delete(key)) synchronizeInputs();
  }
  for (const button of pedals) {
    button.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;
      button.setPointerCapture(event.pointerId);
      pedal(event.pointerId, button.dataset.pedal);
    });
    for (const name of ['pointerup', 'lostpointercapture', 'pointercancel']) {
      button.addEventListener(name, event => endPedal(event.pointerId));
    }
    button.addEventListener('contextmenu', event => event.preventDefault());
  }
  document.addEventListener('keydown', e => {
    if (picker.open || e.metaKey || e.altKey || e.ctrlKey || replay || comparing ||
        e.target.closest('input,select,textarea,[contenteditable=true]')) return;
    const action = {ArrowUp:'throttle', ArrowDown:'brake'}[e.key]
      || (['Enter',' '].includes(e.key) && e.target.dataset.pedal);
    if (!action && !['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    if (find('.cp-bay').getBoundingClientRect().bottom < 80) return;
    e.preventDefault();
    if (e.repeat) return;
    if (action) pedal(e.key, action);
    else paddle(e.key === 'ArrowLeft' ? -1 : 1);
  });
  document.addEventListener('keyup', e => endPedal(e.key));
  window.addEventListener('blur', release);

  for (const button of all('[data-camera]')) {
    button.addEventListener('click', () => {
      const exterior = button.dataset.camera === 'out';
      root.classList.toggle('cp-outside', exterior);
      all('[data-camera]').forEach(el => press(el, el === button));
      find('.cp-exterior').setAttribute('aria-hidden', String(!exterior));
      find('.cp-interior').setAttribute('aria-hidden', String(exterior));
    });
  }

  function review(action, fraction) {
    release();
    if (action === 'replay' && drive.samples.length > 1) {
      comparing = false;
      replay = {fraction:0, playing:true};
      heardGear = 0;
      enableAudio();
    } else if (action === 'live') {
      replay = null;
      comparing = false;
      if (drive.state.running) enableAudio();
      else engine?.stop();
    } else if (action === 'toggle' && replay) {
      if (replay.fraction >= 1) replay.fraction = 0;
      replay.playing = !replay.playing;
      if (replay.playing) enableAudio();
    } else if (action === 'scrub' && replay) {
      replay.fraction = fraction;
      replay.playing = false;
    }
    setControls();
  }
  hold.addEventListener('click', () => review('toggle'));
  progress.addEventListener('input', () => review('scrub', progress.valueAsNumber / 1000));
  find('[data-return]').addEventListener('click', () => review('live'));

  function syncPair() {
    test.max = Math.min(...voices.map(el => Number(el.selectedOptions[0].dataset.limit)));
    test.value = Math.min(test.valueAsNumber, Number(test.max));
    test.style.setProperty('--fill', (test.valueAsNumber - test.min) / (test.max - test.min) * 100 + '%');
    test.setAttribute('aria-valuetext', test.value + ' rpm');
    write(find('.cp-audio-speed output'), test.valueAsNumber.toLocaleString('en-US'));
    sides.forEach((button, i) => {
      press(button, i === side);
      const {name, make, tone, voiceLabel} = voices[i].selectedOptions[0].dataset;
      button.parentElement.style.setProperty('--channel', tone);
      write(button.parentElement.querySelector('strong'), name);
      write(button.parentElement.querySelector('small'), make + ' · ' + voiceLabel);
    });
    redraw();
  }
  function listen(i) {
    side = i;
    release();
    comparing = true;
    replay = null;
    enableAudio();
    syncPair();
    setControls();
  }
  compare.addEventListener('click', () => comparing ? review('live') : listen(side));
  sides.forEach((button, i) => button.addEventListener('click', () => listen(i)));
  voices.forEach((el, i) => {
    el.addEventListener('change', () => {
      const other = voices[1 - i];
      if (el.value === other.value) other.value = el.dataset.previous;
      voices.forEach(v => { v.dataset.previous = v.value; });
      syncPair();
      if (comparing) listen(i);
    });
    el.dataset.previous = el.value;
  });
  test.addEventListener('input', syncPair);

  function redraw() {
    if (!frame && !document.hidden && !picker.open) frame = requestAnimationFrame(paint);
  }
  function paint(now) {
    frame = 0;
    const dt = lastTime == null ? 0 : Math.max(0, Math.min(.1, (now - lastTime) / 1000));
    lastTime = now;
    if (replay?.playing) {
      const length = drive.samples.at(-1).t - drive.samples[0].t;
      replay.fraction = Math.min(1, replay.fraction + dt / length);
      if (replay.fraction >= 1) replay.playing = false;
    } else if (!replay && !comparing) {
      const actions = [...input.values()];
      drive.advance(dt, actions.includes('throttle'), actions.includes('brake'));
    }
    const state = replay ? drive.at(replay.fraction) : drive.state;
    const rpm = comparing ? test.valueAsNumber : state.rpm;
    if (replay?.playing && heardGear && heardGear !== state.gear) engine?.shift(state.gear < heardGear);
    heardGear = state.gear;
    if (comparing) engine?.update(selected().value, rpm, .57);
    else if (state.running && (!replay || replay.playing)) engine?.update(slug, rpm, state.throttle);
    else engine?.stop();

    paintCluster(reduced.matches ? {...state, sweep:0} : state);
    road(reduced.matches ? 0 : state.distance);
    for (const node of hud) write(node, node.dataset.hud === 'gear' ? state.gear || 'N' : Math.round(state[node.dataset.hud]));
    const playing = replay ? replay.playing : comparing || state.running;
    if (now - lastPanel >= 46 || !playing) {
      lastPanel = now;
      telemetry.render(comparing ? {...state, running:false} : state, drive.samples, replay);
      if (replay) {
        progress.value = Math.round(replay.fraction * 1000);
        write(hold, replay.playing ? 'Pause' : 'Play');
      }
      write(find('[data-frequency]'), Math.round(rpm).toLocaleString('en-US'));
      write(trace, comparing ? selected().text : voices[0].querySelector('[value="' + slug + '"]').text);
      write(find('[data-listening]'), !unmute.hidden ? 'Muted' : comparing ? 'Listening to ' + sides[side].dataset.side
        : replay ? 'Replay waveform' : 'Exhaust waveform');
      if (scopeVisible) drawScope();
    }
    if (playing) redraw();
    else {
      lastTime = null;
      // Allow the last note to fade before putting the audio graph to sleep.
      if (context?.state === 'running') {
        clearTimeout(sleepTimer);
        sleepTimer = setTimeout(() => context.suspend().catch(() => {}), 350);
      }
    }
  }
  function hide() {
    clearTimeout(sleepTimer);
    release();
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    lastTime = null;
    if (replay) replay.playing = false;
    if (context && context.state !== 'closed') context.suspend().catch(() => {});
  }
  function show() {
    if (picker.open || document.hidden) return;
    if (context?.state === 'suspended' && (drive.state.running || comparing) && !replay) enableAudio();
    setControls();
  }
  document.addEventListener('visibilitychange', () => document.hidden ? hide() : show());
  window.addEventListener('pagehide', hide);
  window.addEventListener('pageshow', show);
  reduced.addEventListener('change', redraw);
  updateVolume();
  syncPair();
  setControls();
})();
