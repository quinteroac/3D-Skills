// Small visual-novel scene around a Puppet: scenery in real depth, dialogue with choices, touch zones and a panel to try everything.
// All the content comes from scene.json (see references/engines.md). page.py packs this, the puppet and the scenery into one .html file.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Puppet } from './puppet.js';
const $ = q => document.querySelector(q), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x !== undefined) e.textContent = x; return e; };
const bytes = async id => { const e = document.getElementById(id); return e ? (await fetch('data:application/octet-stream;base64,' + e.textContent.trim())).arrayBuffer() : null; };
const data = id => JSON.parse(document.getElementById(id)?.textContent || 'null');

async function main() {
  const S = data('scene-json'), T = S.text || {}, opt = new URLSearchParams(location.hash.slice(1)), num = (k, d) => opt.has(k) ? +opt.get(k) : d;
  const renderer = new THREE.WebGLRenderer({ canvas: $('#view'), antialias: false, preserveDrawingBuffer: opt.has('t') }); renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.toneMapping = THREE.NoToneMapping;      // no antialias: the drawings already have soft edges, and with it Chrome on NVIDIA (Linux) loses a whole layer in about 1 picture out of 100
  const scene = new THREE.Scene(), C = S.camera, camera = new THREE.PerspectiveCamera(C.fov, 1, .05, 400), home = new THREE.Vector3(...C.position), target = new THREE.Vector3(...C.target); scene.background = new THREE.Color(S.color || '#87b5d8');
  const bg = await bytes('background-glb'); if (bg) {                                        // unlit; pieces with transparency are drawn after the opaque ones and before the character
    const g = (await new GLTFLoader().parseAsync(bg, '')).scene; g.traverse(o => { if (o.isMesh) { const m = o.material; o.material = new THREE.MeshBasicMaterial({ map: m.map, side: THREE.DoubleSide, transparent: m.transparent, depthWrite: !m.transparent, forceSinglePass: true }); o.renderOrder = m.transparent ? 1 : 0; if (m.map) m.map.anisotropy = 8; } }); scene.add(g);
  }
  const girl = await Puppet.load(await bytes('puppet-glb'), data('puppet-json')); girl.group.position.set(...S.puppet.position); girl.group.rotation.set(...(S.puppet.rotation || [0, 0, 0])); girl.group.scale.setScalar(S.puppet.scale || 1); scene.add(girl.group); window.puppet = girl; window.stage = { scene, camera, renderer };

  const pointer = { x: 0, y: 0, seen: -9 }, cam = { x: 0, y: 0 }; let last = performance.now(), clock = 0;
  const size = () => { const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h; const base = C.fov * Math.PI / 180, need = 2 * Math.atan(Math.tan(base / 2) * Math.max(1, (C.minAspect || .62) / camera.aspect)); camera.fov = need * 180 / Math.PI; const up = h / 2 * (1 - Math.tan(base / 2) / Math.tan(need / 2)); camera.setViewOffset(w, h, 0, -up, w, h); };      // on tall screens the extra room goes above: the lower edge of the drawing must never come into view
  addEventListener('resize', size); size();
  const project = n => { const v = new THREE.Vector3(); girl.bones[n].getWorldPosition(v).project(camera); return { x: (v.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight }; };
  const unit = () => { const a = new THREE.Vector3(...S.puppet.position).project(camera), b = new THREE.Vector3(...S.puppet.position).add(new THREE.Vector3(0, 1, 0)).project(camera); return (b.y - a.y) / 2 * innerHeight * (S.puppet.scale || 1) / girl.spec.px_per_m; };      // screen pixels per pixel of the master
  const aim = (x, y) => { const h = project(S.face || 'cabeza'), k = unit() * (S.lookRange || 900); girl.lookAt((x - h.x) / k, (h.y - y) / k); };
  const draw = dt => {
    clock += dt; if (!forced) { if (clock - pointer.seen < 4) aim(pointer.x, pointer.y); else girl.lookAt(...(line?.look || [0, 0])); }
    const m = S.camera.move || [0, 0], tx = forced ? num('cam', 0) : (pointer.x / innerWidth * 2 - 1) * (pointer.seen > -9), ty = forced ? 0 : (1 - pointer.y / innerHeight * 2) * (pointer.seen > -9); cam.x += (tx - cam.x) * (forced ? 1 : 1 - Math.exp(-2.5 * dt)); cam.y += (ty - cam.y) * (forced ? 1 : 1 - Math.exp(-2.5 * dt));
    camera.position.set(home.x + cam.x * m[0], home.y + cam.y * m[1], home.z); camera.lookAt(target); girl.update(dt); renderer.render(scene, camera);
  };

  // ---------------------------------------------------------------- dialogue
  let line = null, typing = null; const box = $('#text'), choices = $('#choices');
  const go = id => {
    line = S.lines[id]; if (!line) return; if (line.expression) girl.expression(line.expression); if (line.play) girl.play(line.play); $('#name').textContent = line.who || S.who || ''; choices.replaceChildren(); $('#next').hidden = true; box.textContent = '';
    clearTimeout(typing); const text = line.text, delay = line.delay || 0; let i = 0;
    const type = () => { box.textContent = text.slice(0, ++i); if (i < text.length) typing = setTimeout(type, 1000 / 28); else done(); };
    typing = setTimeout(() => { girl.say(text, 28); type(); }, delay * 1000); line.finish = () => { clearTimeout(typing); girl.hush(); box.textContent = text; done(); };
  };
  const done = () => { typing = null; if (line.choices) for (const c of line.choices) { const b = el('button', '', c.text); b.onclick = e => { e.stopPropagation(); go(c.to); }; choices.append(b); } else $('#next').hidden = !line.to; };
  const advance = () => { if (!line) return; if (typing) line.finish(); else if (line.to && !line.choices) go(line.to); };
  $('#box').addEventListener('click', advance); addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && e.target === document.body) { e.preventDefault(); advance(); } });
  // ---------------------------------------------------------------- pointer
  addEventListener('pointermove', e => { pointer.x = e.clientX; pointer.y = e.clientY; pointer.seen = clock; });
  const zone = (x, y) => (S.touch || []).find(t => { const p = project(t.bone); return Math.hypot(x - p.x, y - p.y) < t.radius * unit(); });
  $('#view').addEventListener('pointermove', e => { $('#view').style.cursor = zone(e.clientX, e.clientY) ? 'pointer' : 'default'; });
  $('#view').addEventListener('click', e => { const t = zone(e.clientX, e.clientY); if (t) { if (t.expression) girl.expression(t.expression); girl.play(t.play); } });
  // ---------------------------------------------------------------- panel
  const panel = $('#panel'), group = (title, items) => { const f = el('fieldset'); f.append(el('legend', '', title)); for (const [name, fn] of items) { const b = el('button', '', name); b.onclick = fn; f.append(b); } panel.append(f); }, nice = s => (S.names?.[s] || s.replace(/_/g, ' ')).replace(/^./, c => c.toUpperCase());
  group(T.expressions || 'Expressions', Object.keys(girl.spec.expressions || {}).map(k => [nice(k), () => girl.expression(k)])); group(T.clips || 'Clips', Object.keys(girl.spec.clips).map(k => [nice(k), () => girl.play(k)]));
  const hair = el('label'), check = el('input'); check.type = 'checkbox'; check.checked = true; check.onchange = () => { girl.springsOn = check.checked; }; hair.append(check, T.springs || 'Hair physics'); panel.append(hair);
  $('#toggle').textContent = T.panel || 'Try it'; $('#toggle').onclick = () => { panel.hidden = !panel.hidden; }; $('#hint').textContent = T.hint || '';

  // ---------------------------------------------------------------- fixed moments for checks:  #t=1.6&clip=sip&look=.5,-.2&expr=smile&set=eyes:shut&shape=blink:.5,mouth_open:1&cam=-1&ui=0
  const forced = opt.has('t');
  if (forced) {
    if (opt.get('ui') === '0') document.body.classList.add('bare'); else if (S.first) { go(S.first); line.finish(); } let seed = 7; girl.random = () => (seed = seed * 16807 % 2147483647) / 2147483647; for (const b of girl.blinks) b.next = opt.has('blinks') ? .2 : 1e9;
    girl.wind = num('wind', 1); girl.springsOn = opt.get('springs') !== '0'; if (opt.has('expr')) girl.expression(opt.get('expr')); for (const q of (opt.get('set') || '').split(',').filter(Boolean)) girl.set(...q.split(':')); if (opt.has('shape')) girl.force = Object.fromEntries(opt.get('shape').split(',').map(q => q.split(':')).map(([k, v]) => [k, +v]));
    if (opt.has('look')) girl.lookAt(...opt.get('look').split(',').map(Number)); if (opt.has('clip')) girl.play(opt.get('clip'), 0); const t = num('t', 0); const before = opt.has('clip') ? 0 : 1; for (let q = 0; q < t + before - 1e-6; q += 1 / 60) girl.update(1 / 60);
    draw(1e-6); const still = new Image(); still.src = renderer.domElement.toDataURL('image/png'); still.style.cssText = 'position:fixed;inset:0;width:100%;height:100%'; await still.decode(); $('#view').after(still); $('#loading').remove(); document.title = 'ready'; console.log('puppet ready'); return;      // a picture instead of the canvas: Chrome without a window does not photograph WebGL reliably
  }
  $('#loading').remove(); if (S.first) go(S.first); else document.body.classList.add('bare');
  renderer.setAnimationLoop(now => { const dt = Math.min(.1, (now - last) / 1000); last = now; draw(dt); });
}
main().catch(e => { console.error(e); const l = document.querySelector('#loading') || document.body.appendChild(el('div')); l.id = 'loading'; l.textContent = String(e?.message || e); document.title = 'error'; });
