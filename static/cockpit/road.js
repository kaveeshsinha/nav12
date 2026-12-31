// A straight test strip seen through the windscreen. Project markings from their
// distance down the strip, so they move at the same speed in live view and replay.
(() => {
  // Landscape, sun position, zenith, mid-sky, horizon and light. The stationary
  // scenery is rendered once per cockpit. Only the road furniture moves.
  const skies = {
    'ferrari-812-superfast':        ['ridge', 549, '#252846','#865162','#ff9a69','#ffe0af'],
    'ferrari-296-gtb':              ['city',  586, '#240f30','#85374d','#fa6452','#ffda85'],
    'lamborghini-revuelto':         ['city',  902, '#16152a','#784134','#fc8832','#fff6c4'],
    'lamborghini-huracan-sto':      ['track', 564, '#195185','#418bbf','#addbea','#fffbe8'],
    'bugatti-chiron':               ['ridge', 549, '#060f21','#103666','#3663a0','#9abbdb'],
    'bugatti-veyron-16-4':          ['city',  517, '#050e20','#173366','#99699b','#fdc9a4'],
    'porsche-911-gt3':              ['ridge', 853, '#1c3143','#526878','#f2a250','#fff0cf'],
    'porsche-911-turbo-s':          ['pines', 562, '#102331','#3a737c','#92bbb6','#f9fde5'],
    'mclaren-750s':                 ['track', 876, '#302542','#8b4c48','#ff9345','#ffedbb'],
    'mclaren-f1':                   ['track', 515, '#273141','#6c7b88','#d1c4b6','#fffad0'],
    'mercedes-amg-gt-63':           ['city',  581, '#041026','#153761','#34719a','#8cd8ff'],
    'mercedes-sl-65-amg':           ['ridge', 898, '#27435f','#88899c','#ecb1a5','#ffeddb'],
    'bmw-m4-competition':           ['city',  838, '#110b27','#322157','#9b5794','#ffb7b9'],
    'bmw-m3-e30':                   ['pines', 514, '#202b48','#6c474d','#e58345','#ffca80'],
    'audi-r8-performance':          ['track', 550, '#1e131e','#662941','#e73b52','#ffb786'],
    'audi-rs6-avant':               ['pines', 911, '#11192f','#404460','#af6e7e','#f5c9bc'],
    'aston-martin-db12':            ['pines', 542, '#193645','#466974','#74b5a6','#fff1c4'],
    'aston-martin-vanquish':        ['ridge', 505, '#290f29','#772745','#d94751','#ffb687'],
    'bentley-continental-gt-speed': ['ridge', 878, '#13282e','#366265','#de9c69','#ffdfb0'],
    'bentley-flying-spur-speed':    ['city',  889, '#221d2e','#68524a','#e3a454','#ffefb3'],
    'lotus-emira-v6-se':            ['track', 866, '#16404f','#3e858b','#ffdb77','#fffce6'],
    'lotus-emira-turbo-se':         ['track', 530, '#100b2a','#392a68','#bf80c1','#fee5ff'],
    'jaguar-f-type-r':              ['ridge', 595, '#242036','#753a3f','#e37645','#ffd588'],
    'jaguar-e-type':                ['pines', 851, '#324552','#899c8c','#dec996','#fff4cf']
  };

  function horizon(c, terrain, random, light) {
    const line = (x,y,u,v) => {
      c.beginPath();
      c.moveTo(x,y);
      c.lineTo(u,v);
      c.stroke();
    };
    if (terrain === 'city') {
      // Two receding rows of towers, with shorter silhouettes at the vanishing point.
      for (const layer of [0,1]) {
        for (let x = -20; x < 1440;) {
          const w = 8 + Math.floor(random()*26);
          const y = 110 - (6 + random()**2 * 100) * Math.min(1, Math.abs(720-x) / 420) + layer*12;
          c.fillStyle = layer ? '#101621' : '#242735e0';
          c.fillRect(x, y, w, 115-y);
          c.fillRect(x+w*.17, y-4, w*.54, 5);
          if (y < 70 && random() < .25) {
            c.fillRect(x+w/2, y-19, 1, 16);
            c.fillStyle='#ff725a';
            c.fillRect(x+w/2, y-19, 1.5, 1.5);
          }
          for (let row = y+3; row < 112; row += 4) {
            c.fillStyle = random() > .4 ? light + '75' : '#e1f6ffa3';
            for (let col = x+2; col < x+w-2; col += 4) {
              if (random() < .34) c.fillRect(col,row,2,1.2);
            }
          }
          x += w + random()*2;
        }
      }
    } else if (terrain === 'pines') {
      for (let layer=0; layer<3; layer++) {
        c.fillStyle=['#20313dc0','#18242e','#11191f'][layer];
        for (let x=0; x<1440; x+=3+random()*8) {
          const scale=Math.abs(x-720)/720;
          const height=(1+random()*.52) * (8+scale*(62-18*layer)+4*Math.sin(x/58));
          c.beginPath();
          for (let i=0; i<3; i++) {
            const y=114-height*(1-.24*i), w=height*(.087+.024*i);
            c.moveTo(x,y);
            c.lineTo(x-w,y+height*.56);
            c.lineTo(x+w,y+height*.56);
          }
          c.fill();
        }
      }
    } else if (terrain === 'track') {
      for (const side of [-1,1]) {
        c.save();
        c.translate(720,114);
        c.transform(side,-.13,0,1,0,0);
        c.fillStyle='#182332';
        c.fillRect(155,-4,580,118);
        c.fillStyle='#8696a7';
        c.fillRect(155,-6,580,2);
        c.fillStyle=light;
        c.fillRect(155,-2,580,1.3);
        c.strokeStyle='#e1edff45';
        for (let x=161; x<730; x*=1.056) line(x,1,x,x*.125);
        c.strokeStyle='#d0e0ef33';
        for (let i=1;i<6;i++) line(155,3*i,730,14*i);
        c.restore();
      }
    }
  }
  function vista(slug) {
    const backdrop = document.createElement('canvas');
    backdrop.width = 1440;
    backdrop.height = 315;
    const c = backdrop.getContext('2d');
    const [terrain, sun, ...colors] = skies[slug];
    const sky = c.createLinearGradient(0, 0, 0, 114);
    [0, .5, .85, 1].forEach((stop, i) => sky.addColorStop(stop, colors[i]));
    c.fillStyle = sky;
    c.fillRect(0, 0, 1440, 116);
    const glow = c.createRadialGradient(sun, 98, 1, sun, 98, 255);
    glow.addColorStop(0, colors[3]);
    glow.addColorStop(.19, colors[2] + 'b3');
    glow.addColorStop(1, colors[2] + '00');
    c.fillStyle = glow;
    c.fillRect(0, 0, 1440, 116);
    c.fillStyle = colors[3];
    c.beginPath();
    c.arc(sun, 95, 10, 0, Math.PI * 2);
    c.fill();

    let seed = terrain === 'ridge' ? 61 : sun;
    const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    for (let i = 0; i < 95; i++) {
      c.fillStyle = i % 2 ? '#ffcda018' : '#201c3814';
      c.beginPath();
      c.ellipse(random() * 1440, 14 + random() * 78, random() * 153, .6 + random() * 1.8, -.024, 0, 2 * Math.PI);
      c.fill();
    }
    ['#33335070', '#282639aa', '#1a202ffa', '#10151f'].forEach((color, i) => {
      c.fillStyle = color;
      c.beginPath();
      c.moveTo(0, 117);
      let noise = 0;
      for (let x = 0; x <= 1440; x += 2) {
        const side = Math.abs(x - 720) / 720;
        const u = x + i * 769;
        noise = noise * .89 + (random() - .5) * (i === 3 ? 4 : 1.95);
        const peaks = Math.sin(u * .013) * 19 + 11 * Math.cos(u / 39) + Math.sin(.081 * u) * 4;
        c.lineTo(x, 106 + i * 3 - (55 - i * 10 + peaks) * side + noise);
      }
      c.lineTo(1440, 117);
      c.fill();
    });
    horizon(c,terrain,random,colors[3]);
    const asphalt = c.createLinearGradient(0, 112, 0, 273);
    asphalt.addColorStop(0, '#635c65');
    asphalt.addColorStop(.18, '#302f3b');
    asphalt.addColorStop(.5, '#20232e');
    asphalt.addColorStop(1, '#101319');
    c.fillStyle = asphalt;
    c.fillRect(0, 114, 1440, 201);
    for (let i = 0; i < 370; i++) {
      c.fillStyle = i % 7 ? '#ffe0be05' : '#1615240f';
      c.fillRect(random()*1440,114+random()*130, 200*random(), 1.3);
    }
    for (let i=0; i<210; i++) {
      c.fillStyle = i % 3 ? '#ffce92ae' : '#fff9efb3';
      c.fillRect(360 + random()*720,110+random()*4,1+random()*3,1);
    }
    return backdrop;
  }

  window.makeRoad = (canvas, slug) => {
    const c = canvas.getContext('2d');
    if (!c) return () => {};
    const base = vista(slug);
    let previous = -1;
    const path = (points, color, width) => {
      c.beginPath();
      points.forEach(([x,y]) => c.lineTo(x,y));
      c.strokeStyle = color;
      c.lineWidth = width;
      c.stroke();
    };
    return distance => {
      if (previous === distance) return;
      previous = distance;
      c.drawImage(base, 0, 0);
      for (const side of [-1, 1]) {
        for (const [angle, color, width] of [[5.7,'#e9dcc0',4],[6.3,'#171a26',9],[7.3,'#c2b8b4',3],[13,'#171820',34],[32,'#292b30',13]]) {
          path([[720,114],[720+side*angle*160,274]],color,width);
        }
        for (let i = 19; i >= 0; i--) {
          const z = i * 14 + 14 - distance % 14;
          const k = 650 / Math.max(.2,z), far = 650 / (z+4.6);
          const x = n => 720 + n * side;
          const stripe = (u,v) => [x(2.43*u+v*u),114+u];
          c.fillStyle='#f9f5dfde';
          c.beginPath();
          for (const [a,b] of [[k,0],[far,0],[far,.11],[k,.11]]) c.lineTo(...stripe(a,b));
          c.fill();
          if (k > 115) continue;
          c.fillStyle = '#d5d8de';
          c.fillRect(x(8*k),114+.39*k,Math.max(1,k*.077),k*.42);
          c.fillStyle = '#ff9b53';
          c.fillRect(x(8*k),114+.4*k,Math.max(1,k*.08),Math.max(k*.08,1));
        }
        for(let i=10;i>=0;i--) {
          const q = 650/(i*42+42-distance%42);
          if(q>90) continue;
          const x = 720+side*q*9.7;
          const y = 114-q*3.15;
          path([[x,114+q*.8],[x,y+.4*q],[x-side*.9*q,y]],'#161927',Math.max(.65,.087*q));
          c.fillStyle = '#ffefcf';
          c.shadowBlur = 12;
          c.shadowColor = '#ffe3b9';
          c.fillRect(x-side*.94*q-.19*q,y-.075*q,.42*q,.15*q);
          c.shadowBlur = 0;
        }
      }
    };
  };
})();
