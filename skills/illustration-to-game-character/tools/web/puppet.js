// Game side of a puppet made with puppet.py, for three.js. Works with any character: everything it needs is in <name>.glb and <name>.json.
//
//   const girl = await Puppet.load('oficinista.glb', 'oficinista.json');  scene.add(girl.group);
//   girl.lookAt(x, y)            where she looks: -1..1, right and up positive (eyes first, then head, then body)
//   girl.expression('smile')     girl.say('Hola')     girl.play('sip')     girl.set('mouth', 'smile')     girl.update(dt)
//
// The order of work in every frame is: clip -> look, blink, mouth, expression on top of it -> springs (hair) on top of everything.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
const { Vector3, Quaternion, Euler } = THREE, RAD = Math.PI / 180, clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const towards = (a, b, speed, dt) => a + (b - a) * (1 - Math.exp(-speed * dt));                    // same result at any frame rate
const VOWEL = {}; for (const [v, all] of Object.entries({ a: 'aáàâäãå', e: 'eéèêë', i: 'iíìîïy', o: 'oóòôöõø', u: 'uúùûü' })) for (const c of all) VOWEL[c] = v;
const vowel = c => VOWEL[c = c.toLowerCase()] || (c > '\u02ff' && /\p{L}/u.test(c) ? 'aeo'[c.charCodeAt(0) % 3] : null);      // other alphabets: any letter opens the mouth
const OPEN = { a: 1, e: .7, i: .45, o: .8, u: .5 }, WIDE = { a: 0, e: .6, i: 1, o: -.7, u: -1 }, STOP = /[.,;:!?…。、！？\n]/;

export class Puppet extends THREE.EventDispatcher {
  static async load(glb, json) {
    const get = async u => u instanceof ArrayBuffer ? u : (await fetch(u)).arrayBuffer(), spec = typeof json === 'object' ? json : await (await fetch(json)).json();
    return new Puppet(await new GLTFLoader().parseAsync(await get(glb), ''), spec);
  }

  constructor(gltf, spec) {
    super(); this.group = gltf.scene; this.spec = spec; this.bones = {}; this.meshes = {}; this.shapes = {}; this.rest = {}; this.random = Math.random;
    this.group.traverse(o => {
      if (o.isBone) { this.bones[o.name] = o; this.rest[o.name] = { p: o.position.clone(), q: o.quaternion.clone(), s: o.scale.clone() }; }
      if (o.isMesh) {
        const n = this.meshes[o.name] ? o.uuid : o.name; this.meshes[n] = o; o.frustumCulled = false; o.renderOrder = 10 + Math.max(0, spec.order.indexOf(o.name));
        o.material.depthWrite = false; o.material.transparent = true; o.material.side = THREE.DoubleSide; o.material.forceSinglePass = true;            // the layers are drawn in order; they only test their depth against the scenery
        for (const [k, i] of Object.entries(o.morphTargetDictionary || {})) (this.shapes[k] ||= []).push([o, i]);
      }
    });
    this.mixer = new THREE.AnimationMixer(this.group); this.actions = {};
    for (const c of gltf.animations) if (spec.clips[c.name]) { const a = this.actions[c.name] = this.mixer.clipAction(c); if (!spec.clips[c.name].loop) { a.setLoop(THREE.LoopOnce); a.clampWhenFinished = true; } }
    this.mixer.addEventListener('finished', e => { const n = e.action.getClip().name; if (this.clip === n) this.play(this.idle); this.dispatchEvent({ type: 'finished', clip: n }); });
    this.idle = Object.keys(spec.clips).find(k => spec.clips[k].loop); this.look = { x: 0, y: 0 }; this.eye = { x: 0, y: 0 }; this.head = { x: 0, y: 0 }; this.offset = {};
    this.variant = {}; for (const [g, v] of Object.entries(spec.variants || {})) this.variant[g] = Object.keys(v)[0];
    this.time = 0; this.blinks = (spec.blinks || []).map(b => ({ ...b, next: 1 + this.random() * 2, t: -1 })); this.face = {}; this.now = {}; this.speech = null; this.mouth = { on: 0, open: 0, wide: 0 }; this.wind = 1; this.springsOn = true;
    this.springs = (spec.springs || []).map(s => ({ ...s, links: s.bones.map((n, i) => { const b = this.bones[n], c = this.bones[s.bones[i + 1]]; return { b, axis: c ? c.position.clone() : new Vector3(s.tip[0], s.tip[1], 0).multiplyScalar(1 / spec.px_per_m), pos: null, old: null }; }) }));
    this.expression(Object.keys(spec.expressions || { none: {} })[0]); this.play(this.idle, 0);
  }

  // ---------------------------------------------------------------- what the game calls
  lookAt(x, y) { this.look.x = clamp(x, -1, 1); this.look.y = clamp(y, -1, 1); }
  set(group, name) { if (this.spec.variants?.[group]?.[name]) this.variant[group] = name; }
  expression(name) { const e = this.spec.expressions?.[name]; if (!e) return; this.mood = name; this.face = e.values || {}; for (const [g, n] of Object.entries(e.variants || {})) this.set(g, n); }
  play(name, fade = .25) {
    const a = this.actions[name]; if (!a) return; const old = this.actions[this.clip]; this.clip = name; if (old === a && !fade) return;
    a.reset(); a.setEffectiveWeight(1).play(); if (old && old !== a) { if (fade) a.crossFadeFrom(old, fade, false); else old.stop(); }
  }
  say(text, perSecond = 24) { this.speech = { text, perSecond, t: 0, from: 0, left: 0, long: 1, vowel: null }; return text.length / perSecond; }      // the mouth speaks the text; call it together with the typewriter effect
  level(v) { this.voice = v; }                                                                                          // 0..1 loudness of a voice track, instead of say()
  hush() { this.speech = null; this.voice = undefined; }

  // ---------------------------------------------------------------- every frame
  update(dt) {
    dt = Math.min(dt, .1); this.time += dt;
    for (const n in this.saved || {}) { const s = this.saved[n], b = this.bones[n]; b.position.copy(s.p); b.quaternion.copy(s.q); b.scale.copy(s.s); }      // take away what we added in the last frame: the mixer only writes what changes
    for (const [o, i, v] of this.savedShapes || []) o.morphTargetInfluences[i] = v;
    this.mixer.update(dt); this.saved = {}; this.savedShapes = [];
    const R = this.spec, keep = n => this.saved[n] ||= { p: this.bones[n].position.clone(), q: this.bones[n].quaternion.clone(), s: this.bones[n].scale.clone() }, px = 1 / R.px_per_m;
    const turn = (n, yaw = 0, pitch = 0, roll = 0) => { keep(n); this.bones[n].quaternion.multiply(new Quaternion().setFromEuler(new Euler(pitch * RAD, yaw * RAD, -roll * RAD, 'ZYX'))); };
    const move = (n, x, y) => { keep(n); this.bones[n].position.x += x * px; this.bones[n].position.y += y * px; };
    const F = {}; for (const k of new Set([...Object.keys(this.face), ...Object.keys(this.now)])) F[k] = this.now[k] = towards(this.now[k] || 0, this.face[k] || 0, 12, dt);
    // look: the eyes get there first, the head follows
    const busy = R.clips[this.clip]?.quiet ? .25 : 1;
    for (const k of ['x', 'y']) { this.eye[k] = towards(this.eye[k], this.look[k], 18, dt); this.head[k] = towards(this.head[k], this.look[k] * busy, 5, dt); }
    for (const t of R.look?.turn || []) turn(t.bone, this.head.x * (t.yaw || 0), -this.head.y * (t.pitch || 0), this.head.x * (t.roll || 0));
    for (const t of R.look?.move || []) move(t.bone, clamp(this.eye.x - this.head.x * .35, -1, 1) * t.x, clamp(this.eye.y - this.head.y * .35, -1, 1) * t.y);
    for (const t of R.faceBones || []) if (F[t.value]) { move(t.bone, (t.x || 0) * F[t.value], -(t.y || 0) * F[t.value]); if (t.roll) turn(t.bone, 0, 0, t.roll * F[t.value]); }
    // mouth: while the character speaks, the speech takes the opening and the shape of the lips from the expression; the smile stays
    const goal = this.syllable(dt), talk = R.talk || {}, M = this.mouth; M.on = towards(M.on, goal ? 1 : 0, 14, dt); M.open = towards(M.open, goal?.open || 0, 20, dt); M.wide = towards(M.wide, goal?.wide || 0, 12, dt);
    if (talk.open) for (const [k, v] of [[talk.open, M.open * (talk.amount ?? .6)], [talk.wide, Math.max(0, M.wide)], [talk.round, Math.max(0, -M.wide)]]) if (k) F[k] = (F[k] || 0) * (1 - M.on) + v * M.on;
    // blink
    const S = {}, add = (k, v) => S[k] = Math.max(S[k] || 0, v);
    for (const b of this.blinks) {
      if (b.t < 0 && (b.next -= dt) < 0) { b.t = 0; b.next = b.every[0] + this.random() * (b.every[1] - b.every[0]); if (this.random() < .15) b.next = .25; }
      let v = 0; if (b.t >= 0) { b.t += dt; const c = b.close || .07, h = b.hold || .04, o = b.open || .14; v = b.t < c ? b.t / c : b.t < c + h ? 1 : 1 - (b.t - c - h) / o; if (v <= 0) { b.t = -1; v = 0; } }
      v = Math.max(v, this.force?.[b.shape || b.variant] || 0); if (b.shape) add(b.shape, v); b.v = v;
    }
    for (const k in F) if (this.shapes[k]) add(k, F[k]);
    for (const k in this.force) if (this.shapes[k]) add(k, this.force[k]);
    for (const k in S) for (const [o, i] of this.shapes[k] || []) { const v = o.morphTargetInfluences[i]; this.savedShapes.push([o, i, v]); o.morphTargetInfluences[i] = Math.max(v, S[k]); }
    // variants: eyes of the cat, drawn mouths... only one bone of each group is shown
    const show = { ...this.variant };
    if (goal && talk.map) { const m = talk.map[M.open < .3 ? 'closed' : goal.vowel]; if (m) show[talk.variant] = m; }
    for (const b of this.blinks) if (b.variant && b.v > .5) show[b.variant] = b.to;
    const owned = R.clips[this.clip]?.variants || [];
    for (const [g, v] of Object.entries(R.variants || {})) if (!owned.includes(g)) for (const [k, n] of Object.entries(v)) { keep(n); this.bones[n].scale.setScalar(show[g] === k ? 1 : 1e-3); }
    for (const [n, o] of Object.entries(this.offset)) { if (o.yaw || o.pitch || o.roll) turn(n, o.yaw, o.pitch, o.roll); if (o.x || o.y) move(n, o.x || 0, o.y || 0); }      // free offsets for the game: puppet.offset.head = { roll: 5 }
    this.group.updateMatrixWorld(true); if (this.springsOn) this.spring(dt, keep);
  }

  // What the mouth goes to now, or null in silence. It opens once per syllable at the pace of a person (talk.syllable seconds), even if the text is written faster: then it
  // says one of every few vowels. Between two syllables it half closes; it closes at a comma, at a stop and before m, b, p.
  syllable(dt) {
    const s = this.speech, talk = this.spec.talk || {}; if (!s) { const v = this.voice; return v === undefined ? null : { open: clamp((v - .05) * 1.4, 0, 1), wide: 0, vowel: v < .45 ? 'e' : v < .65 ? 'o' : 'a' }; }
    s.t += dt; s.left -= dt;
    if (s.left <= 0) {
      const part = s.text.slice(s.from, Math.floor(s.t * s.perSecond) + 1).replace(/([qg])u(?=[eéií])/gi, '$1-'), stop = part.search(STOP), said = stop < 0 ? part : part.slice(0, stop), v = [...said].find(vowel); s.vowel = null;
      if (v) { s.vowel = vowel(v); s.size = .75 + .25 * this.random(); s.shut = /[mbp]/i.test(said); s.left = s.long = (talk.syllable || .22) * (.85 + .3 * this.random()); s.from += said.length; }
      else if (stop >= 0) { s.left = /[,、]/.test(part[stop]) ? .12 : .25; s.from += stop + 1; }
      else if (s.from + part.length >= s.text.length) { this.speech = null; return null; }
    }
    if (!s.vowel) return { open: 0, wide: 0, vowel: 'closed' }; const full = s.left > s.long * .45;
    return { open: OPEN[s.vowel] * s.size * (full ? 1 : s.shut ? 0 : .3), wide: WIDE[s.vowel], vowel: s.vowel };
  }

  spring(dt, keep) {
    const steps = Math.max(1, Math.ceil(dt * 60)), h = dt / steps, q = new Quaternion(), pq = new Quaternion(), head = new Vector3(), v = new Vector3(), w = new Vector3();
    for (const s of this.springs) for (const l of s.links) {
      keep(l.b.name); const par = l.b.parent; par.updateWorldMatrix(true, false); par.getWorldQuaternion(pq); const rest = l.b.quaternion.clone(); l.b.updateWorldMatrix(false, false); head.setFromMatrixPosition(l.b.matrixWorld);
      const scale = v.setFromMatrixScale(this.group.matrixWorld).x, len = l.axis.length() * scale; q.copy(pq).multiply(rest); const aim = l.axis.clone().normalize().applyQuaternion(q);
      if (!l.pos || l.pos.distanceTo(head) > len * 4) { l.pos = head.clone().addScaledVector(aim, len); l.old = l.pos.clone(); }
      const gust = this.wind * (s.wind || 0) * (Math.sin(this.time * 1.7 + head.y * 9) + .6 * Math.sin(this.time * 2.9 + head.x * 7)) * len;
      for (let i = 0; i < steps; i++) {
        v.copy(l.pos).sub(l.old).multiplyScalar(Math.exp(-(s.drag || 6) * h)); l.old.copy(l.pos); w.copy(head).addScaledVector(aim, len).sub(l.pos); l.pos.add(v).addScaledVector(w, (s.stiffness || 60) * h * h); l.pos.x += gust * h * h; l.pos.y -= (s.gravity || 0) * len * h * h;
        v.copy(l.pos).sub(head).normalize(); const ang = v.angleTo(aim), max = (s.limit || 25) * RAD; if (ang > max) v.lerp(aim, 1 - max / ang).normalize(); l.pos.copy(head).addScaledVector(v, len);
      }
      const local = v.applyQuaternion(pq.clone().multiply(rest).invert()); l.b.quaternion.copy(rest).multiply(q.setFromUnitVectors(l.axis.clone().normalize(), local)); l.b.updateWorldMatrix(false, true);
    }
  }
}
