/**
 * Original NaV12 teaching models. Dimensions and pipe runs are illustrative.
 * The bank origins, cylinder stations and deck height follow the moving core.
 * Y is up, +Z is the drive face. Each group travels independently on separation.
 */
export function createGuideShell(THREE, spec) {
  const group = new THREE.Group();
  const {slug, layout, rows, turbos} = spec;
  const inline = rows.length === 1;
  const boxer = layout === 'flat-six';
  const wide = rows.length === 4;
  const classic = slug === 'naturally-aspirated';
  const blower = slug === 'supercharged';
  const hotV = slug === 'v6';
  const stations = rows.flatMap(row => row.z);
  const front = Math.max(...stations) + .47;
  const length = 2 * front, shaftY = -.82;
  const pi = Math.PI, tau = pi * 2;
  const forward = [pi / 2, 0, 0], lateral = [0, 0, pi / 2];
  const signs = [-1, 1];
  const {section, spin, box, tube, disc, ring, bolt, finish} = tooling(THREE, group);
  const paint = spec.alloy || spec.accent;
  const trim = spec.accent;
  const alloy = 0xb5bdc4, cast = 0x686f78, satin = 0x363b43, black = 0x171a20;
  const chrome = 0xe6e8eb, rubber = 0x0b0d10, gold = 0xc49651, bronze = 0xaf9477;
  const headerMetal = slug === 'v12' ? gold : classic || boxer ? chrome : bronze;

  // Ribbed lower casing, machined split line and timing drive below the bank roots.
  const bed = section('Crankcase', [0, -2.67, 0]);
  const half = wide || boxer ? 1.02 : inline ? .75 : .91;
  box(bed, cast, [0, -.7, 0], [2 * half, 1.34, length]);
  box(bed, alloy, [0, -1.3, 0], [2 * half + .1, .13, length + .08]);
  box(bed, black, [0, -1.59, 0], [2 * half - .14, .5, length - .08]);
  box(bed, cast, [0, -1.85, 0], [2 * half - .22, .1, length - .28]);
  for (let z = -front + .24; z < front - .08; z += .29) {
    box(bed, cast, [0, -1.58, z], [2 * half - .06, .45, .07]);
    for (const s of signs) {
      box(bed, satin, [s * half, -.57, z], [.054, .98, .095]);
      bolt(bed, [s * (half + .05), -1.29, z], lateral);
    }
  }
  for (const s of signs) {
    box(bed, alloy, [s * half, -.95, 0], [.13, .1, length - .08]);
  }
  disc(bed, cast, [0, shaftY, -front - .11], .68, .25, forward);
  disc(bed, black, [0, shaftY, -front - .245], .54, .04, forward);
  ring(bed, chrome, [0, shaftY, -front - .28], .41, .032);
  box(bed, alloy, [0, -.55, front], [2 * half + .09, 1.68, .27]);
  box(bed, satin, [0, -.55, front + .12], [2 * half - .1, 1.5, .11]);

  if (boxer) {
    // This casing is exposed when the banks lie flat. Pick out the central
    // split, the through fasteners, and the transverse reinforcing ribs.
    box(bed, satin, [0, -.015, 0], [.23, .108, length]);
    for (const z of rows[0].z) {
      box(bed, cast, [0, -.01, z], [1.78, .082, .102]);
      for (const s of signs) bolt(bed, [s * .706, .056, z], undefined, .079);
    }
    disc(bed, alloy, [0, .061, 0], .034, length, forward);
  }

  const pulleyZ = front + .28;
  function pulley(parent, x, y, r) {
    const wheel = spin(parent, [x, y, pulleyZ], -.49 / r);
    disc(wheel, black, [0, 0, 0], r, .21, forward);
    disc(wheel, alloy, [0, 0, .08], r * .72, .09, forward);
    disc(wheel, satin, [0, 0, .12], r * .52, .05, forward);
    ring(wheel, chrome, [0, 0, .11], r * .88, .017);
    bolt(wheel, [0, 0, .16], forward, r * .18);
    for (let i = 0; i < 6; i++) {
      const a = tau * i / 6;
      bolt(wheel, [.61 * r * Math.sin(a), .61 * r * Math.cos(a), .13], forward, .061 * r);
    }
  }
  pulley(bed, 0, shaftY, .49);
  for (const s of signs) {
    const x = (half - .18) * s;
    pulley(bed, x, -.04, .247);
    box(bed, black, [s * .3, -.04, pulleyZ], [.67, .044, .13]);
    tube(bed, rubber, [
      [x, .21, pulleyZ], [x + s * .24, .036, pulleyZ],
      [x + s * .195, -.22, pulleyZ], [s * .375, -1.165, pulleyZ], [0, -1.325, pulleyZ],
    ], .04);
    for (const y of [-1.23, -.52, .21]) bolt(bed, [s * (half - .035), y, front + .143], forward);
  }

  // A staggered W pairs its adjacent narrow rows under one wide head per side.
  const banks = (inline ? [1] : signs).map(s => {
    const side = rows.filter(row => inline || Math.sign(row.angle) === s);
    const z = side.flatMap(row => row.z).sort((a, b) => a - b);
    const angle = side.reduce((sum, row) => sum + row.angle, 0) / side.length * pi / 180;
    const sin = Math.sin(angle), cos = Math.cos(angle);
    const width = wide ? 1.65 : inline ? 1.33 : 1.18;
    const centre = (z[0] + z.at(-1)) / 2, span = z.at(-1) - z[0] + .92;
    const head = section('Cylinder bank', [2.05 * sin, 2.3 * cos, 0]);
    head.position.y = shaftY;
    head.rotation.z = -angle;
    box(head, cast, [0, 1.04, centre], [width - .09, 1.28, span]);
    box(head, alloy, [0, 1.5, centre], [width + .07, .17, span + .045]);
    box(head, satin, [0, 1.69, centre], [width, .25, span - .04]);
    box(head, alloy, [0, 1.91, centre], [width + .04, .22, span + .04]);
    box(head, rubber, [0, 2.04, centre], [width + .08, .06, span + .05]);
    box(head, classic ? cast : black, [0, 2.16, centre], [width + .03, .23, span]);
    const edge = width / 2;
    for (const sign of signs) {
      disc(head, chrome, [sign * (edge + .065), 1.92, centre], .041, span - .25, forward);
      for (const station of z) {
        box(head, alloy, [sign * (edge - .028), .99, station], [.082, .94, .085]);
        bolt(head, [sign * (edge + .046), 1.49, station], lateral);
        bolt(head, [sign * (edge - .075), 2.28, station]);
      }
    }

    // Each reference gets a distinct cover silhouette, finish and rib pattern.
    if (classic) {
      // Paired polished cam housings and exposed plug row of a period straight six.
      for (const sign of signs) {
        disc(head, alloy, [.355 * sign, 2.24, 0], .239, span, forward);
        disc(head, chrome, [.355 * sign, 2.24, span / 2], .206, .067, forward);
        disc(head, cast, [.355 * sign, 2.24, span / 2 + .043], .14, .035, forward);
        box(head, chrome, [.355 * sign, 2.478, 0], [.09, .03, span - .2]);
        for (const station of z) bolt(head, [.355 * sign, 2.5, station]);
      }
      for (const station of z) {
        disc(head, black, [0, 2.34, station], .102, .17);
        tube(head, paint, [[0, 2.42, station], [0, 2.55, station], [-.6, 2.52, station - .26], [-.8, 1.81, station - .46]], .031);
      }
    } else if (wide) {
      const chiron = slug === 'w16';
      box(head, chiron ? alloy : paint, [0, 2.32, centre], [width - .13, .36, span]);
      box(head, black, [0, 2.5, centre], [width - .39, .075, span - .19]);
      for (const sign of signs) {
        box(head, chiron ? paint : alloy, [.51 * sign, 2.54, centre], [.16, .078, span - .35]);
        box(head, chrome, [.325 * sign, 2.54, centre], [.024, .058, span - .35]);
      }
      for (const station of z) {
        for (const sign of signs) {
          box(head, chiron ? chrome : gold, [.138 * sign, 2.553, station], [.05, .04, .47], [0, -.58 * sign, 0]);
        }
      }
    } else if (slug === 'inline-four' || slug === 'v12') {
      box(head, satin, [0, 2.32, centre], [width - .14, .22, span]);
      for (let i = -4; i <= 4; i++) {
        box(head, i === 0 ? paint : alloy, [i * .112, 2.435, centre], [i ? .043 : .14, .04, span - .3]);
      }
      if (inline) {
        for (const [i, colour] of [trim, 0x344490, 0xcd2525].entries()) {
          box(head, colour, [0, 2.46, -.85 + i * .14], [.99, .036, .11], [0, -.32, 0]);
        }
      }
    } else {
      const sculpted = slug === 'v10' || slug === 'v8';
      box(head, sculpted ? black : paint, [0, 2.282, centre], [width - .11, .3, span]);
      for (const sign of signs) {
        box(head, sculpted ? paint : chrome, [sign * width * .336, 2.43, centre], [.087, .052, span - .28]);
      }
      if (boxer || slug === 'twin-turbo-v12') {
        for (const station of z) {
          disc(head, black, [0, 2.46, station], .133, .075);
          bolt(head, [0, 2.518, station], undefined, .074);
        }
      } else {
        for (const station of z) {
          for (const d of [-.123, .123]) {
            box(head, sculpted ? trim : black, [0, 2.445, station + d], [.59, .06, .111], [0, -.52 * s, 0]);
          }
        }
      }
    }
    // Port centres on the two flanks of the head, in crankcase coordinates.
    const port = localX => [sin * 1.82 + localX * cos, shaftY + cos * 1.82 - localX * sin];
    const outlet = classic ? -s : s;
    return {s, z, span, centre, exhaust: port((hotV ? -1 : 1) * outlet * edge),
      inlet: port((hotV ? 1 : -1) * outlet * edge)};
  });

  // Two circular cast housings, a visible impeller and a tangential outlet.
  // Rotation is deliberately schematic. It does not predict turbine speed.
  function turbo(parent, x, y, z, yaw, scale) {
    const unit = new THREE.Group();
    unit.name = 'Turbocharger';
    parent.add(unit);
    unit.position.set(x, y, z);
    unit.rotation.y = yaw;
    unit.scale.setScalar(scale);
    disc(unit, bronze, [0, 0, -.37], .454, .34, forward);
    ring(unit, cast, [0, 0, -.42], .35, .12);
    disc(unit, black, [0, 0, -.14], .34, .25, forward);
    disc(unit, alloy, [0, 0, .04], .51, .19, forward);
    ring(unit, chrome, [0, 0, .13], .396, .166);
    disc(unit, rubber, [0, 0, .16], .29, .15, forward);
    ring(unit, cast, [0, 0, .295], .302, .056);
    ring(unit, chrome, [0, 0, .346], .298, .023);
    ring(unit, paint, [0, 0, .315], .352, .024);
    const fan = spin(unit, [0, 0, .248], 1.52);
    for (let i = 0; i < 10; i++) {
      const a = tau * i / 10;
      box(fan, alloy, [.157 * Math.sin(a), .157 * Math.cos(a), 0], [.039, .219, .067], [.13, .5, -a - .31]);
    }
    bolt(fan, [0, 0, .04], forward, .087);
    return [x, y + .418 * scale, z];
  }

  function exhaust(bank) {
    const {s, z, exhaust: [x, y]} = bank;
    const sign = classic ? -s : s;
    // Keep the overhanging charge pipes clear of the opened block.
    let separation = [sign * 3.44, -.42, 0];
    if (inline) separation = [sign * 4.52, -.42, 0];
    if (wide) separation = [sign * 4.16, -1.04, 0];
    if (boxer) separation = [sign * 2.62, -2.03, 0];
    if (hotV) separation = [sign * .29, 2.74, 0];
    const side = section('Exhaust', separation);
    const qty = turbos / banks.length;
    const outer = Math.abs(x) + (inline ? 1.01 : .91);
    const feeds = [];
    for (let i = 0; i < qty; i++) {
      const scale = hotV ? .91 : slug === 'turbocharged' ? 1.48 : wide ? 1.12 : 1.06;
      const tx = hotV ? s * .56 : sign * outer;
      const ty = hotV ? 1.02 : inline ? .49 : .21;
      const tz = front - .42 - i * length / qty;
      const yaw = hotV ? 0 : sign * (qty > 1 ? .83 : .38);
      const outlet = turbo(side, tx, ty, tz, yaw, scale);
      feeds.push([tx - Math.sin(yaw) * .36, ty - .24, tz - .4]);
      const endX = inline ? -1.17 : hotV ? s * 1.87 : s * .58;
      const endZ = tz - .44;
      const hose = [outlet, [tx + (hotV ? .27 : -.36) * s, ty + .54 * scale, tz]];
      if (inline || hotV) {
        const flangeY = hotV ? 1.29 : 1.75;
        hose.push([(tx + endX) / 2, flangeY + .51, endZ],
          [endX, flangeY + .35, endZ], [endX, flangeY - .03, endZ]);
        disc(side, alloy, [endX, flangeY + .036, endZ], .193, .129);
      } else {
        hose.push([(tx + endX) / 2, 2.04, endZ], [endX, 1.87, endZ]);
      }
      tube(side, slug === 'turbocharged' ? paint : satin, hose, .152);
      // A downward outlet carries the spent gases clear of the turbine.
      tube(side, bronze, [
        [tx, ty, tz - .39], [tx, ty - .76, tz - .7],
        [tx, -1.23, tz - 1.1], [tx, -1.3, -front - .15],
      ], .184);
    }
    for (const [i, station] of z.entries()) {
      const lane = i % 3;
      const start = [x, y, station];
      let path;
      if (boxer) {
        path = [start, [x, y - .41, station], [s * (2.22 + lane * .14), -2.13, station - .16],
          [s * 1.91, -2.19, -front + .26]];
      } else if (hotV) {
        path = [start, [.9 * s, .76, station], [.6 * s, .61, station + .04], feeds[0]];
      } else if (qty) {
        // The turbo groups run from front to back, while z ascends.
        const feed = feeds[qty - 1 - Math.floor(i * qty / z.length)];
        path = [start, [x + sign * .45, y - .04, station],
          [sign * (outer - .085 * lane), -.41 - .17 * lane, station], feed];
      } else {
        path = [start, [x + sign * .48, y - .07, station],
          [sign * (outer + .14 * lane), -.43, station - .19],
          [sign * (outer + .07 * lane), -1.06, station - .39],
          [sign * (outer - .24), -1.29, -front + .1]];
      }
      tube(side, headerMetal, path, .108);
      if (!boxer && !hotV) disc(side, alloy, [x + sign * .15, y, station], .143, .114, lateral);
    }
    if (!qty) {
      const ex = boxer ? s * 1.91 : sign * (outer - .24), ey = boxer ? -2.19 : -1.29;
      disc(side, headerMetal, [ex, ey, -front], .237, .64, forward);
      disc(side, black, [ex, ey, -front - .32], .187, .02, forward);
      ring(side, chrome, [ex, ey, -front - .32], .212, .025);
    }
  }
  banks.forEach(exhaust);

  // Air enters through open bells on the boxer and E30, or a charge pipe
  // and plenum. On the period six, each carburettor feeds a pair of ports.
  function bell(parent, position, radius, orientation) {
    const mouth = new THREE.Group();
    mouth.position.set(...position);
    mouth.rotation.z = orientation;
    parent.add(mouth);
    disc(mouth, alloy, [0, 0, 0], radius, .25);
    disc(mouth, rubber, [0, .125, 0], radius * .91, .013);
    ring(mouth, chrome, [0, .15, 0], radius * 1.01, .044, forward);
    box(mouth, gold, [0, .141, 0], [radius * 1.78, .023, .032]);
  }

  function induction(bank) {
    const {s, z, inlet: [x, y], span, centre} = bank;
    const separation = inline ? [classic ? 3.75 : -3.78, .69, 0]
      : hotV ? [s * 3.19, 2.19, 0] : [s * .28, 2.42, 0];
    const intake = section('Intake', separation);
    if (classic) {
      for (let i = 0; i < z.length; i += 2) {
        const az = (z[i] + z[i + 1]) / 2;
        for (const dz of [-.426, .426]) {
          tube(intake, cast, [[x, y, az + dz], [1.06, y, az + .75 * dz], [1.36, y, az]], .138);
        }
        disc(intake, satin, [1.59, y, az], .29, .63, lateral);
        disc(intake, chrome, [1.58, y + .24, az], .242, .54);
        disc(intake, cast, [1.58, y + .55, az], .112, .12);
        bell(intake, [1.89, y, az], .26, -pi / 2);
        disc(intake, bronze, [1.55, y - .14, az - .43], .17, .45);
      }
      disc(intake, gold, [1.78, y + .14, 0], .04, span - .48, forward);
      return;
    }
    if (boxer || slug === 'inline-four') {
      for (const station of z) {
        const endX = boxer ? s * 1.36 : -1.49, endY = boxer ? 1.03 : 1.41;
        tube(intake, boxer ? alloy : paint, [
          [x, y, station], [(x + endX) / 2, y + .33, station], [endX, endY, station],
        ], .204);
        bell(intake, [endX, endY, station], .262, boxer ? -s * .22 : 1);
        if (boxer) {
          box(intake, satin, [s * 1.595, .52, station], [.406, .111, .095]);
          ring(intake, chrome, [s * 1.77, .52, station], .087, .016);
        }
      }
      disc(intake, paint, [boxer ? s * 1.77 : -1.11, boxer ? .52 : 1.25, centre], .084, span, forward);
      return;
    }

    const cx = inline ? -1.21 : hotV ? s * 1.86 : s * .574;
    const cy = inline ? 1.38 : hotV ? .925 : blower ? 1.09 : 1.71;
    const fibre = slug === 'v10' || slug === 'v12';
    for (const station of z) {
      tube(intake, fibre ? alloy : cast, [
        [x, y, station], [x, y + .31, station],
        [(x + cx) / 2, cy - .195, station], [cx, cy, station],
      ], .147);
    }
    if (blower) return;
    const w = hotV ? .72 : .91;
    const top = cy + .352;
    box(intake, alloy, [cx, cy - .311, centre], [w - .026, .11, span - .26]);
    box(intake, fibre ? satin : paint, [cx, cy, centre], [w, .703, span - .23]);
    if (slug === 'v10' || slug === 'inline-six') {
      // Offset slashes wrap the twin plenums, with a single long rail on the six.
      for (const station of z) {
        box(intake, trim, [cx, top, station], [.62, .043, .25], [0, -.61 * s, 0]);
      }
      box(intake, paint, [cx + .412 * s, top - .015, centre], [.093, .08, span - .36]);
    } else if (wide) {
      box(intake, chrome, [cx, top, centre], [.7, .065, span - .43]);
      for (const station of z) box(intake, satin, [cx, top + .032, station], [.5, .048, .139]);
    } else {
      for (const i of [-1, 0, 1]) {
        box(intake, slug === 'v12' ? gold : alloy, [cx + i * .156, top, centre], [.055, .045, span - .53]);
      }
    }
    const tip = centre + span / 2;
    disc(intake, black, [cx, cy, tip + .07], .283, .433, forward);
    for (let i = 0; i < 4; i++) ring(intake, cast, [cx, cy, tip + .08 * i], .281, .024);
    disc(intake, rubber, [cx, cy, tip + .293], .253, .028, forward);
    ring(intake, chrome, [cx, cy, tip + .315], .267, .021);
    if (fibre) box(intake, gold, [cx, cy, tip + .326], [.48, .036, .042]);
  }
  banks.forEach(induction);

  if (blower) {
    const unit = section('Supercharger', [0, 2.7, 0]);
    box(unit, satin, [0, 1.132, 0], [1.65, .33, length]);
    for (const s of signs) {
      disc(unit, alloy, [s * .355, 1.504, -.055], .394, length, forward);
      disc(unit, black, [s * .355, 1.504, front], .314, .106, forward);
      for (let i = 0; i < 10; i++) ring(unit, cast, [s * .355, 1.504, i * .304 - 1.39], .393, .034);
    }
    box(unit, paint, [0, 1.934, 0], [1.036, .16, length - .08]);
    box(unit, chrome, [0, 2.014, 0], [.184, .033, length - .24]);
    pulley(unit, 0, 1.496, .304);
    // The belt is removed before separating the upper and lower assemblies.
    const strap = section('Blower belt', [0, 0, 0]);
    for (const s of signs) {
      box(strap, rubber, [s * .401, .354, pulleyZ + .088], [.048, 2.39, .09], [0, 0, s * .082]);
    }
  }

  return finish();
}

// Bake fixed details into a handful of indexed meshes per moving part. All
// fittings within one finish share a material, with vertex colours for the trim.
function tooling(THREE, root) {
  const travelling = [], spinning = [];
  const point = (x, y, z) => new THREE.Vector3(x, y, z);
  function section(name, delta) {
    const part = new THREE.Group();
    part.name = name;
    root.add(part);
    travelling.push({part, delta: point(...delta)});
    return part;
  }
  function spin(parent, position, ratio) {
    const rotor = new THREE.Group();
    rotor.position.set(...position);
    parent.add(rotor);
    spinning.push({rotor, ratio});
    return rotor;
  }

  const plain = new THREE.BoxGeometry();
  const rounded = new THREE.BoxGeometry(1, 1, 1, 3, 3, 3);
  // Chamfer every edge of the major castings and round the corner normals.
  const coords = rounded.attributes.position, normals = rounded.attributes.normal;
  const position = point(), normal = point(), scale = point();
  for (let i = 0; i < coords.count; i++) {
    position.fromBufferAttribute(coords, i);
    normal.copy(position);
    for (const axis of ['x', 'y', 'z']) {
      if (Math.abs(position[axis]) < .4) normal[axis] = 0;
      position[axis] = Math.sign(position[axis]) * .414;
    }
    normal.normalize();
    position.addScaledVector(normal, .086);
    coords.setXYZ(i, ...position);
    normals.setXYZ(i, ...normal);
  }
  const cylinder = new THREE.CylinderGeometry(1, 1, 1, 24);
  const hex = new THREE.CylinderGeometry(1, 1, 1, 6);
  const rings = new Map();
  const colours = new Map(), batches = new Map();
  const model = new THREE.Matrix4(), direction = new THREE.Matrix3();
  const angles = new THREE.Euler(), orientation = new THREE.Quaternion();
  const surface = (metalness, roughness) => new THREE.MeshStandardMaterial({vertexColors: true, metalness, roughness});
  const milled = surface(.83, .26), painted = surface(.41, .31), matte = surface(.48, .55);
  function add(parent, geometry, shade, pos, size, rotation) {
    const material = typeof shade === 'string' ? painted : shade <= 0x686f78 ? matte : milled;
    const key = parent.id + '/' + material.id;
    if (!batches.has(key)) batches.set(key, {parent, material, xyz: [], n: [], rgb: [], triangles: []});
    const {xyz, n, rgb, triangles} = batches.get(key);
    if (!colours.has(shade)) colours.set(shade, new THREE.Color(shade));
    const colour = colours.get(shade);
    orientation.setFromEuler(angles.set(...rotation));
    model.compose(position.set(...pos), orientation, scale.set(...size));
    direction.getNormalMatrix(model);
    const base = xyz.length / 3;
    const attrs = geometry.attributes;
    for (let i = 0; i < attrs.position.count; i++) {
      position.fromBufferAttribute(attrs.position, i).applyMatrix4(model);
      normal.fromBufferAttribute(attrs.normal, i).applyNormalMatrix(direction);
      xyz.push(position.x, position.y, position.z);
      n.push(normal.x, normal.y, normal.z);
      rgb.push(colour.r, colour.g, colour.b);
    }
    for (const index of geometry.index.array) triangles.push(index + base);
  }

  const zero = [0, 0, 0], one = [1, 1, 1];
  function box(parent, colour, pos, size, rot = zero) {
    add(parent, Math.min(...size) > .11 ? rounded : plain, colour, pos, size, rot);
  }
  function disc(parent, colour, pos, radius, depth, rot = zero) {
    add(parent, cylinder, colour, pos, [radius, depth, radius], rot);
  }
  function bolt(parent, pos, rot = zero, r = .044) {
    add(parent, hex, 0xe6e8eb, pos, [r, .057, r], rot);
  }
  function ring(parent, colour, pos, radius, thickness, rot = zero) {
    const ratio = thickness / radius;
    if (!rings.has(ratio)) rings.set(ratio, new THREE.TorusGeometry(1, ratio, 6, 24));
    add(parent, rings.get(ratio), colour, pos, [radius, radius, radius], rot);
  }
  function tube(parent, colour, points, radius) {
    const curve = new THREE.CatmullRomCurve3(points.map(p => point(...p)));
    const geometry = new THREE.TubeGeometry(curve, 4 * points.length, radius, 8);
    add(parent, geometry, colour, zero, one, zero);
  }
  function update(turns, spread) {
    for (const {rotor, ratio} of spinning) rotor.rotation.z = turns * Math.PI * 2 * ratio;
    for (const {part, origin, delta} of travelling) {
      part.position.copy(origin).addScaledVector(delta, spread);
      if (part.name === 'Blower belt') part.visible = spread < .01;
    }
  }
  function dispose() {
    root.traverse(child => { if (child.isMesh) child.geometry.dispose(); });
    for (const mat of [milled, painted, matte]) mat.dispose();
  }
  function finish() {
    for (const {parent, material, xyz, n, rgb, triangles} of batches.values()) {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(xyz, 3));
      geometry.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3));
      geometry.setAttribute('color', new THREE.Float32BufferAttribute(rgb, 3));
      geometry.setIndex(triangles);
      parent.add(new THREE.Mesh(geometry, material));
    }
    batches.clear();
    for (const entry of travelling) entry.origin = entry.part.position.clone();
    return {group: root, update, dispose};
  }
  return {section, spin, box, tube, disc, ring, bolt, finish};
}
