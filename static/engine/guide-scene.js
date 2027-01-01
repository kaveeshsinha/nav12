import * as THREE from './vendor/three.module.min.js';
import {createEngine} from './engine-model.js';
import {createGuideShell} from './guide-shell.js';
import {createMechanism} from './guide-mechanism.js';

// Soft boxes for reflections in the polished crank and exhaust. Everything is local.
function lightStudio(renderer, scene, accent) {
  const room = new THREE.Scene();
  room.background = new THREE.Color(0x36343b);
  const geometry = new THREE.PlaneGeometry();
  for (const [x, y, z, w, h, tint, power] of [
    [-5, 6, 4, 4, 10, 0xffffff, 6], [4, 7, -4, 6, 9, 0xf3f7ff, 8],
    [6, 1, 4, 6, 2, 0xe8edff, 3], [0, 0, -8, 7, 4, accent, 4],
    [0, -3, 8, 9, 2, 0xeeeeff, 3],
  ]) {
    const panel = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({color: tint}));
    panel.material.color.multiplyScalar(power);
    panel.scale.set(w, h, 1);
    panel.position.set(x, y, z);
    panel.lookAt(0, 0, 0);
    room.add(panel);
  }
  const generator = new THREE.PMREMGenerator(renderer);
  const environment = generator.fromScene(room, .032, .1, 30);
  scene.environment = environment.texture;
  scene.environmentIntensity = .44;
  generator.dispose();
  geometry.dispose();
  room.children.forEach(box => box.material.dispose());

  scene.add(new THREE.HemisphereLight(0xe1edff, 0x211318, 1.8));
  for (const [x, y, z, tint, power] of [
    [-3, 8, 6, 0xfff6ec, 3.9], [7, 1, 4, 0xd9e5ff, 1.35], [3, 4, -7, accent, 3.1],
  ]) {
    const light = new THREE.DirectionalLight(tint, power);
    light.position.set(x, y, z);
    scene.add(light);
  }
  return environment;
}

// Keep the original 812 study intact while giving it the same controls as the
// other independent assemblies. The timing pulley rotates at .65 rad/s.
function originalShell() {
  const model = createEngine(THREE);
  const {intake, banks, crank, headers} = model.parts;
  const sides = banks.children.filter(child => child.isGroup);
  return {
    group: model.group,
    update(turns, spread) {
      intake.position.y = spread * 2.46;
      crank.position.y = -spread * 2.6;
      sides.forEach((bank, i) => {
        const sign = i ? 1 : -1;
        bank.position.set(sign * (.19 + spread * 1.68), -.7 + spread * 1.03, 0);
        headers.children[i].position.x = sign * spread * 3.04;
      });
      for (const child of banks.children) {
        if (!child.isGroup) child.visible = spread < .1;
      }
      model.update(turns * Math.PI * 2 / .65, {running: true});
    },
    dispose: model.dispose,
  };
}

// Sample the assembly at rest once per view. During an orbit only these points
// are projected. The camera is independent of engine length and screen shape.
function profile(group) {
  const points = [];
  const matrix = new THREE.Matrix4();
  group.updateMatrixWorld(true);
  group.traverseVisible(mesh => {
    if (!mesh.isMesh) return;
    const position = mesh.geometry.attributes.position;
    const stride = Math.max(1, Math.floor(position.count / 240));
    for (let i = 0; i < (mesh.isInstancedMesh ? mesh.count : 1); i++) {
      if (mesh.isInstancedMesh) {
        mesh.getMatrixAt(i, matrix);
        matrix.premultiply(mesh.matrixWorld);
      } else matrix.copy(mesh.matrixWorld);
      for (let vertex = 0; vertex < position.count; vertex += stride) {
        points.push(new THREE.Vector3().fromBufferAttribute(position, vertex).applyMatrix4(matrix));
      }
    }
  });
  return points;
}

// The moving pistons fit inside their bores. Use their full envelope so the
// camera never breathes with a piston and the chamber tops stay in frame.
function coreProfile(spec) {
  const points = [];
  const half = Math.max(...spec.rows.flatMap(row => row.z)) + .85;
  for (const z of [-half, half]) {
    for (const x of [-.52, .52]) points.push(new THREE.Vector3(x, -1.42, z));
  }
  for (const row of spec.rows) {
    const a = row.angle * Math.PI / 180;
    for (const z of [row.z[0] - .39, row.z.at(-1) + .39]) {
      for (const x of [-.39, .39]) {
        points.push(new THREE.Vector3(2 * Math.sin(a) + x * Math.cos(a),
          2 * Math.cos(a) - x * Math.sin(a) - .82, z));
      }
    }
  }
  return points;
}

function fit(points, side, up, eye, width, height) {
  let left = -Infinity, right = -Infinity, top = -Infinity, bottom = -Infinity;
  for (const point of points) {
    const depth = point.dot(eye), x = point.dot(side) / width, y = point.dot(up) / height;
    right = Math.max(right, depth + x);
    left = Math.max(left, depth - x);
    top = Math.max(top, depth + y);
    bottom = Math.max(bottom, depth - y);
  }
  const distance = Math.max(right + left, top + bottom) * .5;
  return eye.clone().multiplyScalar(distance)
    .addScaledVector(side, (right - left) * width * .5)
    .addScaledVector(up, (top - bottom) * height * .5);
}

function poses(spec) {
  const inline = spec.rows.length === 1;
  const flat = spec.layout === 'flat-six';
  const wide = spec.rows.length === 4;
  const [yaw, pitch] = {
    'twin-turbo-v12': [.68, .46], v12: [.95, .51], v10: [-.76, .46], v8: [.82, .38],
    v6: [.48, .59], 'flat-six': [.55, .62], 'inline-six': [1.08, .38], 'inline-four': [-.65, .37],
    w12: [.86, .54], w16: [.77, .56], 'naturally-aspirated': [.95, .3],
    turbocharged: [.72, .47], supercharged: [.59, .46],
  }[spec.slug] || [.82, .42];
  return {
    assembled: {yaw, pitch, spread: 0, cut: 0},
    cutaway: {yaw: flat ? .63 : inline ? 1.22 : 1.04, pitch: flat ? .66 : wide ? .51 : .29, spread: 0, cut: 1},
    exploded: {yaw: inline ? .52 : 0, pitch: flat ? .51 : .2, spread: 1, cut: 0},
  };
}

export function createScene(canvas, context, spec) {
  const renderer = new THREE.WebGLRenderer({canvas, context, alpha: true, antialias: true});
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.14;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, .1, 70);
  const shell = spec.slug === 'na-v12' ? originalShell() : createGuideShell(THREE, spec);
  const core = createMechanism(THREE, spec);
  const environment = lightStudio(renderer, scene, spec.accent);
  const materials = new Set();
  shell.group.traverseVisible(child => {
    if (child.isMesh && !child.material.transparent) materials.add(child.material);
  });
  scene.add(shell.group, core.group);
  const internals = coreProfile(spec);
  shell.update(0, 1);
  const separated = profile(shell.group);
  shell.update(0, 0);
  const closed = profile(shell.group);

  const views = poses(spec);
  const goal = {...views.assembled};
  const pose = {...goal, yaw: goal.yaw * .6};
  let resized = true;
  function frame() {
    const {pitch, yaw, cut, spread} = pose;
    const eye = new THREE.Vector3(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch),
      Math.cos(yaw) * Math.cos(pitch));
    const side = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
    const up = new THREE.Vector3().crossVectors(eye, side);
    const h = Math.tan(camera.fov * Math.PI / 360);
    const fitTo = (points, height) => fit(points, side, up, eye, h * camera.aspect * .86, h * height);
    const position = new THREE.Vector3();
    if (cut + spread < 1) position.addScaledVector(fitTo(closed, .8), 1 - cut - spread);
    if (spread) position.addScaledVector(fitTo(separated, .85), spread);
    if (cut) position.addScaledVector(fitTo(internals, .71), cut);
    position.addScaledVector(up, (cut * .06 - .015) * position.dot(eye) * h);
    camera.position.copy(position);
    camera.lookAt(position.sub(eye));
  }
  function resize() {
    const {clientWidth: w, clientHeight: h} = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2, Math.sqrt(1350000 / (w * h))));
    renderer.setSize(w, h, false);
    resized = true;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function select(view) {
    Object.assign(goal, views[view]);
    // Take the shortest route home, even after several complete rotations.
    pose.yaw = goal.yaw + THREE.MathUtils.euclideanModulo(pose.yaw - goal.yaw + Math.PI, 2 * Math.PI) - Math.PI;
  }
  function rotate(dx, dy) {
    goal.yaw += dx;
    goal.pitch = THREE.MathUtils.clamp(goal.pitch + dy, -.7, 1.15);
  }
  function draw(turns, dt, instant) {
    let moving = false, changed = resized;
    for (const key of Object.keys(goal)) {
      const delta = goal[key] - pose[key];
      if (delta) changed = true;
      if (instant || Math.abs(delta) < .0004) pose[key] = goal[key];
      else {
        pose[key] += delta * (1 - Math.exp(-dt * (key === 'yaw' || key === 'pitch' ? 16 : 12)));
        moving = true;
      }
    }
    if (changed) frame();
    resized = false;
    const {cut, spread} = pose;
    shell.group.visible = cut < .99;
    core.group.visible = cut > .01 || spread > .01;
    if (shell.group.visible) {
      for (const material of materials) {
        const fade = cut > .01;
        if (material.transparent !== fade) {
          material.transparent = fade;
          material.needsUpdate = true;
        }
        material.opacity = fade ? (1 - cut) ** 2 : 1;
      }
      shell.update(turns, spread + cut * .23);
    }
    if (core.group.visible) core.update(turns);
    renderer.render(scene, camera);
    return moving;
  }
  function dispose() {
    environment.dispose();
    shell.dispose();
    core.dispose();
    renderer.dispose();
  }
  return {select, rotate, draw, resize, dispose};
}
