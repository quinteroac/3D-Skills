"""Smallest complete 2.5D scene, with pictures it draws itself: a winged ghost flies to the camera in a red hall. No AI model needed.

  blender -b --factory-startup --python-exit-code 1 --python examples/starter.py -- /tmp/starter        -> /tmp/starter/starter.blend  (a few seconds)
  tools/sound.py make /tmp/starter/sound.json --out /tmp/starter/sound.wav
  python3 tools/render.py /tmp/starter/starter.blend /tmp/starter/starter.mp4 1 60 540x968 --audio /tmp/starter/sound.wav

It touches every part of the kit, in the order a real scene uses it. Copy it to <project>/scripts/escena.py, replace the drawn pictures by
the real cut-outs and the numbers by the ones measured in the video. Finished versions: examples/demonia-alada/ (a character) and examples/puesto-ramen/ (a place).
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.environ.get("KIT25", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../tools/blender")))
import bpy, json, kit25 as k, set25 as t_
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/starter"); os.makedirs(OUT, exist_ok=True); N = 60; F = np.arange(N)

# ---------------------------------------------------------------- stand-ins for the pictures of a real project
W, H = 768, 1376; S = k.Stage((W, H), 47.0, res=(1080, 1936), frames=N); Y, X = np.mgrid[0:H, 0:W].astype(np.float32); U, V = X / W, Y / H; A = H / W


def save(name, rgb, alpha=None):
    a = np.ones((*rgb.shape[:2], 4), np.float32); a[..., :3] = rgb; a[..., 3] = 1 if alpha is None else np.clip(alpha, 0, 1)
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True); im.pixels.foreach_set(a[::-1].ravel()); im.filepath_raw = f"{OUT}/{name}.png"; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im); return f"{OUT}/{name}.png"


soft = lambda d: np.clip(.5 - d * 300, 0, 1)                                                        # signed distance in picture widths -> soft mask
oval = lambda cx, cy, rx, ry: (np.hypot((U - cx) / rx, (V - cy) * A / ry) - 1) * min(rx, ry)
col = lambda *c: np.array(c, np.float32)
tiles = ((np.floor(U * 9) + np.floor(V * 16)) % 2)[..., None]; hall = np.where((V > .69)[..., None], col(.45, .02, .05) + .12 * tiles, col(.10, .10, .13) + .03 * tiles); hall = np.where((oval(.5, .42, .16, .30) < 0)[..., None], col(.85, .10, .18), hall)
plate = save("plate", hall)
def ghost(cy, spread, grin):                                                                       # the same character in two poses, two expressions
    body = np.minimum(oval(.5, cy, .085, .10), np.maximum(np.abs(U - .5) - .05 - spread * np.clip((V - cy) * A, 0, 1), np.maximum(cy - V, V - cy - .24) * A)); eyes = np.minimum(oval(.465, cy, .014, .014), oval(.535, cy, .014, .014))
    mouth = np.maximum(oval(.5, cy + .02, .035, .030 if grin else .008), (cy + .02 - V) * A); c = np.where((body < -.006)[..., None], col(.20, .20, .27), col(.85, .85, .95)); c = np.where((eyes < 0)[..., None], col(1, .05, .12), c)
    return np.where((mouth < 0)[..., None], col(1, 1, 1) if grin else col(.02, .02, .03), c), soft(body)
a_png, b_png, b_shut = save("pose_a", *ghost(.40, .10, 0)), save("pose_b", *ghost(.40, .28, 1)), save("pose_b_shut", *ghost(.40, .28, 0))
t = np.clip((U - .08) / .84, 0, 1); top = .62 - .42 * t ** .8; low = top + .24 - .10 * t + .02 * np.sin(t * 60); wing = np.maximum(np.maximum((top - V), (V - low)) * A, np.maximum(.08 - U, U - .92))
w_png = save("wing", np.where(((V - top) * A < .03)[..., None], col(.85, .85, .95), col(.09, .09, .13) + col(.5, 0, .04) * np.clip((V - low + .06) / .06, 0, 1)[..., None]), soft(wing))
# the geometry that tools/geometry.py measures in a real plate: here a floor and a back wall
nx, ny = 60, 110; u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)); d = np.minimum(8.0, 1.6 * S.f / np.maximum((v - .5) * A, 1e-3)); P = np.stack([(u - .5) * d / S.f, d, -(v - .5) * A * d / S.f], -1).reshape(-1, 3); i = np.arange(nx * ny).reshape(ny, nx)
me = bpy.data.meshes.new("g"); me.from_pydata(P.tolist(), [], np.stack([i[1:, :-1], i[1:, 1:], i[:-1, 1:], i[:-1, :-1]], -1).reshape(-1, 4).tolist()); me.uv_layers.new(name="uv"); o = bpy.data.objects.new("g", me); S.sc.collection.objects.link(o); o.select_set(True)
bpy.ops.export_scene.gltf(filepath=f"{OUT}/plate.glb", use_selection=True); bpy.data.objects.remove(o)

# ---------------------------------------------------------------- 1. where the head is: measured in the video (pins.py). Here, invented
D0, EYES = 4.0, .07; real = EYES * D0 / S.f; m = k.ramp(F, 14, 34); eye = EYES * (1 + 4.2 * k.ramp(F, 12, 70)); depth = real * S.f / eye; hu, hv = .5 + .02 * np.sin(F / 9), .40 - .06 * k.ramp(F, 10, 25) + .08 * k.ramp(F, 25, 59)
cast = S.coll("CAST"); root = S.empty("Body", coll=cast, parent=S.rig)
for f in F: root.location = S.place(hu[f], hv[f], depth[f]); root.keyframe_insert("location", frame=int(f) + 1)

# ---------------------------------------------------------------- 2. poses as relief layers, morph between them, crossfade halfway
box = (0, 0, 1, 1); head = (.5, .40); LA = [(.465, .40), (.535, .40), (.5, .33), (.35, .60), (.65, .60)]; LB = [(.465, .40), (.535, .40), (.5, .33), (.22, .60), (.78, .60)]
ma, mb = k.Mat("A", a_png, glow=.4), k.Mat("B", b_shut, second=b_png, glow=.4)
a = k.layer("A", a_png, box, D0, ma, relief=.10, push=lambda U, V: .3 * k.ramp(V, .45, .65), head=head, coll=cast, parent=root); b = k.layer("B", b_png, box, D0, mb, relief=.10, push=lambda U, V: .25 * k.ramp(V, .45, .65), head=head, coll=cast, parent=root)
for ob, src, dst, other, val in ((a, LA, LB, b, m), (b, LB, LA, a, 1 - m)):
    sk = k.morph_key(ob, "to_other", src, dst, other); k.key(sk, "value", {int(f) + 1: float(val[f]) for f in F}, interp="LINEAR"); q = k.pic(ob); k.wind(ob, k.ramp(q[:, 1], .47, .64), (q[:, 1] - .4) * 3, amp=(.06, .05, .03), freq=1.0)
ma.key("fade", {24: 1, 27: 0}); mb.key("fade", {21: 0, 24: 1}); mb.key("mix", {36: 0, 44: 1}); mb.key("glow", {30: .4, 60: 1.2})
for ob, last, first in ((a, 27, 0), (b, 99, 21)):                                                  # a layer that is fully faded must also be hidden
    for f in (1, 21, 27, 60): ob.hide_render = not (first <= f < last); ob.keyframe_insert("hide_render", frame=f)
k.set_interp(root, "LINEAR")

# ---------------------------------------------------------------- 3. wings: one drawing, three bones, absolute directions per frame
for side in (1, -1):
    sh = S.empty(f"Shoulder{side}", coll=cast, parent=root, loc=(side * .16, .95, -.22)); sh.scale = (side * .62, .62, .62)      # mirrored for the other side
    mat = k.Mat(f"Wing{side}", w_png, glow=.2); line = [(.08, .62), (.36, .455), (.64, .32), (.92, .21)]; w = k.layer(f"Wing{side}", w_png, box, D0, mat, relief=.06, head=line[0], coll=cast, parent=sh); arm = k.chain(w, f"Bones{side}", line, coll=cast)
    k.key(k.fold_key(w, "folded", line[1:], .6), "value", {1: 0, 22: 0, 30: 1, 40: 0})
    for f in F:
        beat = np.interp(f, [0, 10, 18, 29, 42, 59], [35, 38, 72, -48, 45, 52]); tw = np.interp(f, [10, 18, 27, 38], [0, 25, 58, 0]); lag = np.interp(f - 3, [0, 10, 18, 29, 42, 59], [35, 38, 72, -70, 45, 52])
        k.aim(arm, int(f) + 1, [(beat, 0, tw), (.5 * beat + .5 * lag, 5, tw), (lag, 5, tw)])

# ---------------------------------------------------------------- 4. something of the set made by code: a lamp that swings, its light on the wall, embers. In a real shot kit25.Signals moves it
hook = S.empty("Hook", S.place(.16, .02, 3.2), coll=S.coll("LAMP")); r = .16; prof = [(.4 * r, -.42), (.8 * r, -.45), (r, -.56), (r, -.70), (.8 * r, -.81), (.4 * r, -.84)]
paper = t_.glowing("Paper", (1, .42, .12), edge=(.8, .10, .02), lines=t_.stripes(across=9, around=6, color=(.2, .02, .01), top=-.42, bottom=-.84)); iron = t_.cel("Iron", (.03, .02, .03))
t_.Shape().turn(prof).make("Lamp", [paper], parent=hook, ink=.008); t_.Shape().tube([(0, 0, 0), (0, 0, -.42)], .008).turn([(0, -.39), (.07, -.39), (.07, -.43), (0, -.43)]).make("Cord", [iron], parent=hook); t_.spin(hook, t_.pendulum(7, 38)); t_.flakes("Embers", 24, size=.03, fall=-.5, color=(1, .35, .08), gain=3)

# ---------------------------------------------------------------- 5. hall on its geometry, wet floor, camera drift, finish
room = S.coll("ROOM"); bg, mbg = k.background(f"{OUT}/plate.glb", plate, room); X3 = k.co(bg); q = k.picture_uv(X3); pt, nor = k.plane_fit(X3[q[:, 1] > .85]); light = t_.Lamp("LampLight", (1, .45, .15), power=6, radius=1.1, loc=(0, 0, -.63), parent=hook, on=[mbg], wash=.8); light.key(t_.flicker(.15, drops=.6)); k.mirror_floor(bg, np.abs((X3 - pt) @ nor) < .05, plate, pt, nor, cast, strength=.7)
k.key(S.rig, "location", {1: (0, 0, 0), N: (.12, .25, 0)}); c = S.cam.data; c.dof.use_dof = True
for f in F: c.dof.focus_distance = float(depth[f]); c.dof.keyframe_insert("focus_distance", frame=int(f) + 1)
# the sound of it, for tools/sound.py: the frames are those of the tables above, counted from 0
json.dump({"frames": N, "fps": 24, "space": "hall", "sounds": [{"sound": "wind", "level": -8}, {"sound": "wings", "level": 0, "size": 1.3, "at": [25, 55], "pan": 0}, {"sound": "whoosh", "level": -8, "at": [40]}, {"sound": "creak", "level": -12, "pan": -.6, "size": .5, "at": {"every": 19, "from": 9.5}}]}, open(f"{OUT}/sound.json", "w"), indent=1)
c.dof.aperture_fstop = 8; k.finish(glow=.3, vignette=.3, samples=32, motion_blur=.28); k.save(f"{OUT}/starter.blend"); print(f"floor normal {nor.round(2)}, depth {depth[0]:.2f} -> {depth[-1]:.2f} m")
