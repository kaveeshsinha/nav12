// Illustrative geometry. Angles place the rows relative to the vertical,
// looking down the crankshaft. The induction guides use their featured car.
const designs = {
  // layout, included angle, turbos, instrument light, enamel
  'na-v12':            ['v12', 65, 0, '#ff484a', '#8d171c'],
  'twin-turbo-v12':    ['v12', 60, 2, '#58e7c2', '#006456'],
  v12:                 ['v12', 60, 0, '#ffcc70', '#a87329'],
  v10:                 ['v10', 90, 0, '#c3fa4e', '#79a822'],
  v8:                  ['v8', 90, 2, '#ff8b39', '#d05308'],
  v6:                  ['v6', 120, 2, '#ff5e81', '#ad1839'],
  'flat-six':          ['flat-six', 180, 0, '#7bc6ff', '#1767b2'],
  'inline-six':        ['inline-six', 0, 2, '#7596ff', '#2647b2'],
  'inline-four':       ['inline-four', 0, 0, '#ff6851', '#b62815'],
  w12:                 ['w12', 72, 2, '#f0d6ad', '#89704f'],
  w16:                 ['w16', 90, 4, '#45dcff', '#007da8'],
  'naturally-aspirated': ['inline-six', 0, 0, '#95e7ae', '#155437'],
  turbocharged:        ['inline-four', 0, 1, '#ffe253', '#d09a04'],
  supercharged:        ['v8', 90, 0, '#c1a0ff', '#69479e'],
};
export const guideSlugs = Object.keys(designs);

export function guideSpec(slug) {
  const [layout, angle, turbos, accent, alloy] = designs[slug];
  const boost = turbos ? 'turbocharged' : slug === 'supercharged' ? slug : 'naturally-aspirated';
  const count = {'inline-six': 6, 'inline-four': 4, 'flat-six': 6}[layout] || Number(layout.slice(1));
  const inline = layout.startsWith('inline');
  const compact = layout.startsWith('w');
  const pins = inline ? count : count / 2;
  const centres = Array.from({length: pins}, (_, i) => (i - (pins - 1) / 2) * .852);
  const rows = [];
  if (inline) rows.push({angle: 0, z: centres});
  else {
    const offset = layout === 'flat-six' ? .213 : .082;
    for (const side of [-1, 1]) {
      const z = centres.map(c => c + side * offset);
      const axis = side * angle / 2;
      if (compact) {
        // The two staggered rows under each W cylinder head are 15° apart.
        rows.push({angle: axis - 7.5, z: z.filter((_, i) => i % 2 === 0)});
        rows.push({angle: axis + 7.5, z: z.filter((_, i) => i % 2 === 1)});
      } else rows.push({angle: axis, z});
    }
  }
  return {slug, layout, count, angle, turbos, boost, accent, alloy, rows};
}
