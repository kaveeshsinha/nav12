// Speeds are in km/h, time in seconds and distance in metres. A fixed integration
// step keeps the same run reproducible across display refresh rates.
(() => {
  const STEP = 1 / 120;
  const approach = (v, target, rate) => v + (target - v) * (1 - Math.exp(-rate * STEP));
  const rest = () => ({
    t: 0, running: false, rpm: 0, speed: 0, gear: 0, throttle: 0, brake: 0,
    g: 0, distance: 0, sweep: 0
  });

  class CockpitModel {
    constructor(spec, onShift) {
      this.spec = spec;
      this.onShift = onShift;
      // Leave some power in reserve through the last upshift on lower-powered cars.
      // The speed cap still applies to electronically limited models.
      this.drag = Math.min(2.85, .86 * spec.power / (spec.vmax / 3.6) - .18);
      this.auto = true;
      this.samples = [];
      this.stop();
    }

    start() {
      this.stop();
      this.state.running = true;
      this.state.gear = 1;
      this.samples = [{...this.state}];
    }

    stop() {
      this.state = rest();
      this.timeLeft = this.shiftLeft = this.frames = 0;
    }

    shift(direction) {
      const {gears, shift} = this.spec;
      const s = this.state;
      const next = s.gear + direction;
      if (!s.running || this.shiftLeft > 0 || next < 1 || next > gears.length) return false;
      if (direction < 0 && s.speed > gears[next - 1] * .985) return false;
      this.shiftLeft = shift;
      s.gear = next;
      this.onShift(direction < 0);
      return true;
    }

    advance(elapsed, gas, stopping) {
      if (!this.state.running) return;
      this.timeLeft += Math.min(elapsed, .15);
      while (this.timeLeft >= STEP) {
        this.timeLeft -= STEP;
        this.tick(gas, stopping);
        // 20 samples/second, including both ends of the replay window.
        if (++this.frames % 6 === 0) {
          this.samples.push({...this.state});
          if (this.samples.length > 601) this.samples.shift();
        }
      }
    }

    tick(gas, stopping) {
      const {idle, limit, gears, vmax, launch, power} = this.spec;
      const s = this.state;
      s.t += STEP;
      this.shiftLeft = Math.max(0, this.shiftLeft - STEP);
      s.sweep = s.t < .94 ? Math.sin(Math.PI * s.t / .94) ** 2 : 0;
      s.throttle = approach(s.throttle, gas && !stopping ? 1 : 0, gas ? 11 : 16);
      s.brake = approach(s.brake, stopping ? 1 : 0, 17);
      if (s.throttle < .0001) s.throttle = 0;
      if (s.brake < .0001) s.brake = 0;

      if (this.auto && !this.shiftLeft) {
        if (s.speed > gears[s.gear - 1] * .964 && gas && !stopping) this.shift(1);
        else if (s.gear > 1 && s.speed < gears[s.gear - 2] * (gas ? .68 : .46)) this.shift(-1);
      }
      const ceiling = gears[s.gear - 1];
      const speed = s.speed / 3.6;
      const engage = Math.min(1, Math.max(0, (s.t - .44) / .24));
      // Low speed is traction limited. At higher speeds available force falls
      // with speed while aerodynamic resistance grows approximately quadratically.
      const force = Math.min(launch, power / Math.max(1, speed));
      const traction = s.throttle * force * engage * (this.shiftLeft ? .08 : 1);
      const resistance = .18 + .77 * (1 - s.throttle) + this.drag * (s.speed / vmax) ** 2;
      const dv = traction - resistance - s.brake * 10.9;
      const next = Math.max(0, Math.min(ceiling, vmax, (speed + dv * STEP) * 3.6));
      s.g = approach(s.g, ((next - s.speed) / 3.6 / STEP) / 9.81, 19);
      s.distance += (s.speed + next) / 7.2 * STEP;
      s.speed = next;

      const idleNote = idle + 20 * Math.sin(7 * s.t) + 9 * Math.cos(14 * s.t);
      const startFlare = 1360 * Math.exp(-(((s.t - .49) / .235) ** 2));
      const clutch = s.throttle * Math.max(0, 1 - s.speed / 33) * .32 * limit;
      const target = Math.max(idleNote + startFlare + clutch, limit * s.speed / ceiling);
      const limiter = s.speed >= ceiling - .01 ? 115 * (.5 + .5 * Math.sin(s.t * 43)) : 0;
      s.rpm = Math.min(limit, approach(s.rpm, target - limiter, this.shiftLeft ? 25 : 17));
    }

    at(fraction) {
      const i = Math.max(0, Math.min(1, fraction)) * (this.samples.length - 1);
      const a = this.samples[Math.floor(i)], b = this.samples[Math.ceil(i)];
      const point = {...a};
      for (const k of ['t', 'rpm', 'speed', 'throttle', 'brake', 'g', 'distance', 'sweep']) {
        point[k] += (b[k] - a[k]) * (i % 1);
      }
      return point;
    }
  }
  window.CockpitModel = CockpitModel;
})();
