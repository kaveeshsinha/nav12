// Run with node tests/cockpit_model.js. Use the shipped tuning via the Python
// standard library so these checks cannot drift from the Flask configuration.
'use strict';
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const path = require('node:path');
const cars = JSON.parse(execFileSync(process.env.PYTHON || 'python3', [
  '-c', 'import json, cockpit; print(json.dumps(cockpit.COCKPITS))'
], {cwd: path.join(__dirname, '..'), encoding: 'utf8'}));
global.window = {};
require('../static/cockpit/model.js');

for (const [slug, spec] of Object.entries(cars)) {
  const shifts = [];
  const model = new window.CockpitModel(spec, down => shifts.push(down));
  const run = (seconds, gas, brake) => {
    for (let frame = 0; frame < seconds * 60; frame++) {
      model.advance(1 / 60, gas, brake);
      const s = model.state;
      assert.ok(s.gear >= 1 && s.gear <= spec.gears.length);
      assert.ok(s.speed >= 0 && s.speed <= Math.min(spec.vmax, spec.gears[s.gear - 1]));
      assert.ok(s.rpm >= 0 && s.rpm <= spec.limit);
      assert.ok(s.throttle >= 0 && s.throttle <= 1 && s.brake >= 0 && s.brake <= 1);
      assert.ok(Number.isFinite(s.g));
    }
  };

  // The off state ignores throttle and paddle input.
  assert.equal(model.shift(1), false);
  model.advance(.1, true, false);
  assert.equal(model.state.rpm, 0);
  assert.equal(model.state.gear, 0);
  assert.equal(model.samples.length, 0);

  model.start();
  model.auto = false;
  assert.equal(model.shift(-1), false);
  run(2, false, false);
  assert.ok(Math.abs(model.state.rpm - spec.idle) < 50);
  assert.equal(model.state.speed, 0);
  run(6, true, false);
  assert.equal(model.state.speed, spec.gears[0]);
  assert.equal(model.shift(1), true);
  assert.equal(model.shift(1), false, 'No second shift while the gearbox is busy');
  run(2, true, false);
  assert.ok(model.state.speed > spec.gears[0]);
  assert.equal(model.shift(-1), false, 'An over-rev downshift must be refused');
  assert.equal(model.state.gear, 2);
  run(3, false, true);
  assert.equal(model.shift(-1), true);
  assert.deepEqual(shifts, [false, true]);

  model.auto = true;
  model.start();
  run(75, true, false);
  assert.equal(model.state.gear, spec.gears.length, slug);
  assert.equal(model.state.speed, spec.vmax, slug);
  assert.equal(model.shift(1), false);
  const peak = model.state.speed;
  run(1, true, true);
  assert.ok(model.state.speed < peak && model.state.g < 0);
  assert.ok(model.state.brake > .95 && model.state.throttle < .05);
  run(13, false, true);
  assert.equal(model.state.speed, 0);
  assert.equal(model.state.gear, 1);

  // Clamp out-of-range seeks and interpolate between the 20 Hz samples.
  const history = model.samples;
  assert.equal(history.length, 601);
  assert.ok(history[0].t > 0);
  assert.ok(Math.abs(history.at(-1).t - history[0].t - 30) < 1e-8);
  assert.deepEqual(model.at(-1), history[0]);
  assert.deepEqual(model.at(2), history.at(-1));
  const middle = model.at(150.5 / 600);
  assert.ok(Math.abs(middle.t - (history[150].t + history[151].t) / 2) < 1e-8);
  assert.equal(middle.gear, history[150].gear);
  model.stop();
  assert.equal(model.samples.length, 601);
  assert.equal(model.state.gear, 0);
  model.start();
  assert.equal(model.samples.length, 1);
  console.log(slug, 'passed');
}
