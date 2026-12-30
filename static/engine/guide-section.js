// The viewBox uses the crank centre (280, 474) and a 158-unit piston stroke.
// Zero turns is top dead centre just before intake. One cycle takes two turns.
export function createSection(svg) {
  const part = name => svg.querySelector(`[data-${name}]`);
  const crank = part('crank'), rod = part('rod'), piston = part('piston');
  const pistonLine = part('piston-leader'), pistonDot = part('piston-dot');
  const rodLine = part('rod-leader'), rodDot = part('rod-dot');
  const charge = part('charge'), flame = part('flame'), spark = part('spark');
  const gradient = svg.querySelector('#vs-charge');
  const colours = ['#41baff', '#ffc24e', '#ff5827', '#d6dbe4'];

  function valve(name) {
    const head = part(name), spring = part(`${name}-spring`), flow = part(`${name}-flow`);
    let closed = false;
    return fraction => {
      if (closed && !fraction) return;
      closed = !fraction;
      // The spring shortens from the retainer down to its fixed seat.
      const lift = 18 * Math.sin(Math.PI * fraction);
      head.setAttribute('y', lift);
      spring.setAttribute('transform', `translate(0 41) scale(1 ${1 - lift / 26}) translate(0 -41)`);
      flow.setAttribute('opacity', Math.min(1, lift / 10));
      flow.setAttribute('stroke-dashoffset', -144 * fraction);
    };
  }
  const inlet = valve('inlet'), outlet = valve('outlet');

  function update(turns) {
    const cycle = (turns % 2 + 2) % 2;
    const stroke = Math.floor(cycle * 2);
    const progress = cycle * 2 - stroke;
    const angle = cycle * 2 * Math.PI;
    const dx = 79 * Math.sin(angle);
    const dy = Math.sqrt(230 ** 2 - dx ** 2);
    const pinY = 474 - 79 * Math.cos(angle) - dy;
    crank.setAttribute('transform', `translate(280 474) rotate(${cycle * 360})`);
    rod.setAttribute('transform', `translate(280 ${pinY}) rotate(${-Math.atan2(dx, dy) * 180 / Math.PI})`);
    piston.setAttribute('transform', `translate(280 ${pinY})`);

    // Keep leader lines attached as the piston slides and the rod pivots.
    const rodX = 280 + .3 * dx, rodY = pinY + .3 * dy;
    pistonLine.setAttribute('d', `M89 213H120L148 ${pinY}H209`);
    pistonDot.setAttribute('cy', pinY);
    rodLine.setAttribute('d', `M502 321H426L397 ${rodY}H${rodX}`);
    rodDot.setAttribute('cx', rodX);
    rodDot.setAttribute('cy', rodY);

    inlet(stroke === 0 ? progress : 0);
    outlet(stroke === 3 ? progress : 0);
    gradient.setAttribute('color', colours[stroke]);
    charge.setAttribute('height', pinY - 45 - 94);
    charge.setAttribute('opacity', [.7, .55 + .4 * progress, 1 - .36 * progress, .55][stroke]);
    const burn = stroke === 2 ? Math.max(0, 1 - progress * 1.75) : 0;
    spark.setAttribute('opacity', Math.max(0, burn * 5 - 4));
    flame.setAttribute('opacity', burn);
    flame.setAttribute('ry', 36 + (1 - burn) * 126);
  }
  return {update};
}
