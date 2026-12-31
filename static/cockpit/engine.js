// Synthesised cabin audio. All tuning is illustrative. No recordings or plug-ins.
(() => {
  'use strict';

  // Pulse shape, exhaust reflection (ms), pipe and intake resonances (Hz),
  // throttle-dependent lowpass ceiling and starter speed are tuned per car.
  // A turbo has a spool time (s) and whistle pitch (Hz). A belt-driven blower
  // or electric motor has a tone that tracks a multiple of crankshaft speed.
  const voices = {
    'ferrari-812-superfast': {
      cylinders:12, spread:.008, bank:.34, path:2.2, pipe:720, inlet:2320,
      ceiling:6800, bass:.23, roughness:1, gain:.96, crank:1
    },
    'ferrari-296-gtb': {
      cylinders:6, spread:.013, bank:.24, path:1.7, pipe:840, inlet:2810,
      ceiling:6100, bass:.19, roughness:.87, gain:.96, crank:1.13,
      turbo:{lag:.16, pitch:2890}, motor:17
    },
    'lamborghini-revuelto': {
      cylinders:12, spread:.026, bank:.51, path:3.7, pipe:1130, inlet:3060,
      ceiling:8150, bass:.28, roughness:1.17, gain:1.08, crank:1.06, motor:12
    },
    'lamborghini-huracan-sto': {
      cylinders:10, spread:.044, bank:.64, path:1.4, pipe:1380, inlet:3250,
      ceiling:8600, bass:.17, roughness:1.36, gain:1.13, crank:1.18
    },
    'porsche-911-gt3': {
      cylinders:6, spread:.032, bank:.56, path:3.3, pipe:460, inlet:1530,
      ceiling:5400, bass:.28, roughness:1.24, gain:.96, crank:1
    },
    'porsche-911-turbo-s': {
      cylinders:6, spread:.049, bank:.43, path:5.2, pipe:305, inlet:1330,
      ceiling:3560, bass:.49, roughness:.98, gain:1, crank:.96, turbo:{lag:.19, pitch:2260}
    },
    'mercedes-amg-gt-63': {
      cylinders:8, spread:.067, bank:.72, path:4.2, pipe:248, inlet:1120,
      ceiling:4120, bass:.57, roughness:1.43, gain:.95, crank:.88,
      turbo:{lag:.18, pitch:1780}, crossPlane:true
    },
    'mercedes-sl-65-amg': {
      cylinders:12, spread:.039, bank:.49, path:5.8, pipe:206, inlet:950,
      ceiling:3160, bass:.68, roughness:.98, gain:.98, crank:.76, turbo:{lag:.42, pitch:1460}
    },
    'bmw-m4-competition': {
      cylinders:6, spread:.021, bank:.39, path:2.7, pipe:570, inlet:1870,
      ceiling:5100, bass:.39, roughness:1.16, gain:.85, crank:1.07, turbo:{lag:.23, pitch:2340}
    },
    'bmw-m3-e30': {
      cylinders:4, spread:.051, bank:.31, path:2.9, pipe:1020, inlet:2720,
      ceiling:6760, bass:.15, roughness:1.57, gain:.91, crank:1.11, vintage:true
    },
    'audi-r8-performance': {
      cylinders:10, spread:.018, bank:.34, path:3.6, pipe:593, inlet:1990,
      ceiling:5920, bass:.32, roughness:1.04, gain:1.18, crank:1.02
    },
    'audi-rs6-avant': {
      cylinders:8, spread:.032, bank:.51, path:6.1, pipe:410, inlet:1630,
      ceiling:3620, bass:.46, roughness:1.14, gain:.99, crank:.93,
      turbo:{lag:.25, pitch:1970}, crossPlane:true
    },
    'mclaren-750s': {
      cylinders:8, spread:.022, bank:.37, path:1.9, pipe:915, inlet:2580,
      ceiling:6500, bass:.21, roughness:1.31, gain:1.03, crank:1.21, turbo:{lag:.28, pitch:3040}
    },
    'mclaren-f1': {
      cylinders:12, spread:.014, bank:.21, path:1.3, pipe:1590, inlet:3610,
      ceiling:7420, bass:.13, roughness:1.41, gain:1.01, crank:.92, vintage:true
    },
    'aston-martin-db12': {
      cylinders:8, spread:.054, bank:.43, path:3.3, pipe:344, inlet:1360,
      ceiling:4460, bass:.42, roughness:1, gain:.99, crank:.98,
      turbo:{lag:.22, pitch:1640}, crossPlane:true
    },
    'aston-martin-vanquish': {
      cylinders:12, spread:.031, bank:.57, path:3.1, pipe:505, inlet:2180,
      ceiling:5210, bass:.38, roughness:1.19, gain:1.03, crank:.85, turbo:{lag:.24, pitch:2010}
    },
    'bentley-continental-gt-speed': {
      cylinders:12, spread:.023, bank:.41, path:4.9, pipe:277, inlet:1250,
      ceiling:3280, bass:.56, roughness:.84, gain:1, crank:.8, turbo:{lag:.36, pitch:1530}
    },
    'bentley-flying-spur-speed': {
      cylinders:12, spread:.011, bank:.26, path:6.6, pipe:165, inlet:660,
      ceiling:2190, bass:.73, roughness:.62, gain:.94, crank:.74, turbo:{lag:.46, pitch:1210}
    },
    'bugatti-chiron': {
      cylinders:16, spread:.018, bank:.44, path:5.6, pipe:255, inlet:790,
      ceiling:2750, bass:.63, roughness:.8, gain:1.02, crank:1, turbo:{lag:.32, pitch:1940}
    },
    'bugatti-veyron-16-4': {
      cylinders:16, spread:.034, bank:.28, path:3.8, pipe:630, inlet:1290,
      ceiling:3920, bass:.48, roughness:1.08, gain:1.01, crank:.78, turbo:{lag:.5, pitch:2380}
    },
    'lotus-emira-v6-se': {
      cylinders:6, spread:.041, bank:.62, path:4.6, pipe:682, inlet:2440,
      ceiling:5740, bass:.36, roughness:1.26, gain:.99, crank:1.15, blower:9.6
    },
    'lotus-emira-turbo-se': {
      cylinders:4, spread:.025, bank:.58, path:5.4, pipe:486, inlet:1840,
      ceiling:4590, bass:.44, roughness:1.08, gain:.89, crank:1.26, turbo:{lag:.26, pitch:2700}
    },
    'jaguar-f-type-r': {
      cylinders:8, spread:.085, bank:.78, path:2.5, pipe:532, inlet:1930,
      ceiling:5800, bass:.52, roughness:1.66, gain:1, crank:.91, blower:7.25, crossPlane:true
    },
    'jaguar-e-type': {
      cylinders:6, spread:.084, bank:.19, path:6.9, pipe:365, inlet:1010,
      ceiling:3820, bass:.41, roughness:1.82, gain:.78, crank:.7, vintage:true
    }
  };

  // Reuse the simulator's exact RPM range for each model. Standalone
  // renderers can supply the same slug-to-calibration map to EngineSound.
  function pageTuning() {
    return Object.fromEntries(Array.from(document.querySelectorAll('[data-voice="A"] option'),
      option => [option.value, {idle:Number(option.dataset.idle), limit:Number(option.dataset.limit)}]));
  }
  const target = (param, value, t, seconds=.021) => param.setTargetAtTime(value, t, seconds);

  // One wave spans two crankshaft revolutions. Each cylinder contributes a
  // pressure pulse. Slight differences in pulse strength and exhaust path
  // length bring out the lower orders between the main firing harmonics.
  function pressureWave(ctx, profile) {
    const {cylinders:n, bank, spread, bass} = profile;
    // Unequal spacing within each exhaust bank gives a cross-plane V8
    // its irregular low orders even with evenly spaced combustion events.
    const banks = profile.crossPlane ? [1,-1,-1,1,-1,1,1,-1] : null;
    const real = new Float32Array(14 * n + 1);
    const imag = new Float32Array(real.length);
    for (let k = 1; k < real.length; k++) {
      const order = k / n;
      const envelope = 1.4 * Math.exp(-.19 * order) / Math.sqrt(.85 + order);
      for (let j = 0; j < n; j++) {
        const side = banks ? banks[j] : (j % 2 ? -1 : 1);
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
    const cranking = type === 'start' || type === 'vintage';
    return samples(ctx, cranking ? .65 : .34, (t, noise) => {
      smoothed += .19 * (noise - smoothed);
      const attack = Math.min(1, t * 550);
      const knock = Math.sin(6.283 * (132 * t - 126 * t * t)) * Math.exp(-44 * t);
      if (cranking) {
        const motor = Math.sin(6.283 * (210 * t + 548 * t * t) + 1.4 * Math.sin(99 * t));
        const click = Math.exp(-85 * t);
        const turns = .54 + .46 * Math.cos(6.283 * (9 * t + 11 * t * t));
        // Older starters turn against compression a little longer.
        const old = type === 'vintage';
        const catchTime = Math.max(0, t - (old ? .31 : .145));
        const fire = Math.sin(6.283 * (49 * catchTime + 286 * catchTime ** 2));
        return attack * (.39 * knock + .25 * noise * click
          + turns * Math.exp((old ? -4.9 : -11) * t) * (.19 * motor + .5 * smoothed)
          + .4 * (fire + smoothed) * Math.exp(-11 * catchTime) * Math.min(1, catchTime * 275));
      }
      if (type === 'vent') {
        // A breath of bypass noise follows the throttle cut on a boosted shift.
        return attack * (smoothed - .09 * noise) * Math.exp(-14 * t) * .58;
      }
      const burst = .3 * knock + .14 * noise * Math.exp(-130 * t);
      const blip = Math.sin(6.283 * (245 * t + 553 * t * t)) * Math.exp(-17 * t);
      return attack * (burst + smoothed * Math.exp(-23 * t) * .64 + (type === 'down' ? .19 * blip : 0));
    });
  }

  class AudioGraph {
    constructor(ctx) {
      this.ctx = ctx;
      this.nodes = new Set();
      this.sources = new Set();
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

    source(node, time) {
      this.sources.add(node);
      node.onended = () => {
        this.sources.delete(node);
        node.disconnect();
        if (this.retired && !this.sources.size) this.disconnect();
      };
      node.start(time);
    }

    disconnect() {
      this.nodes.forEach(node => node.disconnect());
      this.nodes.clear();
    }

    retire(time) {
      this.retired = true;
      this.sources.forEach(node => node.stop(time));
      if (time <= this.ctx.currentTime) this.disconnect();
    }
  }

  class EngineSound extends AudioGraph {
    constructor(ctx, destination=ctx.destination, tuning=pageTuning()) {
      super(ctx);
      this.tuning = tuning;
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

    voice(slug, time) {
      if (this.voices.has(slug)) return this.voices.get(slug);
      // Only the A/B pair needs to stay warm. Schedule the previous voice's
      // retirement on the audio clock so its 28 ms fade is never cut short.
      if (this.voices.size === 2) {
        const [key, old] = [...this.voices].find(([, v]) => v !== this.active);
        this.voices.delete(key);
        old.graph.retire(time + .18);
      }
      const {idle, limit} = this.tuning[slug];
      const p = {...voices[slug], idle, limit};
      const ctx = this.ctx;
      const graph = new AudioGraph(ctx);
      const level = graph.gain(0);
      const rumble = graph.filter('lowshelf', 162, .7);
      rumble.gain.value = 5.1;
      const pipe = graph.filter('peaking', p.pipe, 1.2);
      pipe.gain.value = 3;
      const outlet = graph.filter('lowpass', 1100, .65);
      outlet.connect(pipe).connect(rumble).connect(level).connect(this.cut);

      const pulse = ctx.createOscillator();
      pulse.setPeriodicWave(pressureWave(ctx, p));
      pulse.frequency.value = p.idle / 120;
      pulse.connect(outlet);
      const reflection = graph.node(ctx.createDelay(.05));
      reflection.delayTime.value = p.path / 1000;
      pulse.connect(reflection).connect(graph.gain(-.38)).connect(outlet);
      graph.source(pulse, time);

      // Flutter perturbs crank speed. A separate band of turbulence is
      // amplitude modulated by firing pulses and follows the intake resonance.
      const noise = ctx.createBufferSource();
      noise.buffer = this.noise;
      noise.loop = true;
      noise.playbackRate.value = .8 + .2 * p.roughness;
      graph.source(noise, time);
      const flutter = graph.gain(320);
      noise.connect(graph.filter('lowpass', 24, .64)).connect(flutter).connect(pulse.detune);
      const intake = graph.filter('bandpass', p.inlet, .78);
      const turbulence = graph.gain(.25);
      const breath = graph.gain(0);
      pulse.connect(graph.gain(1.7)).connect(turbulence.gain);
      noise.connect(intake).connect(turbulence).connect(breath).connect(outlet);

      // Broadband chassis vibration keeps the low end present as the
      // firing harmonics sweep up and away from the bass registers.
      const chassis = graph.gain(0);
      noise.connect(graph.filter('bandpass', 115, .74)).connect(chassis).connect(outlet);
      const voice = {graph, p, pulse, level, outlet, flutter, breath, intake, chassis};
      if (p.turbo) {
        // Compressor whine has slower spool and decay than crank speed.
        const turbine = ctx.createOscillator();
        const boost = graph.gain(0);
        const rush = graph.gain(0);
        turbine.connect(boost).connect(level);
        noise.connect(graph.filter('bandpass', 3310, 1.7)).connect(rush).connect(level);
        noise.connect(graph.filter('lowpass', 40, .6)).connect(graph.gain(850)).connect(turbine.detune);
        graph.source(turbine, time);
        Object.assign(voice, {turbine, boost, rush});
      }
      if (p.blower || p.motor) {
        const rotor = ctx.createOscillator();
        const whine = graph.gain(0);
        rotor.connect(whine).connect(level);
        graph.source(rotor, time);
        Object.assign(voice, {rotor, whine});
      }
      this.voices.set(slug, voice);
      return voice;
    }

    update(slug, rpm, load, time=this.ctx.currentTime) {
      if (this.disposed) return;
      if (!(rpm > 0) || !Object.hasOwn(voices, slug)) {
        if (this.active) target(this.active.level.gain, 0, time, .028);
        this.active = null;
        return;
      }
      const v = this.voice(slug, time);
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
        target(v.turbine.frequency, 590 + p.turbo.pitch * energy, time, p.turbo.lag);
        target(v.boost.gain, .042 * energy * gas, time, .16);
        target(v.rush.gain, .58 * energy * gas, time, .095);
        if (!fresh && v.gas > gas && rev > .35) {
          v.lift += (v.gas - gas) * rev;
          if (v.lift > .32 && !v.vented) {
            this.effect('vent', time, p);
            v.vented = true;
          }
        } else {
          v.lift = 0;
          if (gas > .5 || fresh) v.vented = false;
        }
        v.gas = gas;
      }
      if (v.rotor) {
        // A mechanical compressor locks to engine speed. Electric assistance
        // recedes as revs rise and the combustion note takes over.
        const hz = rpm / 60 * (p.blower || p.motor);
        const amount = p.blower ? .065 * energy : .093 * gas * (1 - rev);
        if (fresh) v.rotor.frequency.setValueAtTime(hz, time);
        else target(v.rotor.frequency, hz, time, .016);
        target(v.whine.gain, amount, time, .033);
      }
    }

    effect(type, time, profile) {
      const node = this.ctx.createBufferSource();
      node.buffer = this.effects[type] ||= transient(this.ctx, type);
      node.playbackRate.value = profile.crank;
      target(this.effectsGain.gain, 1, time, .001);
      node.connect(this.effectsGain);
      this.source(node, time);
    }

    start(slug, time=this.ctx.currentTime) {
      if (this.disposed || !Object.hasOwn(voices, slug)) return;
      const p = voices[slug];
      this.effect(p.vintage ? 'vintage' : 'start', time, p);
      this.update(slug, this.tuning[slug].idle, .12, time);
    }

    shift(downshift, time=this.ctx.currentTime) {
      if (!this.active || this.disposed) return;
      this.cut.gain.cancelScheduledValues(time);
      target(this.cut.gain, downshift ? .48 : .15, time, .009);
      target(this.cut.gain, 1, time + .058, .032);
      this.effect(downshift ? 'down' : 'up', time, this.active.p);
      if (!downshift && this.active.p.turbo) this.effect('vent', time, this.active.p);
    }

    stop(time=this.ctx.currentTime) {
      if (!this.disposed) target(this.effectsGain.gain, 0, time, .009);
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
      this.retire(this.ctx.currentTime);
      this.voices.forEach(v => v.graph.retire(this.ctx.currentTime));
      this.voices.clear();
      this.active = null;
      this.effects = {};
      this.noise = null;
    }
  }

  window.EngineSound = EngineSound;
})();
