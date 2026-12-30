// Intake top dead centres in crank degrees, from the rear journal to the
// timing nose. On shared pins these are the right bank's phases. These are
// teaching diagrams, with illustrative timing rather than factory firing orders.
const four = [360, 180, 540, 0];
const six = [360, 120, 600, 240, 480, 0];
const timing = {
  'inline-four': four,
  'inline-six': six,
  // Adjacent boxer pins are 180° apart. Their pistons reach the heads
  // together, one on intake and the other on power.
  'flat-six': [600, 240, 120, 480, 360, 0],
  v6: [240, 480, 0],
  v8: four, // flat-plane
  supercharged: [180, 270, 450, 0], // cross-plane
  v10: [288, 576, 144, 432, 0],
  v12: six,
  w12: six,
  w16: [180, 405, 495, 270, 90, 585, 675, 0],
};

export function crankpins({slug, layout, rows}) {
  // Sorting along the shaft interleaves the staggered W rows. The flat-six
  // and straight engines get one journal per rod. V and W rods share in pairs.
  const bores = rows.flatMap(row => row.z.map(z => ({z, angle: row.angle})))
    .sort((a, b) => a.z - b.z);
  const phases = timing[slug] || timing[layout];
  const perPin = bores.length / phases.length;
  return phases.map((phase, i) => {
    const pair = bores.slice(i * perPin, (i + 1) * perPin);
    const right = pair[perPin - 1];
    const centre = (right.z + pair[0].z) / 2;
    const rotation = phase - right.angle;
    // A rod can begin its intake stroke on either turn of the four-stroke
    // cycle. Select the other turn on these left-bank pins to stagger firing.
    const otherTurn = (slug === 'supercharged' && i === 1) ||
                      (layout === 'w16' && phase % 360 >= 90);
    for (const bore of pair) {
      bore.start = (rotation + bore.angle) / 360 + (bore !== right && otherTurn ? 1 : 0);
    }
    return {centre, rotation, bores: pair};
  });
}

export function createMechanism(THREE, spec) {
  const group = new THREE.Group();
  group.name = spec.slug + ' cutaway';
  group.position.y = -.82;
  const shaft = new THREE.Group();
  shaft.name = 'Crankshaft';
  group.add(shaft);

  const tau = Math.PI * 2;
  const pins = crankpins(spec);
  const boxer = spec.layout === 'flat-six';
  const pitch = pins[1].centre - pins[0].centre;
  const bearing = boxer ? .094 : .27;
  const webDepth = boxer ? .08 : .12;
  const webOffset = boxer ? .13 : .24;
  const radius = .325, rodLength = 1.32, crown = .235, deck = 1.95;
  const metal = (color, metalness, roughness) =>
    new THREE.MeshStandardMaterial({color, metalness, roughness});
  const alloy = metal(0xb9bfc3, .79, .32);
  const chrome = metal(0xe1e3e4, .9, .2);
  const cast = metal(0x50585e, .76, .4);
  const graphite = metal(0x181d22, .55, .52);
  const bronze = metal(0xc69d6c, .85, .33);
  const glass = (color, opacity) => new THREE.MeshBasicMaterial({
    color, opacity, transparent: true, depthWrite: false, toneMapped: false,
  });
  const sleeve = glass(0xb4d7ff, .045);
  const charge = glass(0xffffff, .74);
  const rim = glass(0xffffff, .92);
  const phases = [0x41baff, 0xffc24e, 0xff5827, 0xd6dbe4].map(c => new THREE.Color(c));

  // Batch repeated details by geometry and finish. A wrist, for instance,
  // carries the skirt, all three rings and both ends of its pin together.
  const batches = new Map();
  const movingJoints = new Set();
  const dummy = new THREE.Object3D();
  const scratch = new THREE.Matrix4();
  const round = new THREE.CylinderGeometry(1, 1, 1, 32);
  const hex = new THREE.CylinderGeometry(1, 1, 1, 6);
  const box = new THREE.BoxGeometry();
  const tube = new THREE.CylinderGeometry(1, 1, 1, 32, 1, true);
  const axial = Math.PI / 2;
  const lip = new THREE.TorusGeometry(.38, .009, 5, 36).rotateX(axial);
  // Fade the gas away from the crown, leaving the deck and neighbouring
  // pistons legible. The gradient scales with the changing chamber volume.
  const volume = new THREE.CylinderGeometry(1, 1, 1, 32, 4);
  const vertices = volume.attributes.position;
  const fade = [];
  for (let i = 0; i < vertices.count; i++) {
    const t = .5 - vertices.getY(i);
    fade.push(1, 1, 1, .18 + .82 * t * t);
  }
  volume.setAttribute('color', new THREE.Float32BufferAttribute(fade, 4));
  charge.vertexColors = true;
  function add(parent, joint, geometry, material, x, y, z, w = 1, h = 1, d = 1, tilt = 0) {
    const dynamic = movingJoints.has(joint);
    const key = parent.id + '/' + geometry.id + '/' + material.id + '/' + dynamic;
    if (!batches.has(key)) batches.set(key, {parent, geometry, material, dynamic, items: []});
    dummy.position.set(x, y, z);
    dummy.rotation.set(tilt, 0, 0);
    dummy.scale.set(w, h, d);
    dummy.updateMatrix();
    batches.get(key).items.push({joint, local: dummy.matrix.clone()});
  }
  function plate(shape, depth) {
    const geometry = new THREE.ExtrudeGeometry(shape, {
      depth: depth - .024, bevelThickness: .012, bevelSize: .012,
      bevelSegments: 2, curveSegments: 5,
    });
    return geometry.translate(0, 0, -depth / 2 + .012);
  }
  // A counterweight opposite each crankpin, cut with a curved lower edge.
  const web = new THREE.Shape();
  web.moveTo(-.17, radius);
  web.bezierCurveTo(-.17, .56, .17, .56, .17, radius);
  web.lineTo(.21, -.065);
  web.lineTo(.36, -.43);
  web.quadraticCurveTo(0, -.7, -.36, -.43);
  web.lineTo(-.21, -.065);
  web.closePath();
  const cheek = plate(web, webDepth);
  const beam = new THREE.Shape();
  beam.moveTo(-.108, .095);
  beam.lineTo(-.055, rodLength);
  beam.lineTo(.055, rodLength);
  beam.lineTo(.108, .095);
  beam.closePath();
  const fork = plate(beam, .093);

  // One main bearing between throws, plus a bearing at each end.
  const halfSpan = pins.length * pitch / 2;
  for (let i = 0; i <= pins.length; i++) {
    const z = i * pitch - halfSpan;
    add(shaft, null, round, chrome, 0, 0, z, .17, bearing, .17, axial);
    add(shaft, null, round, graphite, 0, 0, z, .171, .025, .171, axial);
  }
  const flange = halfSpan + bearing / 2 + .016;
  for (const end of [-1, 1]) {
    add(shaft, null, round, cast, 0, 0, end * flange, .315, .115, .315, axial);
    add(shaft, null, round, alloy, 0, 0, end * (flange + .063), .288, .027, .288, axial);
    for (let i = 0; i < 8; i++) {
      const a = i * tau / 8;
      add(shaft, null, hex, graphite, .23 * Math.cos(a), .23 * Math.sin(a), end * (flange + .089),
        .037, .038, .037, axial);
    }
  }
  add(shaft, null, round, chrome, 0, 0, flange + .143, .143, .14, .143, axial);
  add(shaft, null, hex, cast, 0, 0, flange + .223, .105, .06, .105, axial);

  const cylinders = [];
  for (const {centre, rotation, bores} of pins) {
    const crank = new THREE.Object3D();
    crank.rotation.z = rotation * tau / 360;
    crank.position.z = centre;
    crank.updateMatrix();
    const face = webOffset + webDepth / 2;
    add(shaft, crank, round, chrome, 0, radius, 0, .124, 2 * webOffset - webDepth + .01, .124, axial);
    for (const side of [-1, 1]) {
      add(shaft, crank, cheek, cast, 0, 0, side * webOffset);
      add(shaft, crank, round, alloy, 0, radius, side * (face + .002), .126, .019, .126, axial);
      add(shaft, crank, round, graphite, 0, radius, side * (face + .015), .055, .012, .055, axial);
      for (const x of [-.17, .17]) {
        add(shaft, crank, round, graphite, x, -.395, side * face, .048, .012, .048, axial);
      }
    }

    for (const {z, angle, start} of bores) {
      const axis = angle * tau / 360;
      const piston = new THREE.Object3D();
      const rod = new THREE.Object3D();
      const gas = new THREE.Object3D();
      for (const joint of [piston, gas, rod]) movingJoints.add(joint);
      piston.rotation.z = gas.rotation.z = -axis;
      cylinders.push({piston, rod, gas, axis, z, sin: Math.sin(axis), cos: Math.cos(axis), start});

      // A light sleeve marks the bore without hiding the underside of the piston.
      const liner = new THREE.Object3D();
      liner.position.z = z;
      liner.rotation.z = -axis;
      liner.updateMatrix();
      add(group, liner, tube, sleeve, 0, (deck + .83) / 2, 0, .38, deck - .83, .38);
      add(group, liner, lip, chrome, 0, deck, 0);
      add(group, gas, volume, charge, 0, .5, 0, .365, 1, .365);
      add(group, piston, tube, rim, 0, crown + .013, 0, .367, .026, .367);

      // Machined skirt, dark ring pack, recessed crown and hollow wrist pin.
      add(group, piston, round, alloy, 0, .03, 0, .355, .38, .355);
      add(group, piston, round, chrome, 0, -.15, 0, .358, .023, .358);
      for (const y of [.095, .141, .187]) {
        add(group, piston, round, graphite, 0, y, 0, .36, .023, .36);
      }
      add(group, piston, round, chrome, 0, .22, 0, .36, .03, .36);
      add(group, piston, round, cast, 0, crown, 0, .282, .006, .282);
      add(group, piston, round, alloy, 0, crown + .003, 0, .267, .005, .267);
      for (const face of [-1, 1]) {
        add(group, piston, round, chrome, 0, 0, face * .35, .08, .033, .08, axial);
        add(group, piston, round, graphite, 0, 0, face * .368, .062, .014, .062, axial);
        add(group, piston, round, cast, 0, 0, face * .377, .043, .006, .043, axial);
      }

      add(group, rod, fork, alloy, 0, 0, 0);
      add(group, rod, round, alloy, 0, 0, 0, .18, .14, .18, axial);
      for (const face of [-1, 1]) {
        add(group, rod, round, bronze, 0, 0, face * .07, .14, .012, .14, axial);
        add(group, rod, box, cast, 0, .67, face * .045, .07, .95, .009);
        add(group, rod, hex, chrome, face * .155, 0, 0, .038, .15, .038);
      }
    }
  }

  const moving = [];
  function sync({items, mesh}) {
    for (let i = 0; i < items.length; i++) {
      const {joint, local} = items[i];
      mesh.setMatrixAt(i, joint ? scratch.multiplyMatrices(joint.matrix, local) : local);
    }
    mesh.instanceMatrix.needsUpdate = true;
  }
  for (const batch of batches.values()) {
    const {parent, geometry, material, items} = batch;
    const mesh = batch.mesh = new THREE.InstancedMesh(geometry, material, items.length);
    mesh.frustumCulled = false;
    parent.add(mesh);
    if (batch.dynamic) {
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      moving.push(batch);
    } else sync(batch);
  }
  const colours = moving.filter(b => b.material === charge || b.material === rim);
  const colour = new THREE.Color();
  function update(turns = 0) {
    shaft.rotation.z = -turns * tau;
    for (let i = 0; i < cylinders.length; i++) {
      const {piston, rod, gas, axis, z, sin, cos, start} = cylinders[i];
      const cycle = ((turns - start) % 2 + 2) % 2;
      const angle = cycle * tau;
      const lateral = radius * Math.sin(angle);
      // Exact slider-crank constraint. The wrist moves only along its bore,
      // while its distance to the rotating journal stays constant.
      const height = radius * Math.cos(angle) + Math.sqrt(rodLength ** 2 - lateral ** 2);
      rod.position.set(radius * Math.sin(axis + angle), radius * Math.cos(axis + angle), z);
      rod.rotation.z = -axis + Math.asin(lateral / rodLength);
      piston.position.set(sin * height, cos * height, z);
      gas.position.set(sin * (height + crown), cos * (height + crown), z);
      gas.scale.y = deck - height - crown;
      rod.updateMatrix();
      piston.updateMatrix();
      gas.updateMatrix();

      const stroke = Math.floor(cycle * 2);
      const progress = cycle * 2 - stroke;
      colour.copy(phases[stroke]);
      colour.lerp(phases[(stroke + 1) % 4], THREE.MathUtils.smoothstep(progress, .9, 1));
      if (stroke === 2) colour.multiplyScalar(1 + .65 * Math.sin(progress * Math.PI));
      for (const batch of colours) batch.mesh.setColorAt(i, colour);
    }
    for (const batch of moving) sync(batch);
    for (const batch of colours) batch.mesh.instanceColor.needsUpdate = true;
  }

  function dispose() {
    const geometries = new Set(), materials = new Set();
    for (const {mesh} of batches.values()) {
      mesh.dispose();
      geometries.add(mesh.geometry);
      materials.add(mesh.material);
    }
    geometries.forEach(g => g.dispose());
    materials.forEach(m => m.dispose());
  }
  update();
  return {group, update, dispose};
}
