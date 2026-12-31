// A straight test strip seen through the windscreen. Project markings from their
// distance down the strip, so they move at the same speed in live view and replay.
(() => {
  const skies = {
    ferrari: ['#252846', '#865162', '#ff9a69', '#ffe0af'],
    bugatti: ['#060f21', '#103666', '#3663a0', '#9abbdb'],
    porsche: ['#1c3143', '#526878', '#f2a250', '#fff0cf']
  };
  function vista(brand) {
    const backdrop = document.createElement('canvas');
    backdrop.width = 1440;
    backdrop.height = 315;
    const c = backdrop.getContext('2d');
    const colors = skies[brand];
    const sky = c.createLinearGradient(0, 0, 0, 114);
    [0, .5, .85, 1].forEach((stop, i) => sky.addColorStop(stop, colors[i]));
    c.fillStyle = sky;
    c.fillRect(0, 0, 1440, 116);
    const sun = brand === 'porsche' ? 853 : 549;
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

    let seed = 61;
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

  window.makeRoad = (canvas, brand) => {
    const c = canvas.getContext('2d');
    if (!c) return () => {};
    const base = vista(brand);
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
