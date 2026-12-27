// Things drawn by hand with code: strokes, small drawings, ground marks, weather. Every function gets the 2D context first and depends only on its numbers.
export const TAU = Math.PI * 2;
export const rnd = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };      // always the same "random" for the same n
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ease = x => { x = clamp(x); return x * x * (3 - 2 * x); }, mix = (a, b, p) => a + (b - a) * p, mod = (x, m) => ((x % m) + m) % m;
export const spring = x => { if (x <= 0) return 0; if (x >= 1) return 1; const c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2; };      // goes past 1 and comes back
export const curve = (points, t) => { // [[t, value], ...], straight or eased
  if (!Array.isArray(points)) return points; if (t <= points[0][0]) return points[0][1]; for (let i = 1; i < points.length; i++) if (t < points[i][0]) return mix(points[i - 1][1], points[i][1], ease((t - points[i - 1][0]) / (points[i][0] - points[i - 1][0]))); return points[points.length - 1][1]; };
export function along(path, u) { // a smooth way through the points, u from 0 to 1 -> [x, y, slope]
  const n = path.length - 1, f = clamp(u) * n, i = Math.min(n - 1, Math.floor(f)), e = f - i, p = k => path[clamp(k, 0, n)], c = j => { const [a, b, d, h] = [p(i - 1)[j], p(i)[j], p(i + 1)[j], p(i + 2)[j]]; return [.5 * (2 * b + (d - a) * e + (2 * a - 5 * b + 4 * d - h) * e * e + (3 * b - a - 3 * d + h) * e ** 3), .5 * (d - a + 2 * (2 * a - 5 * b + 4 * d - h) * e + 3 * (3 * b - a - 3 * d + h) * e * e)]; };
  const [x, dx] = c(0), [y, dy] = c(1); return [x, y, Math.atan2(dy, dx)]; }

export function stroke(g, p, color, w, closed) {
  g.beginPath(); g.moveTo(...p[0]); for (let i = 1; i < p.length - 1; i++) g.quadraticCurveTo(p[i][0], p[i][1], (p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2);
  g.lineTo(...p[p.length - 1]); if (closed) g.closePath(); g.strokeStyle = color; g.lineWidth = w; g.lineCap = g.lineJoin = 'round'; g.stroke(); }
export const dot = (g, x, y, r, fill, line, w = 4.2) => { g.beginPath(); g.arc(x, y, r, 0, TAU); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = w; g.stroke(); } };

// ------------------------------------------------------------ small drawings, about r px in size, centred on x, y
export const SHAPES = {
  heart(g, x, y, r, a, fill = '#ffc3d8', line = '#ea85ab') { g.save(); g.translate(x, y); g.scale(r, r); g.beginPath(); g.moveTo(0, .9); g.bezierCurveTo(-1.5, -.1, -.95, -1.15, 0, -.42); g.bezierCurveTo(.95, -1.15, 1.5, -.1, 0, .9); g.fillStyle = fill; g.fill(); g.lineWidth = .2; g.lineJoin = 'round'; g.strokeStyle = line; g.stroke(); g.restore(); },
  sparkle(g, x, y, r, a, fill = '#ffd98a') { g.fillStyle = fill; g.beginPath(); for (let i = 0; i < 8; i++) { const b = i * Math.PI / 4, q = i % 2 ? r * .3 : r; g.lineTo(x + Math.sin(b) * q, y - Math.cos(b) * q); } g.closePath(); g.fill(); },
  petal(g, x, y, r, a, fill = '#ffc4da', line = '#e986ab') { g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); g.moveTo(0, r); g.bezierCurveTo(-r, .2 * r, -.7 * r, -r, 0, -.62 * r); g.bezierCurveTo(.7 * r, -r, r, .2 * r, 0, r); g.fillStyle = fill; g.fill(); g.lineWidth = 2.4; g.strokeStyle = line; g.stroke(); g.restore(); },
  leaf(g, x, y, r, a, fill = '#f3b46a', line = '#c9813c') { g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); g.moveTo(0, r * 1.2); g.quadraticCurveTo(-r, .1 * r, 0, -r * 1.2); g.quadraticCurveTo(r, .1 * r, 0, r * 1.2); g.fillStyle = fill; g.fill(); g.lineWidth = 2.6; g.strokeStyle = line; g.stroke(); g.beginPath(); g.moveTo(0, r * 1.5); g.lineTo(0, -r * .7); g.stroke(); g.restore(); },
  star(g, x, y, r, a, fill = '#ffe39b', line = '#e2b04d') { g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); for (let i = 0; i < 10; i++) { const b = i * Math.PI / 5, q = i % 2 ? r * .46 : r; g.lineTo(Math.sin(b) * q, -Math.cos(b) * q); } g.closePath(); g.fillStyle = fill; g.fill(); g.lineWidth = 2.6; g.lineJoin = 'round'; g.strokeStyle = line; g.stroke(); g.restore(); },
  bubble(g, x, y, r, a, fill = 'rgba(255,255,255,.35)', line = '#8fb8e6') { dot(g, x, y, r, fill, line, 3); g.beginPath(); g.arc(x, y, r * .62, -2.6, -1.7); g.strokeStyle = '#fff'; g.lineWidth = 3; g.stroke(); },
  confetti(g, x, y, r, a, fill = '#a893e2') { g.save(); g.translate(x, y); g.rotate(a); g.scale(1, Math.cos(a * 2.3)); g.fillStyle = fill; g.fillRect(-r * .5, -r * .8, r, r * 1.6); g.restore(); },
  drop(g, x, y, r, a, fill = '#bfe0fb', line = '#6f9ad0') { g.save(); g.translate(x, y); g.rotate(a * .2); g.beginPath(); g.moveTo(0, -r * 1.3); g.bezierCurveTo(r * .4, -r * .3, r * .9, r * .1, 0, r); g.bezierCurveTo(-r * .9, r * .1, -r * .4, -r * .3, 0, -r * 1.3); g.fillStyle = fill; g.fill(); g.lineWidth = 2.6; g.strokeStyle = line; g.stroke(); g.restore(); },
  spark(g, x, y, r, a, fill = '#ffffff') { stroke(g, [[x - Math.cos(a) * r, y - Math.sin(a) * r], [x + Math.cos(a) * r, y + Math.sin(a) * r]], fill, Math.max(2, r * .22)); },
  puff(g, x, y, r, a, fill = '#fff', line = 'rgba(96,92,110,.62)') { dot(g, x, y, r, fill, line, 3.6); },
  note(g, x, y, r, a, fill = '#f08fb4') { note(g, x, y, r / 30, a * .2, fill, Math.floor(a * 7) % 2); },
};
export function note(g, x, y, s, a, color, double) {
  g.save(); g.translate(x, y); g.rotate(a); g.scale(s, s); g.lineCap = g.lineJoin = 'round';
  for (const [c, w] of [['#fff', 19], [color, 6.5]]) { g.strokeStyle = g.fillStyle = c; g.lineWidth = w; const head = (u, v) => { g.beginPath(); g.ellipse(u, v, 13, 9.5, -.35, 0, TAU); g.fill(); g.stroke(); };
    if (double) { head(-20, 26); head(24, 18); g.beginPath(); g.moveTo(-8, 24); g.lineTo(-8, -26); g.lineTo(36, -34); g.lineTo(36, 16); g.stroke(); g.beginPath(); g.moveTo(-8, -15); g.lineTo(36, -23); g.stroke(); }
    else { head(-6, 26); g.beginPath(); g.moveTo(6, 24); g.lineTo(6, -30); g.quadraticCurveTo(10, -14, 27, -6); g.stroke(); } }
  g.restore(); }
export function mound(g, x, y, w, fill, line, thick = 5, n = 4) { // a cloud, a bush or a heap of snow: flat below, bumps above
  const p = []; for (let i = 0; i < n; i++) { const c = (i + .5) / n, r = w / n * (.62 + .2 * Math.sin(c * Math.PI)); p.push([x + c * w, y - Math.sin(c * Math.PI) * w * .15, r]); }
  g.beginPath(); for (const [a, b, r] of p) { g.moveTo(a + r, b); g.arc(a, b, r, 0, TAU); } g.rect(x, y - w * .1, w, w * .12); g.save(); g.clip('nonzero'); g.fillStyle = fill; g.fillRect(x - w, y - w, w * 3, w + 2); g.restore();
  g.strokeStyle = line; g.lineWidth = thick; g.lineCap = 'round'; g.beginPath(); p.forEach(([a, b, r], i) => { const s = i ? Math.PI * 1.22 : Math.PI * 1.02, e = i < n - 1 ? Math.PI * 1.8 : Math.PI * 1.96; g.moveTo(a + Math.cos(s) * r, b + Math.sin(s) * r); g.arc(a, b, r, s, e); }); g.stroke(); }

// ------------------------------------------------------------ marks on the ground: m = {x, y, r (random), n, e (size here), c (colour), w (width)}
export const MARKS = {
  line: { c: 'rgba(96,92,110,.62)', w: 5, every: 760, d: (g, m) => stroke(g, [[m.x, m.y], [m.x + 260, m.y + 3], [m.x + 520 + m.r * 150, m.y - 1]], m.c, m.w) },
  cracks: { c: 'rgba(120,116,134,.42)', w: 4.5, every: 540, d: (g, m) => { const w = 60 + 150 * m.r; stroke(g, [[m.x, m.y], [m.x + w * .5, m.y - 3], [m.x + w, m.y - 5]], m.c, m.w); if (m.r > .5) { const l = m.k * 60; stroke(g, [[m.x + w * .72, m.y + 8], [m.x + w * .72 - l, m.y + l * .9]], m.c, m.w * .9); } } },
  covers: { c: '#7f7b8e', w: 5, every: 1500, d: (g, m) => { g.fillStyle = m.fill || '#e8e4ec'; g.strokeStyle = m.c; g.lineWidth = m.w; g.beginPath(); g.ellipse(m.x, m.y, 108, 34, 0, 0, TAU); g.fill(); g.stroke(); g.lineWidth = m.w * .7; g.beginPath(); g.ellipse(m.x, m.y, 82, 23, 0, 0, TAU); g.stroke(); for (let i = -2; i < 3; i++) stroke(g, [[m.x + i * 24 - 8, m.y - 5], [m.x + i * 24 + 8, m.y + 5]], m.c, m.w * .8); } },
  pebbles: { c: 'rgba(150,118,112,.75)', w: 4.2, every: 340, d: (g, m) => { const w = (12 + 16 * m.r) * m.e, v = m.y + (m.r - .5) * 50; stroke(g, [[m.x - w, v], [m.x - w * .7, v - w * .62], [m.x + w * .5, v - w * .66], [m.x + w, v]], m.c, m.w * m.e); if (m.r > .6) stroke(g, [[m.x + w * 1.7, v + 6], [m.x + w * 2.3, v + 6]], m.c, m.w * .8 * m.e); } },
  dashes: { c: 'rgba(142,160,204,.7)', w: 5, every: 640, d: (g, m) => stroke(g, [[m.x, m.y], [m.x + 60, m.y - 8], [m.x + 130 + 60 * m.r, m.y]], m.c, m.w) },
  strokes: { c: 'rgba(250,226,204,.55)', w: 25, every: 900, d: (g, m) => stroke(g, [[m.x, m.y], [m.x + (m.size || 230) * (1 + .5 * m.r), m.y - 7 * (m.size || 230) / 230]], m.c, m.w) },
  tufts: { c: 'rgba(104,150,96,.8)', w: 5, every: 260, d: (g, m) => { const s = (14 + 16 * m.r) * m.e; for (const q of [-1, 0, 1]) stroke(g, [[m.x + q * s * .35, m.y], [m.x + q * s * .5, m.y - s * .6], [m.x + q * s * .9 + m.sway * s, m.y - s * (1.2 - .25 * Math.abs(q))]], m.c, m.w * m.e); } },
  flowers: { c: 'rgba(104,150,96,.8)', w: 4.5, every: 420, d: (g, m) => { const s = (22 + 14 * m.r) * m.e, x = m.x + m.sway * s, y = m.y - s * 1.7; stroke(g, [[m.x, m.y], [m.x + m.sway * s * .3, m.y - s], [x, y]], m.c, m.w * m.e); const f = (m.fill && [].concat(m.fill)) || ['#ffc4da', '#ffe39b', '#cdbcf4']; for (let i = 0; i < 5; i++) dot(g, x + Math.cos(i * TAU / 5) * s * .3, y + Math.sin(i * TAU / 5) * s * .3, s * .24, f[mod(m.n, f.length)]); dot(g, x, y, s * .16, '#fff6d8'); } },
  mounds: { c: 'rgba(142,160,204,.9)', w: 5, every: 700, d: (g, m) => mound(g, m.x, m.y, (m.size || 180) * (1 + m.r * .5), m.fill || '#f3f7ff', m.c, m.w) },
  craters: { c: 'rgba(92,88,106,.85)', w: 5.5, every: 620, d: (g, m) => { const w = (44 + 46 * m.r) * m.k; g.fillStyle = m.fill || '#e8e4ec'; g.beginPath(); g.ellipse(m.x, m.y, w, w * .3, 0, 0, TAU); g.fill(); stroke(g, [[m.x - w, m.y + 5], [m.x - w * .8, m.y - w * .3], [m.x, m.y - w * .36], [m.x + w * .8, m.y - w * .28], [m.x + w, m.y + 2]], m.c, m.w * m.k); if (m.r > .4) stroke(g, [[m.x - w * .3, m.y + 2], [m.x + w * .4, m.y]], m.c, m.w * .7 * m.k); } },
  puddles: { c: 'rgba(120,150,196,.7)', w: 4, every: 800, d: (g, m) => { const w = (70 + 60 * m.r) * m.k; g.fillStyle = m.fill || 'rgba(200,220,244,.8)'; g.strokeStyle = m.c; g.lineWidth = m.w; g.beginPath(); g.ellipse(m.x, m.y, w, w * .22, 0, 0, TAU); g.fill(); g.stroke(); g.lineWidth = m.w * .7; const q = mod(m.t * .9 + m.r, 1); g.globalAlpha = 1 - q; g.beginPath(); g.ellipse(m.x, m.y, w * .6 * q, w * .13 * q, 0, 0, TAU); g.stroke(); g.globalAlpha = 1; } },
};

// ------------------------------------------------------------ weather: things in the air. count, size, speed, depth, fall, sway, shape, colours
export const WEATHER = {
  snow: { count: 26, size: 9, fall: 110, vary: 70, sway: 34, shape: 'puff', fill: ['#fff'], line: 'rgba(104,108,134,.8)' },
  petals: { count: 13, size: 13, fall: 95, vary: 60, sway: 60, spin: 1, shape: 'petal', fill: ['#ffc4da'] },
  leaves: { count: 14, size: 15, fall: 120, vary: 80, sway: 90, spin: 1.2, shape: 'leaf', fill: ['#f3b46a', '#e98a5a', '#f2cf73'] },
  confetti: { count: 40, size: 13, fall: 190, vary: 120, sway: 40, spin: 2.6, shape: 'confetti', fill: ['#f08fb4', '#a893e2', '#7fa8de', '#f0a45f', '#8fcf9a'] },
  bubbles: { count: 16, size: 16, fall: -80, vary: 60, sway: 40, shape: 'bubble' },
  hearts: { count: 12, size: 15, fall: -70, vary: 50, sway: 36, shape: 'heart' },
  fireflies: { count: 18, size: 7, fall: -14, vary: 26, sway: 80, shape: 'puff', fill: ['#ffe9a0'], line: 'rgba(255,214,110,.35)', glow: 1 },
  dust: { count: 24, size: 4, fall: -10, vary: 16, sway: 60, shape: 'puff', fill: ['rgba(255,240,214,.8)'], line: 'rgba(0,0,0,0)' },
  embers: { count: 26, size: 6, fall: -170, vary: 120, sway: 46, shape: 'puff', fill: ['#ffb45e', '#ff8a4a', '#ffe08a'], line: 'rgba(255,120,40,.3)', glow: 1 },
};
export function weather(g, W, H, name, l, t, O) {
  const d = { ...WEATHER[name], ...l }, n = d.count, s = l.seed || 0, bw = W + 380, bh = H + 180, deep = l.depth ?? .5;
  if (name === 'rain') { for (let i = 0; i < (l.count || 70); i++) { const v = (l.speed || 1900) * (.8 + .4 * rnd(i + s)), k = (l.size || 74) * (.6 + .8 * rnd(i + s + 9)), y = mod(rnd(i + s + 11) * bh + t * v, bh) - 90, x = mod(rnd(i + s + 31) * bw - O * deep - t * v * (l.slant ?? .16), bw) - 190; stroke(g, [[x, y], [x - k * (l.slant ?? .16), y + k]], l.color || 'rgba(140,166,206,.55)', l.width || 3.4); } return; }
  for (let i = 0; i < n; i++) { const q = d.size * (.65 + .7 * rnd(i + s + 51)), v = d.fall + d.vary * rnd(i + s) * Math.sign(d.fall || 1), y = mod(rnd(i + s + 11) * bh + t * v, bh) - 90, x = mod(rnd(i + s + 31) * bw - O * deep + d.sway * Math.sin(t * 1.1 + i * 1.7), bw) - 190, f = d.fill ? [].concat(d.fill)[i % [].concat(d.fill).length] : undefined;
    if (d.glow) { const p = .55 + .45 * Math.sin(t * (1.6 + rnd(i)) + i * 2.1); g.globalAlpha = .28 * p; dot(g, x, y, q * 3.2, f); g.globalAlpha = p; }
    SHAPES[d.shape](g, x, y, q, d.spin ? t * d.spin * (1 + rnd(i)) + i : 0, f, d.line); g.globalAlpha = 1; } }
