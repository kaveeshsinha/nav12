// Procedural engine studies. No recordings or plug-ins are needed.
(() => {
  'use strict';
  const voices = {
    ferrari: {cylinders:12, idle:900, limit:8900, spread:.008, bank:.34,
      pipe:720, inlet:2320, ceiling:6800, bass:.23, roughness:1, gain:.96},
    bugatti: {cylinders:16, idle:800, limit:6700, spread:.018, bank:.44,
      pipe:255, inlet:790, ceiling:2750, bass:.63, roughness:.8, gain:1.02},
    porsche: {cylinders:6, idle:900, limit:9000, spread:.032, bank:.56,
      pipe:460, inlet:1530, ceiling:5400, bass:.28, roughness:1.24, gain:.96}
  };
  const target = (param, value, t, seconds=.021) => param.setTargetAtTime(value, t, seconds);

  // One wave spans two crankshaft revolutions. Each cylinder contributes a
  // pressure pulse. Slight differences in pulse strength and exhaust path
  // length bring out the lower orders between the main firing harmonics.
  function pressureWave(ctx, profile) {
    const {cylinders:n, bank, spread, bass} = profile;
    const real = new Float32Array(14 * n + 1);
    const imag = new Float32Array(real.length);
    for (let k = 1; k < real.length; k++) {
      const order = k / n;
      const envelope = 1.4 * Math.exp(-.19 * order) / Math.sqrt(.85 + order);
      for (let j = 0; j < n; j++) {
        const side = j % 2 ? -1 : 1;
        const distance = spread * (side + .7 * Math.cos(5 * j));
        const weight = 1 + bank * side + .26 * Math.sin(8 * j + .2);
        const phase = 2 * Math.PI * order * (j + distance) + .67 * Math.sqrt(order);
        real[k] += weight * envelope * Math.cos(phase) / n;
        imag[k] += weight * envelope * Math.sin(phase) / n;
      }
    }
    // The low drive and mechanical orders stay audible under the exhaust.
    imag[2] += bass * .62;
    imag[4] += bass;
    return ctx.createPeriodicWave(real, imag);
  }

  // A reusable buffer also keeps the offline and live engine sounds consistent.
  function samples(ctx, seconds, sample) {
    const data = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * seconds), ctx.sampleRate);
    const out = data.getChannelData(0);
    let seed = 1822;
    for (let i = 0; i < out.length; i++) {
      seed = Math.imul(1664525, seed) + 1013904223 | 0;
      out[i] = sample(i / ctx.sampleRate, seed / 2147483648);
    }
    return data;
  }

  // Starter pinion, first combustion strokes, and the mechanical shift impulse.
  function transient(ctx, type) {
    let smoothed = 0;
    return samples(ctx, type === 'start' ? .62 : .34, (t, noise) => {
      smoothed += .19 * (noise - smoothed);
      const attack = Math.min(1, t * 550);
      const knock = Math.sin(6.283 * (132 * t - 126 * t * t)) * Math.exp(-44 * t);
      if (type === 'start') {
        const motor = Math.sin(6.283 * (210 * t + 548 * t * t) + 1.4 * Math.sin(99 * t));
        const click = Math.exp(-85 * t);
        const turns = .54 + .46 * Math.cos(6.283 * (9 * t + 11 * t * t));
        const catchTime = Math.max(0, t - .145);
        const fire = Math.sin(6.283 * (49 * catchTime + 286 * catchTime ** 2));
        return attack * (.39 * knock + .25 * noise * click
          + turns * Math.exp(-11 * t) * (.19 * motor + .5 * smoothed)
          + .4 * (fire + smoothed) * Math.exp(-11 * catchTime) * Math.min(1, catchTime * 275));
      }
      const burst = .3 * knock + .14 * noise * Math.exp(-130 * t);
      const blip = Math.sin(6.283 * (245 * t + 553 * t * t)) * Math.exp(-17 * t);
      return attack * (burst + smoothed * Math.exp(-23 * t) * .64 + (type === 'down' ? .19 * blip : 0));
    });
  }

  class EngineSound {
    constructor(ctx, destination=ctx.destination) {
      this.ctx = ctx;
      this.nodes = new Set();
      this.sources = new Set();
      this.effects = {};
      this.voices = new Map();
      this.scope = this.node(ctx.createAnalyser());
      this.scope.fftSize = 2048;
      this.scope.connect(destination);
      this.master = this.gain(.68);
      this.effectsGain = this.gain(1);
      this.effectsGain.connect(this.master);
      this.cut = this.gain(1);
      this.cut.connect(this.master);
      const saturate = this.node(ctx.createWaveShaper());
      saturate.curve = Float32Array.from({length:2049}, (_, i) => .86 * Math.tanh((i-1024) / 610));
      // The cabin combines the direct exhaust note with short, darker
      // reflections from the firewall and glass. A little asymmetry adds
      // stereo space without panning the engine away from the driver.
      const cabin = this.node(ctx.createChannelMerger(2));
      const near = this.filter('lowpass', 1900, .75);
      this.master.connect(near);
      for (const [side, lag] of [.0048, .0067].entries()) {
        const echo = this.node(ctx.createDelay(.05));
        echo.delayTime.value = lag;
        near.connect(echo).connect(this.gain(.44)).connect(cabin, 0, side);
        this.master.connect(cabin, 0, side);
      }
      cabin.connect(this.filter('highpass', 33, .65)).connect(saturate).connect(this.scope);
      this.noise = samples(ctx, 3.1, (_, v) => v);
    }

    node(node) {
      this.nodes.add(node);
      return node;
    }

    gain(value) {
      const g = this.node(this.ctx.createGain());
      g.gain.value = value;
      return g;
    }

    filter(type, frequency, q) {
      const f = this.node(this.ctx.createBiquadFilter());
      f.type = type;
      f.frequency.value = frequency;
      f.Q.value = q;
      return f;
    }

    source(node) {
      this.sources.add(node);
      node.start(0);
      return node;
    }

    voice(brand) {
      if (this.voices.has(brand)) return this.voices.get(brand);
      const p = voices[brand];
      const ctx = this.ctx;
      const level = this.gain(0);
      const rumble = this.filter('lowshelf', 162, .7);
      rumble.gain.value = 5.1;
      const pipe = this.filter('peaking', p.pipe, 1.2);
      pipe.gain.value = 3;
      const outlet = this.filter('lowpass', 1100, .65);
      outlet.connect(pipe).connect(rumble).connect(level).connect(this.cut);

      const pulse = ctx.createOscillator();
      pulse.setPeriodicWave(pressureWave(ctx, p));
      pulse.frequency.value = p.idle / 120;
      pulse.connect(outlet);
      const reflection = this.node(ctx.createDelay(.05));
      reflection.delayTime.value = p.cylinders === 6 ? .0033 : p.cylinders === 12 ? .0022 : .0056;
      pulse.connect(reflection).connect(this.gain(-.38)).connect(outlet);
      this.source(pulse);

      // Flutter perturbs crank speed. A separate band of turbulence is
      // amplitude modulated by firing pulses and follows the intake resonance.
      const noise = ctx.createBufferSource();
      noise.buffer = this.noise;
      noise.loop = true;
      noise.playbackRate.value = .8 + .2 * p.roughness;
      this.source(noise);
      const flutter = this.gain(320);
      noise.connect(this.filter('lowpass', 24, .64)).connect(flutter).connect(pulse.detune);
      const intake = this.filter('bandpass', p.inlet, .78);
      const turbulence = this.gain(.25);
      const breath = this.gain(0);
      pulse.connect(this.gain(1.7)).connect(turbulence.gain);
      noise.connect(intake).connect(turbulence).connect(breath).connect(outlet);

      // Broadband chassis vibration keeps the low end present as the
      // firing harmonics sweep up and away from the bass registers.
      const chassis = this.gain(0);
      noise.connect(this.filter('bandpass', 115, .74)).connect(chassis).connect(outlet);
      const voice = {p, pulse, level, outlet, flutter, breath, intake, chassis};
      if (brand === 'bugatti') {
        // Compressor whine has slower spool and decay than crank speed.
        const turbine = ctx.createOscillator();
        const boost = this.gain(0);
        const rush = this.gain(0);
        turbine.connect(boost).connect(level);
        noise.connect(this.filter('bandpass', 3310, 1.7)).connect(rush).connect(level);
        noise.connect(this.filter('lowpass', 40, .6)).connect(this.gain(850)).connect(turbine.detune);
        this.source(turbine);
        Object.assign(voice, {turbine, boost, rush});
      }
      this.voices.set(brand, voice);
      return voice;
    }

    update(brand, rpm, load, time=this.ctx.currentTime) {
      if (this.disposed) return;
      if (!(rpm > 0) || !Object.hasOwn(voices, brand)) {
        if (this.active) target(this.active.level.gain, 0, time, .028);
        this.active = null;
        return;
      }
      const v = this.voice(brand);
      const fresh = v !== this.active;
      if (fresh && this.active) target(this.active.level.gain, 0, time, .028);
      this.active = v;
      const p = v.p;
      const rev = Math.min(1, rpm / p.limit);
      const gas = Math.min(1, Math.max(0, Number(load) || 0));
      const energy = .56 * rev + .44 * gas;
      const frequency = Math.min(rpm, p.limit * 1.05) / 120;
      if (fresh) v.pulse.frequency.setValueAtTime(frequency, time);
      else target(v.pulse.frequency, frequency, time, .013);
      target(v.level.gain, p.gain * (.226 + .182 * rev + .298 * gas), time, .022);
      target(v.outlet.frequency, 510 + p.ceiling * energy, time);
      target(v.intake.frequency, p.inlet * (.45 + .65 * rev), time);
      target(v.breath.gain, (.65 + 1.81 * energy) * p.roughness, time);
      target(v.chassis.gain, .31 + p.bass + 1.09 * energy, time);
      target(v.flutter.gain, (1300 - 920 * rev) * p.roughness, time);
      if (v.turbine) {
        target(v.turbine.frequency, 590 + 1940 * energy, time, .32);
        target(v.boost.gain, .042 * energy * gas, time, .16);
        target(v.rush.gain, .58 * energy * gas, time, .095);
      }
    }

    effect(type, time) {
      const node = this.ctx.createBufferSource();
      node.buffer = this.effects[type] ||= transient(this.ctx, type);
      target(this.effectsGain.gain, 1, time, .001);
      node.connect(this.effectsGain);
      this.sources.add(node);
      node.onended = () => {
        this.sources.delete(node);
        node.disconnect();
      };
      node.start(time);
    }

    start(brand, time=this.ctx.currentTime) {
      if (this.disposed || !Object.hasOwn(voices, brand)) return;
      this.effect('start', time);
      this.update(brand, voices[brand].idle, .12, time);
    }

    shift(downshift, time=this.ctx.currentTime) {
      if (!this.active || this.disposed) return;
      this.cut.gain.cancelScheduledValues(time);
      target(this.cut.gain, downshift ? .48 : .15, time, .009);
      target(this.cut.gain, 1, time + .058, .032);
      this.effect(downshift ? 'down' : 'up', time);
    }

    stop(time=this.ctx.currentTime) {
      if (this.active && !this.disposed) target(this.effectsGain.gain, 0, time, .009);
      this.update(null, 0, 0, time);
    }

    waveform(array) {
      if (this.disposed || !this.active) array.fill(0);
      else this.scope.getFloatTimeDomainData(array);
      return array;
    }

    dispose() {
      if (this.disposed) return;
      this.disposed = true;
      this.sources.forEach(node => {
        node.stop();
        node.disconnect();
      });
      this.nodes.forEach(node => node.disconnect());
      this.sources.clear();
      this.nodes.clear();
      this.voices.clear();
    }
  }

  window.EngineSound = EngineSound;
})();
