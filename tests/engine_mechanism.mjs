// Run with Node 22+ from the repository root. Uses the local Three.js math and
// mesh classes only, so no browser, installed package or GPU is required.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createGuideShell} from '../static/engine/guide-shell.js';
import * as THREE from '../static/engine/vendor/three.module.min.js';
import {guideSlugs, guideSpec} from '../static/engine/guide-spec.js';
import {crankpins, createMechanism} from '../static/engine/guide-mechanism.js';

const matrix = new THREE.Matrix4();
const crankpin = new THREE.Vector3();
const bigEnd = new THREE.Vector3();
const wrist = new THREE.Vector3();
const piston = new THREE.Vector3();
const direction = new THREE.Vector3();
const tolerance = 1e-5; // Instance buffers are Float32.

const catalogue = name => JSON.parse(readFileSync(new URL('../catalogue/' + name + '.json', import.meta.url)));
const stories = catalogue('engine_stories');
const {cars} = catalogue('vehicles');
assert.deepEqual(Object.keys(stories).sort(), [...guideSlugs].sort());

function checkShell(spec) {
  const shell = createGuideShell(THREE, spec);
  const parts = [];
  shell.group.traverse(child => {
    if (child.name) parts.push(child.name);
    if (!child.isMesh) return;
    assert.ok(child.geometry.attributes.position.array.every(Number.isFinite));
  });
  const howMany = name => parts.filter(part => part === name).length;
  assert.equal(howMany('Turbocharger'), spec.turbos, spec.slug);
  assert.equal(howMany('Supercharger'), Number(spec.boost === 'supercharged'), spec.slug);
  assert.equal(howMany('Cylinder bank'), Math.min(spec.rows.length, 2), spec.slug);
  const snapshot = spread => {
    shell.update(.125, spread);
    shell.group.updateMatrixWorld(true);
    const state = [];
    shell.group.traverse(part => state.push(...part.matrixWorld.elements));
    assert.ok(state.every(Number.isFinite));
    return state;
  };
  const assembled = snapshot(0);
  assert.notDeepEqual(snapshot(1), assembled);
  assert.deepEqual(snapshot(0), assembled);
  shell.dispose();
}

for (const slug of guideSlugs) {
  const spec = guideSpec(slug);
  const car = cars.find(record => record.slug === stories[slug].car);
  assert.equal(spec.layout, car.engine_layout, slug);
  assert.equal(spec.turbos, car.turbo_count, slug);
  assert.equal(spec.boost, car.induction, slug);
  if (slug !== 'na-v12') checkShell(spec);
  const pins = crankpins(spec);
  const bores = pins.flatMap(pin => pin.bores);
  const starts = bores.map(({start}) => (Math.round(start * 360) + 720) % 720);
  assert.equal(bores.length, spec.count, slug);
  assert.equal(new Set(starts).size, spec.count, slug + ' has distinct four-stroke phases');
  assert.equal(starts.at(-1), 0, slug + ' starts on intake');
  if (spec.layout === 'flat-six') {
    assert.equal(pins.length, 6);
    for (let i = 0; i < 6; i += 2) {
      assert.equal(Math.abs(pins[i].rotation - pins[i + 1].rotation) % 360, 180);
      assert.equal(Math.abs(starts[i] - starts[i + 1]), 360);
    }
  }

  const model = createMechanism(THREE, spec);
  const shaft = model.group.getObjectByName('Crankshaft');
  const extruded = mesh => mesh.geometry?.type === 'ExtrudeGeometry';
  const webs = shaft.children.find(extruded);
  const rods = model.group.children.find(extruded);
  const rims = model.group.children.find(mesh => mesh.instanceColor && !mesh.material.vertexColors);
  assert.equal(rods.count, spec.count, slug);
  assert.equal(rims.count, spec.count, slug);
  assert.equal(webs.count, 2 * pins.length, slug);

  // Inspect the actual matrices sent to the renderer, independently of the
  // equations used to place the linkage. Each rod must meet both of its pins.
  for (let degree = 0; degree <= 720; degree++) {
    model.update(degree / 360);
    shaft.updateMatrix();
    let i = 0;
    pins.forEach((pin, j) => {
      webs.getMatrixAt(j * 2, matrix);
      crankpin.set(0, .325, 0).applyMatrix4(matrix).applyMatrix4(shaft.matrix);
      for (const bore of pin.bores) {
        rods.getMatrixAt(i, matrix);
        bigEnd.setFromMatrixPosition(matrix);
        crankpin.z = bore.z;
        assert.ok(bigEnd.distanceTo(crankpin) < tolerance, slug + ' big end at ' + degree);
        wrist.set(0, 1.32, 0).applyMatrix4(matrix);
        rims.getMatrixAt(i, matrix);
        direction.setFromMatrixColumn(matrix, 1).normalize();
        piston.setFromMatrixPosition(matrix).addScaledVector(direction, -.248);
        assert.ok(piston.distanceTo(wrist) < tolerance, slug + ' wrist at ' + degree);
        const angle = bore.angle * Math.PI / 180;
        assert.ok(Math.abs(wrist.x * Math.cos(angle) - wrist.y * Math.sin(angle)) < tolerance,
                  slug + ' bore alignment at ' + degree);
        i++;
      }
    });
  }
  model.dispose();
}
console.log('Verified 0–720° crankshaft travel for all ' + guideSlugs.length + ' guides.');
