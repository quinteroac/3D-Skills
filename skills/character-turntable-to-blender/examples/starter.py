"""Smallest complete character: body, dress, hair, rig, cloth physics, test animation, bake.   Copy it and grow it.

  blender -b --python-exit-code 1 --python starter.py -- out.blend

Every number that describes the figure is in the tables of part 1. Replace them with your own measurements (slices.py for
depth and widths, pixels of the front picture through px()/pz() for everything visible from the front).
Conventions: metres, Z up, floor 0, facing -Y, the character's left is +X (.L). maid-gatita/ is a full-detail example.
"""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.environ.get("CHARKIT", HERE + "/../tools/blender"))
import charkit as ck
from charkit import *
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else HERE + "/starter.blend"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
END = 120
# Pixels -> metres.  K = body height in metres / body height in pixels, FLOOR = pixel row of the soles, CX = column of the body axis.
K, FLOOR, CX = 1.60 / 2336, 2550, 768
px = lambda x: (x - CX) * K
pz = lambda y: (FLOOR - y) * K

# ---------------------------------------------------------------- 1. measurements: (z, centre x, centre y, half width, half depth)
LEG = [(.06, .065, .010, .030, .036), (.20, .065, .012, .042, .046), (.32, .064, .016, .052, .058), (.45, .063, .004, .046, .050), (.60, .064, .002, .062, .066), (.80, .066, .004, .076, .080)]
TORSO = [(.76, 0, .004, .130, .090), (.88, 0, .004, .140, .096), (1.00, 0, .002, .100, .074), (1.12, 0, .000, .112, .080), (1.21, 0, .004, .108, .066), (1.26, 0, .010, .050, .044)]
SHOULDER, ELBOW, WRIST = np.array([.112, .010, 1.205]), np.array([.262, .014, 1.030]), np.array([.400, .000, .860])
HEAD = (0, .010, 1.445), (.105, .118, .140)
WAIST, HEM = (1.00, .106, .080), (.62, .270, .230)                    # skirt: z, radius x, radius y
TAIL = [(0, .110, 1.520, .022, .022), (0, .175, 1.500, .040, .034), (0, .215, 1.380, .050, .040), (0, .235, 1.200, .052, .040), (0, .240, 1.000, .040, .032), (0, .235, .830, .010, .010)]   # x, y, z, half width, half depth

# ---------------------------------------------------------------- 2. meshes
sc = ck.reset(); BODY, CLOTH, PHYS = coll("Body"), coll("Clothes"), coll("Physics"); PHYS.hide_render = True
skin, dress, hair, shoe, eye = toon("Skin", "FFD9C7", "E8A79E"), toon("Dress", "8FC7EE", "6C98D0"), toon("Hair", "F2B441", "C97F2E", threshold=.3), toon("Shoes", "5A4A78", "3B2F55"), flat("Eyes", "2B2540")
sym = lambda *p: join([q for a in p for q in (a, a.mirror())])
arm = lambda g=0.0: tube([SHOULDER, ELBOW, WRIST], [.036 + g, .029 + g, .022 + g], None, (0, -1, 0), 16)
def skirt(a, t, off=0.0):
    """Skirt surface: a = angle around the body (0 = front), t = 0 at the waist, 1 at the hem."""
    a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float)); s = t ** .8; r = [w + (h - w) * s + off for w, h in zip(WAIST[1:], HEM[1:])]
    return np.stack([r[0] * np.sin(a), -r[1] * np.cos(a), WAIST[0] + (HEM[0] - WAIST[0]) * t], -1)
ring = lambda n: np.linspace(-math.pi, math.pi, n + 1)[:-1]
O = {"Legs": add("Legs", sym(loft(LEG, 24, steps=30, cap=(True, True))), [skin], BODY), "Torso": add("Torso", loft(TORSO, 32, 2.2, steps=30, cap=(True, True)), [dress], CLOTH), "Arms": add("Arms", sym(arm(.004)), [dress], CLOTH),
     "Hands": add("Hands", sym(tube([WRIST, WRIST + unit(WRIST - ELBOW) * .10], [.020, .010], None, (0, -1, 0), 12)), [skin], BODY), "Shoes": add("Shoes", sym(ellipsoid((.065, -.030, .040), (.040, .095, .040))), [shoe], CLOTH),
     "Neck": add("Neck", tube([(0, .010, 1.24), (0, .010, 1.34)], .028, None, (0, -1, 0), 20), [skin], BODY), "Head": add("Head", ellipsoid(*HEAD, 32, 20), [skin], BODY), "Eyes": add("Eyes", sym(ellipsoid((.040, -.098, 1.435), (.013, .006, .022))), [eye], BODY)}
a = np.linspace(-1.9, 1.9, 9); locks = [lock([(.02 * math.sin(k), -.02, 1.590), (.108 * math.sin(k), .010 - .128 * math.cos(k), 1.540), (.110 * math.sin(k), .010 - .130 * math.cos(k), 1.478)], .050, .16, (math.sin(k), -math.cos(k), 0), blunt=True) for k in a]
O["Hair"] = add("Hair", [ellipsoid((0, .024, 1.462), (.112, .118, .140), 32, 20), *locks], [hair], BODY); O["Skirt"] = add("Skirt", sheet(np.array([skirt(ring(96), t) for t in np.linspace(0, 1, 24)]), True), [dress], CLOTH)
S = curve(TAIL, 60); O["Ponytail"] = add("Ponytail", tube(S[:, :3], S[:, 3], S[:, 4], (1, 0, 0), 20), [hair], BODY)

# ---------------------------------------------------------------- 3. rig: name -> head, tail, parent, connected, deforms.  .L is mirrored to .R
rig_ = ck.rig({"root": ((0, 0, 0), (0, .12, 0), None, False, False), "hips": ((0, 0, .90), (0, 0, 1.01), "root", False, True), "chest": ((0, 0, 1.01), (0, .010, 1.25), "hips", True, True), "neck": ((0, .010, 1.25), (0, .010, 1.33), "chest", True, True),
               "head": ((0, .010, 1.33), (0, .010, 1.58), "neck", True, True), "upper_arm.L": (SHOULDER, ELBOW, "chest", False, True), "forearm.L": (ELBOW, WRIST, "upper_arm.L", True, True), "hand.L": (WRIST, WRIST + unit(WRIST - ELBOW) * .10, "forearm.L", True, True),
               "thigh.L": ((.066, .004, .82), (.063, -.004, .46), "hips", False, True), "shin.L": ((.063, -.004, .46), (.065, .016, .08), "thigh.L", True, True), "foot.L": ((.065, .016, .08), (.065, -.11, .03), "shin.L", True, True),
               "ik_foot.L": ((.065, .016, .08), (.065, .14, .08), "root", False, False), "pole_knee.L": ((.063, -.4, .46), (.063, -.46, .46), "root", False, False)})
def side(P, names, blend): return {k: w * m for s, m in (("L", P[:, 0] >= 0), ("R", P[:, 0] < 0)) for k, w in chain(P, rig_, [n + "." + s for n in names], blend).items()}
trunk = lambda o: weights(o, chain(co(o), rig_, ["hips", "chest", "neck"], [.04, .012]), rig_)
legs = lambda o: weights(o, side(co(o), ["thigh", "shin", "foot"], [.04, .02]), rig_)
arms = lambda o: weights(o, side(co(o), ["upper_arm", "forearm", "hand"], [.04, .01]), rig_)
trunk(O["Torso"]); legs(O["Legs"]); legs(O["Shoes"]); arms(O["Arms"]); arms(O["Hands"]); weights(O["Neck"], chain(co(O["Neck"]), rig_, ["chest", "neck", "head"], [.012, .012]), rig_)
for n in ("Head", "Eyes", "Hair"): rigid(O[n], "head", rig_)
for s in "LR": print("\nIK error (m)", ik_leg(rig_, s))

# ---------------------------------------------------------------- 4. physics: colliders, cloth proxies, binding
cb, ct = [add(n, p, (), PHYS) for n, p in (("COL_legs", sym(loft(LEG, 14, steps=16, cap=(True, True)))), ("COL_torso", loft(TORSO, 20, steps=18, cap=(True, True))))]; legs(cb); trunk(ct)
ch = add("COL_head", ellipsoid(*HEAD, 18, 12), (), PHYS); rigid(ch, "head", rig_); hit_skirt, hit_hair = coll("Hit skirt", PHYS), coll("Hit hair", PHYS)
for o in (cb, ct, ch): collider(o, .004)
for o in (cb, ct): hit_skirt.objects.link(o)
for o in (ct, ch): hit_hair.objects.link(o)
fade = lambda t, top, a, b: np.where(t < top, 1.0, a + (b - a) * np.clip((t - top) / (1 - top), 0, 1) ** .6)      # pin weight: 1 glued, .3 stiff, .2 soft, .1 loose
N, R_ = 48, 12; tt = np.linspace(0, 1.03, R_); pf = add("PX_skirt", sheet(np.array([skirt(ring(N), t) for t in tt]), True), (), PHYS); rigid(pf, "hips", rig_); pin(pf, fade(np.repeat(tt, N), .10, .17, .09))
cloth(pf, hit_skirt, mass=.12, tension=18, shear=12, bend=1.5, damp=4, air=1.2, gravity=.55, end=END)
ix = np.linspace(0, 59, 18).astype(int); pt = add("PX_ponytail", tube(S[ix, :3], np.maximum(S[ix, 3] * .85, .014), np.maximum(S[ix, 4] * .85, .014), (1, 0, 0), 8), (), PHYS); rigid(pt, "head", rig_)
t = np.repeat(ix / 59, 8); pin(pt, np.r_[fade(t, .15, .22, .11), 1.0, .11][:len(pt.data.vertices)]); cloth(pt, hit_hair, mass=.18, tension=30, shear=25, bend=4, damp=6, gravity=.8, springs=True, end=END)
sc.frame_set(1); bpy.context.view_layer.update(); bind(O["Skirt"], pf); bind(O["Ponytail"], pt)
for o in PHYS.all_objects: o.display_type = "WIRE"; o.hide_render = True

# ---------------------------------------------------------------- 5. test animation: rest, full turn, jump.  Then bake and save
for f, r in ((1, 0), (20, 0), (56, 360), (END, 360)): key(rig_, "root", f, rot=(0, 0, r))
for f, z in ((1, 0), (74, 0), (83, .18), (91, 0), (END, 0)): key(rig_, "root", f, loc=(0, 0, z))
for f, y in ((1, 0), (62, 0), (71, -.07), (76, 0), (91, 0), (96, -.06), (106, 0)): key(rig_, "hips", f, loc=(0, y, 0))
bake(1, END)
for n, o in O.items(): outline(o, .0016)
stage(); camera((0, -6.2, .95), (0, 0, .82), 85); bpy.ops.wm.save_as_mainfile(filepath=OUT); print("\nBUILD OK", OUT)
