// A small perspective renderer. The model uses an axial profile, sixteen curved
// vanes and a stitched skirt. All coordinates are artwork, never match data.
const tau = Math.PI * 2;
const rad = Math.PI / 180;
const { cos, sin } = Math;

function drawShuttle(ctx, angle, detailed) {
  const size = ctx.canvas.width;
  const yaw = angle * rad;
  const tilt = detailed ? -.34 + .85 * sin(yaw) : .18;
  const roll = detailed ? .78 + .24 * sin(yaw * 2) : .63;
  const scale = size / 127;
  const faces = [];

  // Project cylindrical model coordinates into camera space, then the canvas.
  function vertex(height, radius, azimuth) {
    const a = azimuth + yaw;
    const x = radius * cos(a);
    const z = radius * sin(a);
    const y = height * cos(tilt) - z * sin(tilt);
    const depth = height * sin(tilt) + z * cos(tilt);
    const k = scale * 430 / (430 - depth);
    return [
      size / 2 + k * (x * cos(roll) - y * sin(roll)),
      size / 2 + k * (x * sin(roll) + y * cos(roll)),
      depth
    ];
  }
  function surface(points, colour, stroke = 0, bias = 0) {
    const depth = points.reduce((n, p) => n + p[2], 0) / points.length;
    faces.push({points, colour, stroke, depth:depth + bias});
  }
  function shade(a, base, gain) {
    const light = base + gain * (1 + cos(a + yaw - 2.4)) * .5;
    return 'rgb(' + Math.round(light * .96) + ',' + Math.round(light) + ',' + Math.round(light * .88) + ')';
  }
  function band(y1, r1, y2, r2, colour) {
    const count = detailed ? 56 : 24;
    for (let i = 0; i < count; ++i) {
      const a = tau * i / count, b = tau * (i + 1) / count;
      surface([vertex(y1,r1,a),vertex(y1,r1,b),vertex(y2,r2,b),vertex(y2,r2,a)], colour(a));
    }
  }

  for (let i = 0; i < 16; ++i) {
    const a = tau * i / 16;
    const shaft = t => vertex(24 - t * 70, 10 + t * 21, a + t * .17);
    const edge = (t, side) => {
      const progress = (t - .36) / .64;
      const w = Math.pow(Math.max(0, sin(progress * Math.PI)), .32);
      return vertex(24 - t * 70, 10 + t * 21 + w * side * 1.55, a + t * .17 + side * w * .26);
    };
    const segments = detailed ? 24 : 8;
    for (let j = 0; j < segments; ++j) {
      const t = .36 + .64 * j / segments, next = .36 + .64 * (j + 1) / segments;
      for (const side of [-1, 1]) {
        const rib = j % 3 === 0 ? 7 : 0;
        surface([shaft(t), edge(t,side), edge(next,side), shaft(next)],
          shade(a + side * .38, 104 + rib + 45 * t, 97));
        if (detailed) surface([shaft(t),edge(Math.min(1,t + .065),side)], 'rgba(48,77,60,.36)', .12, .6);
      }
      surface([shaft(t),shaft(next)], '#fbffeb', .4, .7);
    }
    for (let j = 0; j < 6; ++j) {
      surface([shaft(.06*j),shaft(.06*(j+1))], shade(a,124,128),1.24);
    }
  }
  for (const h of [1, 9]) {
    const r = 10 + (24 - h) * .3;
    band(h,r+.9,h+1.6,r+.42,a=>shade(a,96,145));
  }
  band(23,12.5,25,13,a=>shade(a,126,125));
  band(25,13,30,13,a=>shade(a,26,47));
  band(26,13.1,27.3,13.1,()=>'#dbf268');
  band(30,13,36,13,a=>shade(a,99,153));
  for (let j = 0; j < 12; j++) {
    const a = j * Math.PI / 24, b = (j+1) * Math.PI / 24;
    band(36+13*sin(a),13*cos(a),36+13*sin(b),13*cos(b),az=>shade(az,94,151*cos(a)));
  }

  ctx.clearRect(0,0,size,size);
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  // Painter order also keeps the back of the feather skirt visible when tilted.
  for (const {points, colour, stroke} of faces.sort((a,b)=>a.depth-b.depth)) {
    ctx.beginPath();
    ctx.moveTo(points[0][0],points[0][1]);
    for (const p of points.slice(1)) ctx.lineTo(p[0],p[1]);
    if (!stroke) {
      ctx.closePath();
      ctx.fillStyle = colour;
      ctx.fill();
    }
    ctx.lineWidth = stroke ? stroke * scale : .85;
    ctx.strokeStyle = colour;
    ctx.stroke();
  }
}

export function setupShuttle(stage) {
  const canvas = stage.querySelector('.bird');
  const ctx = canvas.getContext('2d');
  const slider = stage.querySelector('#angle');
  const controls = stage.querySelector('.modes');
  const orbit = stage.querySelector('.orbit');
  const note = stage.querySelector('#plate-note');
  const views = {
    image:'Badminton · Generated image',
    pose:'Badminton · Illustrated pose',
    shuttle:'3D study · Illustrative model'
  };
  let frame = 0;
  function paint() {
    frame = 0;
    if (!ctx) return;
    const enlarged = stage.dataset.view === 'shuttle';
    const size = enlarged ? 1100 : 240;
    if (canvas.width !== size) canvas.width = canvas.height = size;
    drawShuttle(ctx, enlarged ? slider.valueAsNumber : 0, enlarged);
  }
  function rotate() {
    slider.setAttribute('aria-valuetext',slider.value + ' degrees');
    if (!frame) frame = requestAnimationFrame(paint);
  }
  slider.addEventListener('input', rotate);
  let drag;
  canvas.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    canvas.setPointerCapture(event.pointerId);
    drag = {x:event.clientX, angle:slider.valueAsNumber};
  });
  canvas.addEventListener('pointermove', event => {
    if (!drag || !canvas.hasPointerCapture(event.pointerId)) return;
    const angle = drag.angle + 360 * (event.clientX - drag.x) / canvas.clientWidth;
    slider.value = String(((angle + 180) % 360 + 360) % 360 - 180);
    rotate();
  });
  canvas.addEventListener('lostpointercapture', () => { drag = null; });
  for (const button of controls.querySelectorAll('button')) {
    const view = button.dataset.viewChoice;
    if (view === 'shuttle' && !ctx) button.hidden = true;
    button.addEventListener('click', () => {
      stage.dataset.view = view;
      orbit.hidden = view !== 'shuttle';
      if (view === 'shuttle' && document.activeElement === button && button.matches(':focus-visible')) {
        slider.focus({preventScroll:true});
      }
      note.textContent = views[view];
      for (const item of controls.querySelectorAll('button')) {
        item.setAttribute('aria-pressed',String(item === button));
      }
      if (!frame) frame = requestAnimationFrame(paint);
    });
  }
  controls.hidden = false;
  paint();
}
