import * as THREE from './vendor/three.module.min.js';
import {createEngine} from './engine-model.js';
import {createMechanism} from './v12-mechanism.js';

// Soft boxes for reflections in the polished crank and exhaust. Everything is local.
function lightStudio(renderer, scene) {
  const room = new THREE.Scene();
  room.background = new THREE.Color(0x36343b);
  const geometry = new THREE.PlaneGeometry();
  for (const [x, y, z, w, h, tint, power] of [
    [-5, 6, 4, 4, 10, 0xffffff, 6], [4, 7, -4, 6, 9, 0xf3f7ff, 8],
    [6, 1, 4, 6, 2, 0xe8edff, 3], [0, 0, -8, 7, 4, 0xff3f35, 4],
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
    [-3, 8, 6, 0xfff6ec, 3.9], [7, 1, 4, 0xd9e5ff, 1.35], [3, 4, -7, 0xff7462, 3.1],
  ]) {
    const light = new THREE.DirectionalLight(tint, power);
    light.position.set(x, y, z);
    scene.add(light);
  }
  return environment;
}

const views = {
  assembled: {yaw: .82, pitch: .42, distance: 11.8, centre: .04, spread: 0, cut: 0},
  cutaway: {yaw: 1.05, pitch: .27, distance: 8.65, centre: -.16, spread: 0, cut: 1},
  exploded: {yaw: 0, pitch: .19, distance: 18.85, centre: .02, spread: 1, cut: 0},
};

export function createScene(canvas, context) {
  const renderer = new THREE.WebGLRenderer({canvas, context, alpha: true, antialias: true});
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.14;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, .1, 70);
  const shell = createEngine(THREE);
  const core = createMechanism(THREE);
  const environment = lightStudio(renderer, scene);
  const {intake, banks, crank, headers} = shell.parts;
  const sides = banks.children.filter(child => child.isGroup);
  const materials = Object.values(shell.materials).filter(mat => mat !== shell.materials.flow);
  scene.add(shell.group, core.group);

  const goal = {...views.assembled};
  const pose = {...goal, yaw: .48, distance: 13.7};
  function resize() {
    const {clientWidth: w, clientHeight: h} = canvas;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2, Math.sqrt(1350000 / (w * h))));
    renderer.setSize(w, h, false);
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
    let moving = false;
    for (const key of Object.keys(goal)) {
      const delta = goal[key] - pose[key];
      if (instant || Math.abs(delta) < .0004) pose[key] = goal[key];
      else {
        pose[key] += delta * (1 - Math.exp(-dt * (key === 'yaw' || key === 'pitch' ? 11 : 7)));
        moving = true;
      }
    }
    const {yaw, pitch, centre, cut, spread} = pose;
    // Keep room for the length of the crank when looking down from above.
    const distance = pose.distance * Math.max(1, 1.3 / camera.aspect,
      1 + Math.max(0, Math.abs(pitch) - .42) * (.36 + cut * .44));
    camera.position.set(Math.sin(yaw) * Math.cos(pitch) * distance, centre + Math.sin(pitch) * distance,
      Math.cos(yaw) * Math.cos(pitch) * distance);
    camera.lookAt(0, centre, 0);

    shell.group.visible = cut < .99;
    core.group.visible = cut > .01 || spread > .01;
    if (shell.group.visible) {
      const separation = spread + cut * .27;
      intake.position.y = separation * 2.46;
      crank.position.y = -separation * 2.6;
      sides.forEach((bank, i) => {
        const sign = i ? 1 : -1;
        bank.position.set(sign * (.19 + separation * 1.68), -.7 + separation * 1.03, 0);
        headers.children[i].position.x = sign * separation * 3.04;
      });
      banks.children.forEach(child => {
        if (!child.isGroup) child.visible = separation < .1; // rear hoses
      });
      for (const material of materials) {
        const fade = cut > .01;
        if (material.transparent !== fade) {
          material.transparent = fade;
          material.needsUpdate = true;
        }
        material.opacity = fade ? (1 - cut) ** 2 : 1;
      }
      // The shell's timing pulley accepts seconds at 0.65 radians per second.
      shell.update(turns * Math.PI * 2 / .65, {running: true});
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
