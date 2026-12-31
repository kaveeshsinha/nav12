(() => {
  'use strict';

  const clamp = n => Math.max(0, Math.min(1, n));
  const gear = n => n || 'N';
  const force = g => (Math.abs(g) < .005 ? 0 : g).toFixed(2).replace('-', '−');
  const seconds = t => t.toFixed(1) + ' s';
  const write = (node, value) => {
    if (node.textContent !== String(value)) node.textContent = value;
  };

  window.TelemetryPanel = class {
    constructor(onAction) {
      const root = this.root = document.querySelector('[data-telemetry]');
      const find = selector => root.querySelector(selector);
      this.status = find('[data-tel-state]');
      this.review = find('.tel-review');
      this.open = find('[data-tel-action="replay"]');
      this.toggle = find('[data-tel-action="toggle"]');
      this.exit = find('[data-tel-action="live"]');
      this.range = find('[data-tel-scrub]');
      this.clock = find('[data-tel-time]');
      this.total = find('[data-tel-duration]');
      this.empty = find('.tel-empty');
      this.force = find('[data-tel-force]');
      this.arc = find('[data-tel-arc]');
      this.needle = find('[data-tel-needle]');
      this.outputs = root.querySelectorAll('[data-tel-value]');
      this.bars = root.querySelectorAll('[data-tel-bar]');
      const colors = getComputedStyle(root);
      this.channels = [
        ['speed', 0, Number(root.dataset.vmax), colors.getPropertyValue('--tel-speed')],
        ['rpm', 0, Number(root.dataset.limit), colors.getPropertyValue('--tel-rpm')],
        ['g', -1.5, 1.5, colors.getPropertyValue('--tel-g')]
      ];
      root.querySelectorAll('[data-tel-action]').forEach(button => {
        button.addEventListener('click', () => onAction(button.dataset.telAction));
      });
      this.range.addEventListener('input', () => onAction('scrub', this.range.valueAsNumber / 1000));
      const plot = find('[data-tel-plot]');
      const seek = event => {
        const rect = plot.getBoundingClientRect();
        onAction('scrub', clamp((event.clientX - rect.left - 5) / (rect.width - 10)));
      };
      plot.addEventListener('pointerdown', event => {
        if (this.review.hidden || event.button !== 0 || !event.isPrimary) return;
        plot.setPointerCapture(event.pointerId);
        seek(event);
      });
      plot.addEventListener('pointermove', event => {
        if (!this.review.hidden && plot.hasPointerCapture(event.pointerId)) seek(event);
      });

      this.ctx = plot.getContext('2d');
      new ResizeObserver(([entry]) => {
        const {width, height} = entry.contentRect;
        const dpr = Math.min(devicePixelRatio || 1, 2);
        plot.width = Math.round(width * dpr);
        plot.height = Math.round(height * dpr);
        this.width = width;
        this.height = height;
        this.ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
        if (this.last) this.draw(...this.last);
      }).observe(plot);
    }

    render(state, samples, replay) {
      const duration = samples.length > 1 ? samples[samples.length - 1].t - samples[0].t : 0;
      const replaying = Boolean(replay);
      const playing = Boolean(replay?.playing);
      const record = !replaying && state.running;
      const focus = document.activeElement;
      this.root.classList.toggle('is-recording', record);
      this.root.classList.toggle('is-replaying', replaying);
      this.root.classList.toggle('is-playing', playing);
      write(this.status, replaying ? 'Replay' : (record ? 'Live' : 'Ready'));
      this.open.disabled = duration <= 0;
      this.open.hidden = replaying;
      this.review.hidden = this.toggle.hidden = this.exit.hidden = !replaying;
      if (replaying) {
        this.toggle.setAttribute('aria-label', playing ? 'Pause replay' : 'Play replay');
        this.range.value = Math.round(1000 * replay.fraction);
        const elapsed = seconds(duration * replay.fraction);
        this.range.setAttribute('aria-valuetext', elapsed + ' of ' + seconds(duration));
        write(this.clock, elapsed);
        write(this.total, seconds(duration));
        if (focus === this.open) this.toggle.focus({preventScroll:true});
      } else if (focus === this.exit || focus === this.toggle || focus === this.range) {
        this.open.focus({preventScroll:true});
      }

      const values = {
        speed: Math.round(state.speed),
        rpm: Math.round(state.rpm),
        gear: gear(state.gear),
        g: force(state.g),
        throttle: Math.round(state.throttle * 100) + '%',
        brake: Math.round(state.brake * 100) + '%'
      };
      write(this.force, values.g);
      this.outputs.forEach(out => write(out, values[out.dataset.telValue]));
      this.bars.forEach(bar => { bar.style.transform = 'scaleX(' + clamp(state[bar.dataset.telBar]) + ')'; });
      const turn = Math.min(1, Math.max(-1, state.g / 1.5));
      this.needle.setAttribute('transform', 'rotate(' + (90 * turn) + ' 122 119)');
      this.arc.setAttribute('transform', turn < 0 ? 'translate(244 0) scale(-1 1)' : '');
      this.arc.style.strokeDasharray = Math.abs(turn) * 150 + ' 150';
      this.empty.hidden = state.running || duration > 0;
      this.last = [samples, duration, replay?.fraction ?? 1, replaying ? state : samples[samples.length - 1]];
      this.draw(...this.last);
    }

    draw(samples, duration, fraction, point) {
      if (!this.width || !this.height || !this.ctx) return;
      const ctx = this.ctx;
      const width = this.width, height = this.height;
      const top = 23, floor = height - 23;
      const x = ratio => 5 + ratio * (width - 10);
      const y = ratio => floor - clamp(ratio) * (floor - top);
      const divisions = width < 500 ? 4 : 6;
      ctx.clearRect(0, 0, width, height);
      ctx.textBaseline = 'middle';
      ctx.font = '500 10px Inter, sans-serif';
      ctx.fillStyle = '#a8acb8';
      ctx.strokeStyle = '#ffffff14';
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let i = 0; i <= divisions; i++) {
        const a = i / divisions;
        ctx.moveTo(x(a), top);
        ctx.lineTo(x(a), floor);
        ctx.textAlign = i === 0 ? 'left' : i === divisions ? 'right' : 'center';
        if (duration > 0 && (duration >= 1 || !i || i === divisions)) {
          ctx.fillText(seconds(duration * a), x(a), height - 8);
        }
      }
      for (let i = 0; i <= 4; i++) {
        ctx.moveTo(x(0), y(i / 4));
        ctx.lineTo(x(1), y(i / 4));
      }
      ctx.stroke();
      if (duration <= 0) return;

      // Timings come from the simulation clock. Dropped frames never stretch a gear.
      const elapsed = sample => (sample.t - samples[0].t) / duration;
      ctx.textAlign = 'center';
      let lastLabel = -30;
      for (let i = 0; i < samples.length; i++) {
        const sample = samples[i];
        if (i && samples[i - 1].gear === sample.gear) continue;
        const at = x(elapsed(sample));
        ctx.fillStyle = '#c4c8d0';
        ctx.beginPath();
        ctx.arc(at, top, 2.2, 0, Math.PI * 2);
        ctx.fill();
        if (at - lastLabel > 17) {
          ctx.fillText(gear(sample.gear), at, 9);
          lastLabel = at;
        }
        ctx.fillStyle = '#ffffff20';
        ctx.fillRect(at, top, 1, floor - top);
      }
      const selected = x(fraction);
      for (const [key, low, high, color] of this.channels) {
        ctx.beginPath();
        samples.forEach(sample => {
          ctx.lineTo(x(elapsed(sample)), y((sample[key] - low) / (high - low)));
        });
        ctx.lineWidth = key === 'g' ? 1.3 : 1.9;
        ctx.lineJoin = 'round';
        ctx.strokeStyle = color;
        ctx.stroke();
        if (key === 'speed') {
          const wash = ctx.createLinearGradient(0, top, 0, floor);
          wash.addColorStop(0, '#78d6ff36');
          wash.addColorStop(1, '#78d6ff04');
          ctx.fillStyle = wash;
          ctx.lineTo(x(1), floor);
          ctx.lineTo(x(0), floor);
          ctx.fill();
        }
      }
      if (fraction < 1) {
        ctx.fillStyle = '#1011169c';
        ctx.fillRect(selected, 0, width - selected, floor + 2);
      }
      ctx.fillStyle = '#ffffffe0';
      ctx.fillRect(selected - .5, top, 1, floor - top);
      for (const [key, low, high, color] of this.channels) {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(selected, y((point[key] - low) / (high - low)), 3.1, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  };
})();
