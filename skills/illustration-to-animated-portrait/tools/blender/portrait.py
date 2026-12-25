"""portrait.json + cut-out layers -> the animated portrait as a Blender scene:

  blender -b --factory-startup --python-exit-code 1 --python portrait.py -- portrait.json --out renders/name.blend
  blender -b --factory-startup --python-exit-code 1 --python portrait.py -- portrait.json --bare analisis/bare.png        one picture without elements or movement, to compare with the drawing

Then render.py turns the .blend into a video. The format of portrait.json is in references/portrait.md, the values that move in motion.py.

Conventions
  - All positions are pixels of the drawing, x to the right, y down. z is depth in pixels, positive towards the viewer.
  - Points slide along the rays of the camera, so at rest the scene is the drawing, whatever its relief. Depth shows when the camera moves.
  - Every bone rests with its axes on the world axes: "roll 5" means the same for all of them.
  - Layers are drawn in the order of the file. Frame 1 is second 0; in a loop the frame after the last one equals the first.
"""
import argparse, json, math, os, sys
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motion import Motion, TAU

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("spec"); p.add_argument("--out"); p.add_argument("--bare"); a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
if not a.out and not a.bare: p.error("say --out name.blend or --bare picture.png")
SP = json.load(open(a.spec, encoding="utf-8")); ROOT = os.path.dirname(os.path.abspath(a.spec)); here = lambda f: os.path.normpath(os.path.join(ROOT, f))
if "puppet" in SP:                                                       # a character of illustration-to-game-character: its bones, layers, springs and blinks
    f = here(SP["puppet"]); PU = json.load(open(f, encoding="utf-8")); R = PU.get("runtime", {}); base = os.path.dirname(f)
    for q in PU["parts"]: q["image"] = os.path.join(base, q["image"])
    skip = set(SP.get("without", [])); extra = {q["name"]: q for q in SP.get("change_parts", [])}
    SP = {"canvas": PU["canvas"], "springs": R.get("springs", []), "blinks": R.get("blinks", []), "variants": R.get("variants", {}), **SP,
          "bones": {**PU["bones"], **SP.get("bones", {})}, "parts": [{**q, **extra.get(q["name"], {})} for q in PU["parts"] if q["name"] not in skip] + SP.get("parts", [])}
if a.bare:
    for k in ("elements", "tracks", "blinks", "springs", "shapes", "show", "finish", "gaze", "music", "sound", "camera"): SP.pop(k, None)
    SP["seconds"] = 1
W, H = SP["canvas"]; CX, CY = W / 2, H / 2; PPM = 1000.0; CAM = SP.get("camera", {}); DIST = CAM.get("distance", 3.0) * H; FPS = SP.get("fps", 30)
AN = None
if SP.get("music"):
    m = SP["music"]
    if not m.get("analysis") or not os.path.exists(here(m["analysis"])): raise SystemExit(f"\nThe song has not been listened to yet. First:  tools/music.py listen {here(m['file'])} --out {os.path.splitext(here(m.get('analysis') or m['file']))[0]}\nand write that .json as \"analysis\" in \"music\"")
    AN = {**json.load(open(here(m["analysis"]), encoding="utf-8")), "start": m.get("start", 0)}
SECONDS = SP.get("seconds") or (AN["seconds"] - AN["start"] if AN else 12); LOOP = SP.get("loop", AN is None)
M = Motion(SECONDS, FPS, LOOP, AN, SP.get("breath"), SP.get("seed", 1)); N = M.N; FR = np.arange(N + 1) + 1.0
if any("shape" in q for q in SP.get("blinks", [])):                      # the signal "blink", 0 open to 1 closed, for what must follow the lids
    i, q = next((i, q) for i, q in enumerate(SP["blinks"]) if "shape" in q); M.signals["blink"] = np.maximum(M.blinks(q, i)[0], np.clip(M.value(SP.get("shapes", {}).get(q["shape"], 0)), 0, 1))

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = round(FPS); sc.render.fps_base = round(FPS) / FPS; sc.frame_start, sc.frame_end = 1, N
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.engine = "BLENDER_EEVEE"; w = bpy.data.worlds.new("World"); sc.world = w; w.color = (0, 0, 0)
STEP = 1e-4                                                              # distance between the origins of two layers: only decides who is drawn first


def V(x, y, z=0.0):
    k = (DIST - z) / DIST; return Vector(((x - CX) * k / PPM, -z / PPM, (CY - y) * k / PPM))


def world(P, z):
    k = (DIST - z) / DIST; return np.stack([(P[:, 0] - CX) * k / PPM, -z / PPM, (CY - P[:, 1]) * k / PPM], -1)


# ---------------------------------------------------------------- keys
def key(owner, path, index, vals, step=False, tol=1e-6):
    """One key per frame, or just the value if it never changes."""
    vals = np.asarray(vals, float)
    if np.ptp(vals) < tol: return float(vals[0]), False
    ad = owner.animation_data or owner.animation_data_create()
    if not ad.action: ad.action = bpy.data.actions.new(owner.name)
    fc = ad.action.fcurve_ensure_for_datablock(owner, path, index=index); n = len(vals); fc.keyframe_points.add(n); co = np.empty(2 * n, np.float32); co[::2] = FR; co[1::2] = vals
    fc.keyframe_points.foreach_set("co", co); fc.keyframe_points.foreach_set("interpolation", np.full(n, 0 if step else 1, np.int32)); fc.update(); return float(vals[0]), True


class Nodes:
    """Short names to write node trees by hand."""
    def __init__(self, tree): self.t = tree; self.n = tree.nodes; self.L = tree.links.new

    def add(self, kind, **props):
        x = self.n.new(kind)
        for k, v in props.items(): setattr(x, k, v)
        return x

    def put(self, sock, v):
        if v is None: return
        if isinstance(v, bpy.types.NodeSocket): self.L(v, sock)
        else: sock.default_value = v

    def m(self, op, a_, b=None, c=None, clamp=False):
        x = self.add("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, q in enumerate((a_, b, c)): self.put(x.inputs[i], q)
        return x.outputs[0]

    def mul(self, *q):
        r = q[0]
        for k in q[1:]: r = self.m("MULTIPLY", r, k)
        return r

    def sum(self, *q):
        r = q[0]
        for k in q[1:]: r = self.m("ADD", r, k)
        return r

    def xyz(self, x=0., y=0., z=0.):
        n = self.add("ShaderNodeCombineXYZ")
        for i, q in enumerate((x, y, z)): self.put(n.inputs[i], q)
        return n.outputs[0]

    def sep(self, v): n = self.add("ShaderNodeSeparateXYZ"); self.L(v, n.inputs[0]); return n.outputs[0], n.outputs[1], n.outputs[2]

    def smooth(self, x, lo, hi):
        n = self.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); self.put(n.inputs[0], x); self.put(n.inputs[1], lo); self.put(n.inputs[2], hi); return n.outputs[0]

    def value(self, name, vals, step=False):
        """A number that can be keyed: a value of portrait.json, or one number per frame."""
        n = self.add("ShaderNodeValue", name=name, label=name); vals = M.value(vals) if isinstance(vals, (int, float, dict)) else vals
        n.outputs[0].default_value = key(self.t, f'nodes["{name}"].outputs[0].default_value', -1, vals, step)[0]; return n.outputs[0]

    def noise(self, vec, w_, detail=2.0, scale=1.0):
        n = self.add("ShaderNodeTexNoise", noise_dimensions="4D"); self.put(n.inputs["Vector"], vec); self.put(n.inputs["W"], w_); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; return n.outputs[0]


def rgb(c):
    """#rrggbb -> what Blender expects."""
    q = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]; return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in q) + (1.0,)


def group(name, kind, ins=(), outs=()):
    g = bpy.data.node_groups.new(name, kind)
    for n, t in ins: g.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocket" + t)
    for n, t in outs: g.interface.new_socket(n, in_out="OUTPUT", socket_type="NodeSocket" + t)
    k = Nodes(g); return g, k, k.add("NodeGroupInput").outputs if ins else None, k.add("NodeGroupOutput").inputs


# ---------------------------------------------------------------- the clock that all shaders share: an angle that goes round once per loop
CLOCK, k, _, o = group("Clock", "ShaderNodeTree", (), (("Angle", "Float"), ("Turn", "Float"))); q = k.value("turn", M.t / M.T); k.L(k.m("MULTIPLY", q, TAU), o[0]); k.L(q, o[1])


def clock(k): n = k.add("ShaderNodeGroup"); n.node_tree = CLOCK; return n.outputs[0], n.outputs[1]


def evolving(k, x, y, seconds, seed=0.0, detail=1.0):
    """Noise at x, y that changes about once every `seconds` and closes with the loop."""
    ang = clock(k)[0]; r = max(.35, M.T / seconds / TAU); return k.noise(k.xyz(x, y, k.sum(k.mul(k.m("COSINE", ang), r), seed * 13.7)), k.mul(k.m("SINE", ang), r), detail)


def rising(k, x, y, speed, scale, seed=0.0, detail=2.0):
    """Noise that climbs: `speed` in heights per second. The picture is wrapped on a cylinder that turns once per loop."""
    C = max(1.3, speed * M.T); R = C * scale / TAU; th = k.mul(k.m("SUBTRACT", k.m("DIVIDE", y, C), clock(k)[1]), TAU)
    return k.noise(k.xyz(k.sum(k.mul(x, scale), seed * 13.7), k.mul(k.m("COSINE", th), R), k.mul(k.m("SINE", th), R)), seed * 3.1, detail)


# ---------------------------------------------------------------- elements that change the picture of a layer
EL = SP.get("elements", []); FX = {}
SHADER = ("ripple", "scroll", "shine", "brightness"); CARDS = ("glow", "steam", "flame"); KNOWN = SHADER + CARDS + ("light", "wind", "particles", "flipbook")
ALL = [q["name"] for q in SP.get("scenery", [])] + [q["name"] for q in SP["parts"]]; listed = lambda v: [v] if isinstance(v, str) else list(v)
for e in EL:
    if e["type"] not in KNOWN: raise SystemExit(f"unknown element '{e['type']}'; there are {', '.join(KNOWN)}")
    for n in listed(e.get("part", [])) + listed(e.get("parts", [])) + listed(e.get("after", [])):
        if n not in ALL: raise SystemExit(f"element {e['type']}: there is no layer '{n}'; the layers are {', '.join(ALL)}")
    if e["type"] in SHADER + ("wind",):
        if "part" not in e: raise SystemExit(f"element {e['type']} needs \"part\"")
        for n in listed(e["part"]): FX.setdefault(n, []).append(e)


def light_group(i, e):
    g, k, I, O = group(f"Light {i}", "ShaderNodeTree", (("Color", "Color"),), (("Color", "Color"),)); X, Y, Z = k.sep(k.add("ShaderNodeNewGeometry").outputs["Position"]); r = e.get("radius", H * .3) / PPM
    d = k.sum(1.0, k.m("DIVIDE", Y, DIST / PPM)); x = k.m("SUBTRACT", k.m("DIVIDE", X, d), (e["at"][0] - CX) / PPM); y = k.m("SUBTRACT", k.m("DIVIDE", Z, d), (CY - e["at"][1]) / PPM)      # seen from the camera, whatever the depth
    dist = k.m("SQRT", k.sum(k.mul(x, x), k.mul(y, y))); fall = k.m("POWER", k.m("SUBTRACT", 1.0, k.m("DIVIDE", dist, r), clamp=True), 1.6); s = k.mul(fall, k.value("strength", e.get("strength", .5)))
    c = rgb(e.get("color", "#ffcf8a")); v = k.xyz(*[k.sum(1.0, k.mul(s, q)) for q in c[:3]]); n = k.add("ShaderNodeVectorMath", operation="MULTIPLY"); k.L(I[0], n.inputs[0]); k.L(v, n.inputs[1]); k.L(n.outputs[0], O[0]); return g


LIGHTS = [(light_group(i, e), e) for i, e in enumerate(q for q in EL if q["type"] == "light")]
IMG = {}


def image(path):
    if path not in IMG: im = bpy.data.images.load(path); im.alpha_mode = "CHANNEL_PACKED"; IMG[path] = im
    return IMG[path]


def material(part, png, size, opaque):
    """The unlit picture, with its effects. size = pixels of the drawing that the picture covers."""
    m = bpy.data.materials.new(part["name"]); m.node_tree.nodes.clear(); m.use_backface_culling = False; m.surface_render_method = "DITHERED" if opaque else "BLENDED"
    k = Nodes(m.node_tree); uv = k.add("ShaderNodeUVMap", uv_map="UVMap").outputs[0]; u, v, _ = k.sep(uv); du, dv = [], []; ext = "MIRROR" if opaque else "CLIP"
    for i, e in enumerate(FX.get(part["name"], [])):
        if e["type"] == "ripple":                                        # the picture ondulates: water, flames, reflections, heat
            s = e.get("size", 120); sx, sy = s if isinstance(s, list) else (s, s); X, Y = k.mul(u, size[0] / sx), k.mul(v, size[1] / sy); sec = e.get("seconds", 1.5); amt = k.value(f"ripple {i}", e.get("amount", 8)); g = e.get("grow", "all")
            wt = {"up": v, "down": k.m("SUBTRACT", 1.0, v), "right": u, "left": k.m("SUBTRACT", 1.0, u)}.get(g, 1.0); wt = k.m("POWER", wt, 1.4) if g != "all" else wt
            if "mask" in e: t = k.add("ShaderNodeTexImage", image=image(here(e["mask"]))); t.image.colorspace_settings.name = "Non-Color"; k.L(uv, t.inputs[0]); wt = k.mul(wt, t.outputs[0]) if g != "all" else t.outputs[0]
            if e.get("rise"): nz = lambda q: rising(k, X, Y, e["rise"] / sy, 1.0, q + e.get("seed", 0), 1.0)
            else: nz = lambda q: evolving(k, X, Y, sec, q + e.get("seed", 0))
            ax, ay = e.get("axis", [1, .5])
            for lst, q, px, f in ((du, 1, size[0], ax), (dv, 2, size[1], ay)):
                if f: lst.append(k.mul(k.m("SUBTRACT", nz(q), .5), 2 * f / px, amt, wt))
        if e["type"] == "scroll":
            for lst, q in ((du, e.get("times", [1, 0])[0]), (dv, e.get("times", [1, 0])[1])):
                if q: lst.append(k.mul(clock(k)[1], -2.0 * q if e.get("mirror", True) else -1.0 * q)); ext = "MIRROR" if e.get("mirror", True) else "REPEAT"
    t = k.add("ShaderNodeTexImage", image=image(png), extension=ext); k.L(k.xyz(k.sum(u, *du), k.sum(v, *dv)) if du or dv else uv, t.inputs[0]); col, al = t.outputs[0], t.outputs[1]
    for g, e in LIGHTS:
        if part["name"] in e.get("parts", ALL) and part["name"] not in e.get("not", []): n = k.add("ShaderNodeGroup"); n.node_tree = g; k.L(col, n.inputs[0]); col = n.outputs[0]
    gain = None
    for i, e in enumerate(FX.get(part["name"], [])):
        if e["type"] == "brightness": q = k.value(f"brightness {i}", e.get("gain", 1)); gain = k.mul(gain, q) if gain else q
        if e["type"] == "shine":                                         # a band of light that crosses the layer
            every, ln = e.get("every", 5), e.get("length", 1.2); times, _ = M.moments(every, e.get("seed", 5), margin=.3); pos = np.full(N + 1, -9.)
            for q in e.get("at", times): i_ = (M.t >= q) & (M.t <= q + ln); pos[i_] = -.3 + 1.6 * (M.t[i_] - q) / ln
            an = math.radians(e.get("angle", 25)); c, s = math.cos(an), math.sin(an); d = k.m("SUBTRACT", k.sum(k.mul(u, c), k.mul(v, s)), k.value(f"shine {i}", pos)); b = k.m("EXPONENT", k.mul(k.m("POWER", k.m("DIVIDE", d, e.get("width", .1)), 2.0), -1.0)); b = k.mul(b, k.value(f"shine strength {i}", e.get("strength", .5)))
            n = k.add("ShaderNodeVectorMath", operation="MULTIPLY_ADD"); k.L(k.xyz(b, b, b), n.inputs[0]); n.inputs[1].default_value = rgb(e.get("color", "#ffffff"))[:3]; k.L(col, n.inputs[2]); col = n.outputs[0]
    em = k.add("ShaderNodeEmission"); k.L(col, em.inputs[0]); k.put(em.inputs[1], gain); out = k.add("ShaderNodeOutputMaterial")
    if opaque: k.L(em.outputs[0], out.inputs[0]); return m
    if "opacity" in part: al = k.mul(al, k.value("opacity", part["opacity"]))
    if "reveal" in part:                                                 # the layer is uncovered in the order of a grey map, black first: writing, frost, a light that spreads
        q = part["reveal"]; s = q.get("soft", .05); t = k.add("ShaderNodeTexImage", image=image(here(q["map"])), extension="EXTEND"); t.image.colorspace_settings.name = "Non-Color"; k.L(uv, t.inputs[0]); al = k.mul(al, k.smooth(k.m("SUBTRACT", k.mul(k.value("reveal", q["value"]), 1 + s), t.outputs[0]), 0.0, s))
    tr = k.add("ShaderNodeBsdfTransparent"); mx = k.add("ShaderNodeMixShader"); k.L(al, mx.inputs[0]); k.L(tr.outputs[0], mx.inputs[1]); k.L(em.outputs[0], mx.inputs[2]); k.L(mx.outputs[0], out.inputs[0]); return m


# ---------------------------------------------------------------- bones
B = {"_still": {"at": [CX, CY]}, **SP["bones"]}
for n, b in B.items():
    if b.get("parent") and b["parent"] not in B: raise SystemExit(f"bone {n}: its parent {b['parent']} does not exist")
ORDER = []
while len(ORDER) < len(B):
    more = [n for n in B if n not in ORDER and (not B[n].get("parent") or B[n]["parent"] in ORDER)]
    if not more: raise SystemExit("the bones form a circle: " + ", ".join(n for n in B if n not in ORDER))
    ORDER += more
for n in ORDER: b = B[n]; b.setdefault("z", B[b["parent"]].get("z", 0) if b.get("parent") else 0); b.setdefault("to", b["at"])
arm = bpy.data.armatures.new("Bones"); rig = bpy.data.objects.new("Bones", arm); sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
for n in ORDER: b = B[n]; e = arm.edit_bones.new(n); e.head = V(*b["at"], b["z"]); e.tail = e.head + Vector((0, 0, max(20, math.dist(b["at"], b["to"])) / PPM)); e.roll = 0
for n in ORDER:
    if B[n].get("parent"): arm.edit_bones[n].parent = arm.edit_bones[B[n]["parent"]]
bpy.ops.object.mode_set(mode="OBJECT"); arm.display_type = "STICK"; rig.show_in_front = True
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"


# ---------------------------------------------------------------- layers
def alpha(png): im = image(png); w_, h_ = im.size; q = np.empty(w_ * h_ * 4, np.float32); im.pixels.foreach_get(q); return q.reshape(h_, w_, 4)[::-1]


def curve(c, x): c = np.asarray(sorted(c), float); return np.interp(x, c[:, 0], c[:, 1])


def warp(P, src, dst):
    """Moves every point the way the guide curves move: src and dst are lists of polylines from top to bottom."""
    x, y = P[:, 0], P[:, 1]; S = np.stack([curve(c, x) for c in src]); D = np.stack([curve(c, x) for c in dst]); out = y + D[0] - S[0]
    for i in range(len(src) - 1):
        t = (y - S[i]) / np.maximum(S[i + 1] - S[i], 1e-3); out = np.where(y >= S[i], D[i] + np.clip(t, 0, 1) * (D[i + 1] - D[i]) + np.maximum(y - S[i + 1], 0), out)
    return np.stack([x, out], -1)


def depth(part, P):
    z = np.full(len(P), float(part.get("z", 0)))
    for d in part.get("relief", []): r = ((P[:, 0] - d["at"][0]) / d["size"][0]) ** 2 + ((P[:, 1] - d["at"][1]) / d["size"][1]) ** 2; z += d["height"] * np.sqrt(np.maximum(0, 1 - r))
    if "depth" in part:                                                  # map of geometry.py: white = near
        D = alpha(here(part["depth"]))[..., 0]; h_, w_ = D.shape; n, f = part.get("near", 0), part.get("far", -H); x0, y0, x1, y1 = part["_box"]
        z += f + (n - f) * D[np.clip(((P[:, 1] - y0) / (y1 - y0) * h_).astype(int), 0, h_ - 1), np.clip(((P[:, 0] - x0) / (x1 - x0) * w_).astype(int), 0, w_ - 1)]
    return z


def weights(part, P):
    names = part.get("bones") or ["_still"]; W_ = np.zeros((len(P), len(names))); pw = part.get("sharp", 4)
    for n in names:
        if n not in B: raise SystemExit(f"layer {part['name']}: there is no bone {n}")
    if len(names) == 1: W_[:] = 1; return names, W_
    for i, n in enumerate(names):
        s, e = np.asarray(B[n]["at"], float), np.asarray(B[n]["to"], float); d = e - s; L = d @ d
        t = np.clip((P - s) @ d / L, 0, 1) if L > 1 else np.zeros(len(P)); W_[:, i] = (part.get("pull", {}).get(n, 1) / (np.linalg.norm(P - (s + t[:, None] * d), axis=1) + 8)) ** pw
    k = min(4, len(names)); cut = np.sort(W_, 1)[:, -k][:, None]; W_ = np.where(W_ >= cut, W_, 0); W_ /= W_.sum(1, keepdims=True); W_[W_ < .01] = 0; return names, W_ / W_.sum(1, keepdims=True)


OBS, RANK = {}, {}


def sheet(name, part, order, mat, P, z, uv, quads, keys=None, far=False):
    """A mesh bound to the bones. Its origin only says when it is drawn: scenery by its distance, the character by the order of its layers."""
    y0 = (-float(np.mean(z)) / PPM if far else 0) - order * STEP; X = world(P, z); X[:, 1] -= y0
    me = bpy.data.meshes.new(name); me.from_pydata(X.tolist(), [], [[int(i) for i in q] for q in quads]); lay = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    lay.data.foreach_set("uv", np.stack([uv[li, 0], 1 - uv[li, 1]], -1).astype(np.float32).ravel()); me.materials.append(mat); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.location.y = y0; ob.parent = rig
    if keys:
        ob.shape_key_add(name="Basis")
        for n, q in keys.items(): Y = world(q, z); Y[:, 1] -= y0; s = ob.shape_key_add(name=n); s.data.foreach_set("co", Y.astype(np.float32).ravel()); s.value = 0
    names, Wt = weights(part, P)
    for i, n in enumerate(names):
        g = ob.vertex_groups.new(name=n)
        for v in np.flatnonzero(Wt[:, i] > 0): g.add([int(v)], float(Wt[v, i]), "REPLACE")
    for i, e in enumerate(q for q in FX.get(name, []) if q["type"] == "wind"): wind(ob, e, P, i)
    if names != ["_still"]: ob.modifiers.new("Bones", "ARMATURE").object = rig
    OBS[name] = ob; return ob


def wind(ob, e, P, i):
    """A wave that runs from the fixed end (from) to the loose end (to): cloth, plants, ribbons. Before the bones."""
    f, t = np.asarray(e["from"], float), np.asarray(e["to"], float); d = t - f; s = np.clip((P - f) @ d / (d @ d), 0, 1); at = {f"w{i}": s ** e.get("bend", 1.4), f"s{i}": s}
    for n, v in at.items(): q = ob.data.attributes.new(n, "FLOAT", "POINT"); q.data.foreach_set("value", v.astype(np.float32))
    g, k, I, O = group(f"Wind {ob.name} {i}", "GeometryNodeTree", (("Geometry", "Geometry"),), (("Geometry", "Geometry"),)); named = lambda n: next(o for o in k_named(k, n) if o.enabled)
    c = M.cycles(e.get("seconds", 3)); ph = k.sum(k.mul(k.value("turn", M.t / M.T), TAU), 0.0); s_, w_ = named(f"s{i}"), named(f"w{i}"); wv = e.get("waves", .8); sd = e.get("seed", i) * 1.7
    osc = lambda n, q, z: k.m("SINE", k.sum(k.mul(ph, float(n)), k.mul(s_, -TAU * wv * q), z)); amt = k.mul(w_, k.value("amount", e.get("amount", 10)), 1 / PPM)
    x = k.sum(osc(c, 1, sd), k.mul(osc(2 * c + 1, 1.8, sd + 2), .35)); y = k.sum(osc(c, 1, sd + 1.3), k.mul(osc(2 * c, 1.5, sd), .3)); ax, ay = e.get("axis", [1, .3]); sp = k.add("GeometryNodeSetPosition"); k.L(I[0], sp.inputs["Geometry"])
    k.L(k.xyz(k.mul(x, amt, float(ax)), k.mul(y, amt, -.5), k.mul(y, amt, float(ay))), sp.inputs["Offset"]); k.L(sp.outputs[0], O[0]); ob.modifiers.new(f"Wind {i}", "NODES").node_group = g


def k_named(k, n): x = k.add("GeometryNodeInputNamedAttribute", data_type="FLOAT"); x.inputs["Name"].default_value = n; return x.outputs


def build(order, part, far=False):
    png = here(part["image"]); j = os.path.splitext(png)[0] + ".json"; im = image(png)
    if "box" in part: d = {"src": [W, H], "box": part["box"]}
    elif os.path.exists(j): d = json.load(open(j))
    else: d = {"src": list(im.size), "box": [0, 0, *im.size]}
    sx = W / d["src"][0]; x0, y0, x1, y1 = [q * sx for q in d["box"]]; dx, dy = part.get("move", [0, 0]); x0, x1, y0, y1 = x0 + dx, x1 + dx, y0 + dy, y1 + dy; part["_box"] = (x0, y0, x1, y1); A = alpha(png)[..., 3]; h_, w_ = A.shape
    whole = far and x0 <= 1 and y0 <= 1 and x1 >= W - 1 and y1 >= H - 1 and A.min() > .98; e = part.get("margin", .08) if whole else 0      # a background goes on past the edges, mirrored, for when the camera moves
    c = part.get("cell", 60 if far else 40); nx, ny = max(1, round((x1 - x0) * (1 + 2 * e) / c)), max(1, round((y1 - y0) * (1 + 2 * e) / c)); gx, gy = np.linspace(-e, 1 + e, nx + 1), np.linspace(-e, 1 + e, ny + 1); keep = np.ones((ny, nx), bool)
    if not whole:
        for r in range(ny):
            for q in range(nx): keep[r, q] = A[max(0, int(gy[r] * h_) - 2):int(gy[r + 1] * h_) + 3, max(0, int(gx[q] * w_) - 2):int(gx[q + 1] * w_) + 3].max() > .02
    U, Vv = np.meshgrid(gx, gy); idx = -np.ones(U.size, int); quads = np.asarray([(r * (nx + 1) + q, (r + 1) * (nx + 1) + q, (r + 1) * (nx + 1) + q + 1, r * (nx + 1) + q + 1) for r in range(ny) for q in range(nx) if keep[r, q]])
    used = np.unique(quads); idx[used] = np.arange(len(used)); uv = np.stack([U.ravel()[used], Vv.ravel()[used]], -1); P = np.stack([x0 + uv[:, 0] * (x1 - x0), y0 + uv[:, 1] * (y1 - y0)], -1); quads = idx[quads]; keys = {}
    G = d.get("grid"); at = lambda q: np.asarray(q, float).reshape(-1, 2) * sx + [dx, dy]
    if G: ny, nx = np.asarray(G["drawn"]).shape[:2]; uv = (at(G["drawn"]) - [x0, y0]) / [x1 - x0, y1 - y0]; P = at(G["rest"]); quads = [(r * nx + q, (r + 1) * nx + q, (r + 1) * nx + q + 1, r * nx + q + 1) for r in range(ny - 1) for q in range(nx - 1)]; keys = {n: at(q) for n, q in G["shapes"].items()}      # mouth.py brings its own mesh
    z = depth(part, P); rest = P
    for n, m in part.get("shapes", {}).items():                          # {"from": curves, "to": curves, "drawn": 0|1}: which end is the drawing
        q = warp(P, m["from"], m["to"]) if m.get("drawn", 0) == 0 else warp(P, m["to"], m["from"])
        if m.get("drawn", 0): rest, keys[n] = q, P
        else: keys[n] = q
    RANK[part["name"]] = order; return sheet(part["name"], part, order, material(part, png, (x1 - x0, y1 - y0), whole), rest, z, uv, quads, keys, far)


for i, q in enumerate(SP.get("scenery", [])): q.setdefault("z", -H * 1.2 if "depth" not in q else 0); build(10 * i - 1000, q, True)
for i, q in enumerate(SP["parts"]): build(10 * i, q)


# ---------------------------------------------------------------- drawn frames that take turns, and pictures that appear
def visible(ob, on): on = np.asarray(on); [key(ob, h, -1, (~on).astype(float), True) if np.ptp(on.astype(int)) else setattr(ob, h, not bool(on[0])) for h in ("hide_render", "hide_viewport")]


for e in (q for q in EL if q["type"] == "flipbook"):
    n = len(e["parts"]); c = M.cycles(e.get("every", .12) * n); i = np.floor(M.t / M.T * c * n + 1e-6).astype(int) % n
    for q, name in enumerate(e["parts"]): visible(OBS[name], i == q)


# ---------------------------------------------------------------- cards: glow, steam, flame
def card(i, e):
    kind = e["type"]; after = e.get("after", ALL[-1]); far = after in [q["name"] for q in SP.get("scenery", [])]; m = bpy.data.materials.new(f"{kind} {i}"); m.node_tree.nodes.clear(); m.surface_render_method = "BLENDED"; k = Nodes(m.node_tree)
    x, y = e["at"]; sz = e.get("size", H * .2); w_, h_ = sz if isinstance(sz, list) else (sz, sz); box = (x - w_ / 2, y - h_ / 2, x + w_ / 2, y + h_ / 2) if kind == "glow" else (x - w_ / 2, y - h_, x + w_ / 2, y)
    u, v, _ = k.sep(k.add("ShaderNodeUVMap", uv_map="UVMap").outputs[0]); u = k.m("SUBTRACT", u, .5); seed = e.get("seed", i) + .5; add = False
    if kind == "glow":
        d = k.mul(k.m("SQRT", k.sum(k.mul(u, u), k.mul(k.m("SUBTRACT", v, .5), k.m("SUBTRACT", v, .5)))), 2.0); f = k.m("SUBTRACT", 1.0, d, clamp=True); al = k.mul(k.m("POWER", f, e.get("fall", 2.2)), k.value("strength", e.get("strength", .6))); col = rgb(e.get("color", "#ffd79a")); add = True
    elif kind == "steam":
        sp = e.get("speed", .16); push = k.mul(k.m("SUBTRACT", rising(k, 0.0, v, sp, 1.6, seed + 5, 1.0), .5), v, e.get("sway", .9)); wide = k.sum(e.get("narrow", .1), k.mul(v, .3)); q = k.m("DIVIDE", k.m("SUBTRACT", u, push), wide)
        n = rising(k, k.mul(q, .5), v, sp, 2.6, seed, 2.0); thread = k.smooth(k.m("SUBTRACT", 1.0, k.mul(k.m("ABSOLUTE", k.m("SUBTRACT", n, .5)), 5.0)), .15, 1.0); body = k.m("EXPONENT", k.mul(q, q, -1.6))
        al = k.mul(body, k.sum(.25, k.mul(thread, .75)), k.smooth(v, 0.0, .14), k.m("SUBTRACT", 1.0, k.smooth(v, .3, .97)), k.m("SUBTRACT", 1.0, k.smooth(k.m("ABSOLUTE", u), .34, .5)), k.value("strength", e.get("strength", .5))); col = rgb(e.get("color", "#ffffff"))
    else:                                                                # flame of a candle or a lamp
        sp = e.get("speed", 1.6); q = k.sum(u, k.mul(k.m("SUBTRACT", rising(k, 0.0, v, sp, 1.3, seed, 1.0), .5), k.m("POWER", v, 1.3), e.get("sway", .55))); st = k.value("strength", e.get("strength", 1)); top = k.m("DIVIDE", v, k.m("MAXIMUM", st, .05))
        wide = k.mul(k.m("POWER", k.m("SUBTRACT", 1.0, top, clamp=True), .75), k.m("POWER", k.sum(top, .06), .42), .62); body = k.m("SUBTRACT", 1.0, k.m("DIVIDE", k.m("ABSOLUTE", q), k.m("MAXIMUM", wide, 1e-3)), clamp=True)
        r = k.add("ShaderNodeValToRGB"); c = r.color_ramp; hue = e.get("colors", ["#e8501a", "#ffb43c", "#fff3c4"]); c.elements[0].position = .02; c.elements[0].color = rgb(hue[0]); c.elements[1].position = .3; c.elements[1].color = rgb(hue[1]); c.elements.new(.62).color = rgb(hue[2]); k.L(body, r.inputs[0]); col = r.outputs[0]; al = k.smooth(body, .0, .22)
    em = k.add("ShaderNodeEmission"); k.put(em.inputs[0], col); tr = k.add("ShaderNodeBsdfTransparent"); out = k.add("ShaderNodeOutputMaterial")
    if add: k.L(al, em.inputs[1]); mx = k.add("ShaderNodeAddShader"); k.L(tr.outputs[0], mx.inputs[0]); k.L(em.outputs[0], mx.inputs[1])
    else: mx = k.add("ShaderNodeMixShader"); k.L(al, mx.inputs[0]); k.L(tr.outputs[0], mx.inputs[1]); k.L(em.outputs[0], mx.inputs[2])
    k.L(mx.outputs[0], out.inputs[0]); uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float); P = np.array([[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]], float)
    if e.get("angle"): t = np.radians(e["angle"]); o = np.array([x, y], float); P = o + (P - o) @ np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])      # clockwise, around the point it leaves from
    src = next(q for q in SP.get("scenery", []) + SP["parts"] if q["name"] == after); z = e.get("z", src.get("z", 0)); sheet(f"{kind} {i}", {"name": f"{kind} {i}", "bones": [e["bone"]] if "bone" in e else None}, RANK[after] + 1 + i * .1, m, P, np.full(4, float(z)), uv, [(0, 3, 2, 1)], None, far)


# ---------------------------------------------------------------- particles: everything about each one comes from its number and its age, so the loop closes
def stamp(shape):
    n = 128; q = np.linspace(-1, 1, n); X, Y = np.meshgrid(q, q); r = np.hypot(X, Y); s = lambda v, a_, b_: ease_(np.clip((v - a_) / (b_ - a_), 0, 1)); shade = np.ones_like(r)
    if shape == "snow": al = s(1 - r, 0, .75)
    elif shape == "dot": al = s(1 - r, 0, .25)
    elif shape == "rain": al = np.clip(1 - np.abs(X), 0, 1) ** 1.2 * s(1 - np.abs(Y), 0, .7)
    elif shape == "spark": al = np.clip(np.exp(-r * r * 30) + .35 * (1 - r).clip(0) ** 2, 0, 1)
    elif shape == "star": al = np.clip(np.exp(-np.abs(X * Y) * 60 - r * r * 4) * s(1 - r, 0, .5) + np.exp(-r * r * 60), 0, 1)
    elif shape == "petal": e_ = .55 * np.sin(np.pi * np.clip((Y + 1) / 2, 0, 1) ** .8) ** .8; notch = np.clip(.16 - np.abs(X), 0, 1) * 1.6; al = s((e_ - np.abs(X)) * 14, 0, 1) * (Y > -1 + notch) * (Y < .98); shade = .82 + .18 * np.clip(Y + .5, 0, 1) - .1 * np.exp(-(X / .05) ** 2)
    elif shape == "heart": x_, y_ = X * 1.25, -Y * 1.25 + .12; al = s(-((x_ * x_ + y_ * y_ - 1) ** 3 - x_ * x_ * y_ ** 3) * 12, 0, 1)
    elif shape == "leaf": e_ = .42 * np.sin(np.pi * np.clip((Y + 1) / 2, 0, 1)); al = s((e_ - np.abs(X)) * 14, 0, 1); shade = 1 - .25 * np.exp(-(X / .035) ** 2)
    else: raise SystemExit(f"unknown particle '{shape}'; there are dot, snow, rain, petal, leaf, spark, star, heart, or \"image\": your own PNG")
    im = bpy.data.images.new(f"stamp {shape}", n, n, alpha=True); im.pixels.foreach_set(np.stack([shade, shade, shade, al], -1)[::-1].astype(np.float32).ravel()); im.alpha_mode = "CHANNEL_PACKED"; im.pack(); return im


def ease_(u): return u * u * (3 - 2 * u)


SHAPES = {"petal": dict(size=[22, 40], life=9, velocity=[55, 95], sway=[45, 4], spin=60, tumble=1.4, colors=["#ffc4d6", "#ffe3ec"]), "leaf": dict(size=[30, 55], life=9, velocity=[60, 110], sway=[60, 4], spin=70, tumble=1.2, colors=["#d98a3a", "#b5552b"]),
          "snow": dict(size=[8, 22], life=10, velocity=[10, 90], sway=[25, 5], colors=["#ffffff", "#e6f0ff"]), "rain": dict(size=[60, 110], life=1.1, velocity=[-60, 1500], aspect=.03, colors=["#dfe9f5", "#ffffff"], opacity=.45), "dot": dict(size=[5, 14], life=8, velocity=[6, -10], sway=[30, 6], colors=["#fff6dc", "#ffffff"], opacity=.6),
          "spark": dict(size=[8, 18], life=3, velocity=[0, -160], sway=[25, 1.5], add=True, colors=["#ffb347", "#ff7a2f"]), "star": dict(size=[14, 40], life=2.5, velocity=[0, 0], add=True, colors=["#ffffff", "#fff2c2"]), "heart": dict(size=[20, 42], life=5, velocity=[0, -110], sway=[25, 3], colors=["#ff7f9f", "#ffb0c4"])}


def particles(i, e):
    e = {**SHAPES.get(e.get("shape", "dot"), {}), **e}; name = f"particles {i}"; count = int(e.get("count", 40)); life = e.get("life", 8); im = image(here(e["image"])) if "image" in e else stamp(e.get("shape", "dot")); add = e.get("add", False)
    m = bpy.data.materials.new(name); m.node_tree.nodes.clear(); m.surface_render_method = "BLENDED"; m.use_backface_culling = False; k = Nodes(m.node_tree); at = lambda n: k.add("ShaderNodeAttribute", attribute_type="INSTANCER", attribute_name=n).outputs["Fac"]
    t = k.add("ShaderNodeTexImage", image=im); mix = k.add("ShaderNodeMix", data_type="RGBA"); k.L(at("hue"), mix.inputs[0]); c = e.get("colors", ["#ffffff", "#ffffff"]); mix.inputs[6].default_value = rgb(c[0]); mix.inputs[7].default_value = rgb(c[-1]); mu = k.add("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); mu.inputs[0].default_value = 1; k.L(t.outputs[0], mu.inputs[6]); k.L(mix.outputs[2], mu.inputs[7])
    al = k.mul(t.outputs[1], at("fade"), k.value("opacity", e.get("opacity", .9))); em = k.add("ShaderNodeEmission"); k.L(mu.outputs[2], em.inputs[0]); tr = k.add("ShaderNodeBsdfTransparent"); out = k.add("ShaderNodeOutputMaterial")
    if add: k.L(al, em.inputs[1]); sh = k.add("ShaderNodeAddShader"); k.L(tr.outputs[0], sh.inputs[0]); k.L(em.outputs[0], sh.inputs[1])
    else: sh = k.add("ShaderNodeMixShader"); k.L(al, sh.inputs[0]); k.L(tr.outputs[0], sh.inputs[1]); k.L(em.outputs[0], sh.inputs[2])
    k.L(sh.outputs[0], out.inputs[0]); q = bpy.data.meshes.new(name + " quad"); asp = e.get("aspect", im.size[0] / im.size[1]); q.from_pydata([(-asp / 2, 0, -.5), (asp / 2, 0, -.5), (asp / 2, 0, .5), (-asp / 2, 0, .5)], [], [(0, 1, 2, 3)]); q.uv_layers.new(name="UVMap").data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); q.materials.append(m)
    quad = bpy.data.objects.new(name + " quad", q); sc.collection.objects.link(quad); quad.hide_render = True; quad.location = (0, 50, 0); quad.display_type = "BOUNDS"

    g, k, I, O = group(name, "GeometryNodeTree", (("Geometry", "Geometry"),), (("Geometry", "Geometry"),)); turn, turns = M.clock(life, e.get("speed")); idx = k.add("GeometryNodeInputIndex").outputs[0]; sd = int(e.get("seed", i + 1)) * 40
    pick = lambda socks, n: next(s for s in socks if s.name == n and s.enabled)
    def rnd(s, ident, lo=0., hi=1.):
        r = k.add("FunctionNodeRandomValue", data_type="FLOAT"); k.put(pick(r.inputs, "Min"), float(lo)); k.put(pick(r.inputs, "Max"), float(hi)); k.L(ident, pick(r.inputs, "ID")); pick(r.inputs, "Seed").default_value = sd + s; return next(o for o in r.outputs if o.enabled)
    ph = k.sum(k.value("age", turn), rnd(0, idx)); u = k.m("FRACT", ph); born = k.m("MODULO", k.m("FLOOR", ph), float(turns)); who = k.sum(k.mul(born, float(count)), idx); R_ = lambda s, lo=0., hi=1.: rnd(s, who, lo, hi)      # each life is a different one
    x0, y0, x1, y1 = e.get("area", [-.1 * W, -.1 * H, 1.1 * W, 1.1 * H]); vx, vy = e.get("velocity", [0, 0]); z0, z1 = e.get("z", [150, 500]); sw, sec = e.get("sway", [0, 1]); vary = R_(1, 1 - e.get("vary", .3), 1 + e.get("vary", .3)); age = k.mul(u, life, vary)
    wave = lambda s: k.mul(k.m("SINE", k.mul(TAU, k.sum(k.mul(u, life / sec), R_(s)))), sw); z = R_(4, z0, z1); X = k.sum(R_(2, x0, x1), k.mul(age, float(vx)), wave(5)); Y = k.sum(R_(3, y0, y1), k.mul(age, float(vy)), k.mul(wave(6), .4)); per = k.m("SUBTRACT", 1.0, k.m("DIVIDE", z, DIST))
    pos = k.xyz(k.mul(k.m("SUBTRACT", X, CX), per, 1 / PPM), k.mul(z, -1 / PPM), k.mul(k.m("SUBTRACT", CY, Y), per, 1 / PPM)); a_ = e.get("fade", .15); fade = k.mul(k.smooth(u, 0.0, a_), k.m("SUBTRACT", 1.0, k.smooth(u, 1 - a_, 1.0)), k.m("MULTIPLY", k.m("SUBTRACT", k.value("amount", e.get("amount", 1.1)), rnd(7, idx)), 10.0, clamp=True))
    pt = k.add("GeometryNodePoints"); pt.inputs["Count"].default_value = count; k.L(pos, pt.inputs["Position"]); geo = pt.outputs[0]
    for n, v in (("fade", fade), ("hue", R_(8))): s = k.add("GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT"); k.L(geo, s.inputs["Geometry"]); s.inputs["Name"].default_value = n; k.L(v, pick(s.inputs, "Value")); geo = s.outputs[0]
    spin = k.sum(k.mul(R_(9), TAU if e.get("spin") else 0.0), k.mul(age, R_(10, -1, 1), math.radians(e.get("spin", 0)))); lean = math.atan2(vx, vy) if e.get("shape") == "rain" else 0.0; tb = e.get("tumble", 0); flip = k.mul(TAU, k.sum(k.mul(u, float(tb)), R_(11))) if tb else 0.0
    eu = k.add("FunctionNodeEulerToRotation"); k.L(k.xyz(flip, k.sum(spin, lean), k.mul(flip, .6) if tb else 0.0), eu.inputs[0]); oi = k.add("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = quad; oi.inputs["As Instance"].default_value = True
    ins = k.add("GeometryNodeInstanceOnPoints"); k.L(geo, ins.inputs["Points"]); k.L(oi.outputs["Geometry"], ins.inputs["Instance"]); k.L(eu.outputs[0], ins.inputs["Rotation"]); s = k.mul(R_(12, *e.get("size", [10, 20])), per, 1 / PPM); k.L(k.xyz(s, s, s), ins.inputs["Scale"]); k.L(ins.outputs[0], O[0])
    ob = bpy.data.objects.new(name, bpy.data.meshes.new(name)); sc.collection.objects.link(ob); ob.modifiers.new("Particles", "NODES").node_group = g; OBS[name] = ob


for i, e in enumerate(EL):
    if e["type"] in CARDS: card(i, e)
    if e["type"] == "particles": particles(i, e)

# ---------------------------------------------------------------- movement of the bones
tracks = {}
for tr in SP.get("tracks", []):
    bad = set(tr) - {"bone", "x", "y", "z", "roll", "yaw", "pitch", "sx", "sy", "note"}
    if bad: raise SystemExit(f"track of {tr['bone']}: unknown channel {', '.join(sorted(bad))}")
    for n in listed(tr["bone"]):
        if n not in B: raise SystemExit(f"tracks: there is no bone {n}")
        tracks.setdefault(n, []).append(tr)
eyelids = []
for i, b in enumerate(SP.get("blinks", [])): eyelids.append((b, *M.blinks(b, i)))
CH = {n: {c: sum((M.value(tr[c]) for tr in tracks.get(n, []) if c in tr), np.zeros(N + 1)) for c in ("x", "y", "z", "roll", "yaw", "pitch")} for n in ORDER}; SCALE = {n: [np.prod([M.value(tr[c]) for tr in tracks.get(n, []) if c in tr] or [np.ones(N + 1)], 0) for c in ("sx", "sy")] for n in ORDER}
if "gaze" in SP:
    g = SP["gaze"]; gx, gy = M.gaze(g, eyelids[0][2] if eyelids else ())
    for n in g["bones"]: CH[n]["x"] = CH[n]["x"] + gx * g.get("x", 6); CH[n]["y"] = CH[n]["y"] + gy * g.get("y", 3)
HIDE = 1e-3; VAR = SP.get("variants", {}); shown = {g: [np.full(N + 1, i == 0) for i, _ in enumerate(v)] for g, v in VAR.items()}
for g, want in SP.get("show", {}).items():                               # {"eyes": "happy"} or {"eyes": [[0, "open"], [3, "happy"]]}
    names = list(VAR[g]); want = [[0, want]] if isinstance(want, str) else want; now = np.array([[n for s, n in want if s <= q + 1e-6][-1] for q in M.t]); shown[g] = [now == n for n in names]
for b, lid, _ in eyelids:
    if "variant" in b: names = list(VAR[b["variant"]]); shut = lid > .5; shown[b["variant"]] = [np.where(shut, n == b["to"], s) for n, s in zip(names, shown[b["variant"]])]
STEPS = {n: np.where(on, 1, HIDE) for g, v in VAR.items() for n, on in zip(v.values(), shown[g])}

Q = {n: [Euler((math.radians(p_), math.radians(y_), math.radians(-r_)), "ZYX").to_quaternion() for r_, y_, p_ in zip(CH[n]["roll"], CH[n]["yaw"], CH[n]["pitch"])] for n in ORDER if any(np.ptp(CH[n][c]) or CH[n][c][0] for c in ("roll", "yaw", "pitch"))}      # roll + = clockwise, yaw + = to the right of the picture, pitch + = nods down
REST = {n: (lambda v: Vector((v.x, v.z, -v.y)))(V(*B[n]["at"], B[n]["z"])) for n in ORDER}      # in the axes of the bones: x right, y up, z to the viewer

# ---------------------------------------------------------------- springs: hair, ribbons, earrings. Played until a loop repeats itself, then written down
LINK = {}; WIND = SP.get("wind", {}); air = M.value(WIND.get("strength", 1)); gust = M.noise(WIND.get("seconds", 3.2), 11) + .5 * M.noise(WIND.get("seconds", 3.2) * .45, 12); moved = 0
for s in SP.get("springs", []):
    push = sum((amt * M.signal(sig) for sig, amt in s.get("kick", [])), np.zeros(N + 1))
    for i, n in enumerate(s["bones"]):
        if n not in B: raise SystemExit(f"springs: there is no bone {n}")
        ax = REST[s["bones"][i + 1]] - REST[n] if i + 1 < len(s["bones"]) else Vector((s["tip"][0], -s["tip"][1], 0)) / PPM; LINK[n] = dict(s=s, ax=ax, len=ax.length, dir=ax.normalized(), push=push, pos=None, old=None)
if LINK:
    need = set()
    for n in LINK:
        while n: need.add(n); n = B[n].get("parent")
    path = [n for n in ORDER if n in need]; off = {n: REST[n] - (REST[B[n]["parent"]] if B[n].get("parent") else Vector()) for n in path}; one = Quaternion(); out = {n: [None] * (N + 1) for n in LINK}; sub = max(1, math.ceil(60 / FPS)); h = 1 / FPS / sub
    scales = {n: bool(np.ptp(SCALE[n][0]) or np.ptp(SCALE[n][1]) or SCALE[n][0][0] != 1 or SCALE[n][1][0] != 1) for n in path}

    def play(f):
        """One frame: the pose of the parents, then every link follows with its own weight."""
        W_ = {}
        for n in path:
            c = CH[n]; T_ = Matrix.Translation(off[n] + Vector((c["x"][f], -c["y"][f], c["z"][f])) / PPM); q = Q[n][f] if n in Q else one; par = B[n].get("parent"); Mx = (W_[par] @ T_ if par else T_)
            if n in LINK:
                l = LINK[n]; s = l["s"]; head = Mx.to_translation(); base = Mx.to_quaternion() @ q; aim = base @ l["dir"]; L = l["len"] * Mx.to_scale().x; goal = head + aim * L
                if l["pos"] is None: l["pos"] = goal.copy(); l["old"] = goal.copy()
                st, dr = s.get("stiffness", 60), math.exp(-s.get("drag", 6) * h); fr = (f - head.x * PPM / W * .35 * FPS) % N if LOOP else min(max(f - head.x * PPM / W * .35 * FPS, 0), N); g0 = int(fr); gu = gust[g0] + (gust[min(g0 + 1, N)] - gust[g0]) * (fr - g0)
                acc = air[f] * s.get("wind", 0) * gu * L + math.tan(math.radians(l["push"][f])) * st * L; mx = math.radians(s.get("limit", 25))
                for _ in range(sub):
                    v = (l["pos"] - l["old"]) * dr; l["old"] = l["pos"].copy(); p_ = l["pos"] + v + (goal - l["pos"]) * (st * h * h); p_.x += acc * h * h; p_.y -= s.get("gravity", 0) * L * h * h; d = (p_ - head).normalized(); an = d.angle(aim, 0)
                    if an > mx: d = d.lerp(aim, 1 - mx / an).normalized()
                    l["pos"] = head + d * L
                q = q @ l["dir"].rotation_difference(base.inverted() @ d); out[n][f] = q
            Mx = Mx @ q.to_matrix().to_4x4()
            if scales[n]: Mx = Mx @ Matrix.Diagonal((SCALE[n][0][f], SCALE[n][1][f], max(SCALE[n][0][f], SCALE[n][1][f]), 1))
            W_[n] = Mx

    for _ in range(round(2 * FPS)): play(0) if not LOOP else None
    for lap in range(12 if LOOP else 1):
        was = {n: out[n][0] for n in LINK}
        for f in range(N if LOOP else N + 1): play(f)
        moved = max((math.degrees(was[n].rotation_difference(out[n][0]).angle) for n in LINK), default=0) if lap else 9
        if LOOP and moved < .004: break
    if LOOP:
        for n in LINK: out[n][N] = out[n][0]
    Q.update(out)

for n in ORDER:
    pb = rig.pose.bones[n]; pt = f'pose.bones["{n}"].'
    pb.location = [key(rig, pt + "location", i, v / PPM, tol=1e-8)[0] for i, v in enumerate((CH[n]["x"], -CH[n]["y"], CH[n]["z"]))]
    if n in Q:
        q = Q[n]
        for i in range(1, N + 1):
            if q[i].dot(q[i - 1]) < 0: q[i] = -q[i]
        pb.rotation_quaternion = [key(rig, pt + "rotation_quaternion", i, [x[i] for x in q], tol=1e-9)[0] for i in range(4)]
    sx, sy = SCALE[n]; st = STEPS.get(n, 1.0); pb.scale = [key(rig, pt + "scale", i, v * st, step=n in STEPS)[0] for i, v in enumerate((sx, sy, np.maximum(sx, sy)))]

# ---------------------------------------------------------------- blend shapes: eyelids, mouth
want = {n: M.value(v) for n, v in SP.get("shapes", {}).items()}
for b, lid, _ in eyelids:
    if "shape" in b: want[b["shape"]] = np.maximum(want.get(b["shape"], 0), lid)
have = {n for o in OBS.values() if o.type == "MESH" and o.data.shape_keys for n in o.data.shape_keys.key_blocks.keys()}
for n, v in want.items():
    if n not in have: raise SystemExit(f"no layer has the blend shape '{n}'; there are {', '.join(sorted(have - {'Basis'})) or 'none'}")
    for o in OBS.values():
        sk = o.data.shape_keys if o.type == "MESH" else None
        if sk and n in sk.key_blocks: sk.key_blocks[n].value = key(sk, f'key_blocks["{n}"].value', -1, np.clip(v, 0, 1))[0]

# ---------------------------------------------------------------- camera: slides without turning, so the character stays and the background moves behind it
cd = bpy.data.cameras.new("Camera"); cam = bpy.data.objects.new("Camera", cd); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_euler = (math.pi / 2, 0, 0); cd.sensor_fit = "VERTICAL"; cd.sensor_height = 24; cd.clip_start = .05; cd.clip_end = 1000
x, y, zoom = M.value(CAM.get("x", 0)), M.value(CAM.get("y", 0)), M.value(CAM.get("zoom", 1)); fx, fy = CAM.get("focus", [CX, CY]); vx, vy = fx + (CX - fx) / zoom - CX, fy + (CY - fy) / zoom - CY
cam.location = [key(cam, "location", 0, x / PPM, tol=1e-8)[0], -DIST / PPM, key(cam, "location", 2, -y / PPM, tol=1e-8)[0]]; cd.lens = key(cd, "lens", -1, 24 * DIST * zoom / H)[0]
cd.shift_x = key(cd, "shift_x", -1, (vx - x) * zoom / H, tol=1e-8)[0]; cd.shift_y = key(cd, "shift_y", -1, (y - vy) * zoom / H, tol=1e-8)[0]
r = sc.render; r.resolution_x, r.resolution_y = [round(q / 2) * 2 for q in (W, H)]; r.resolution_percentage = 100; r.film_transparent = False; sc.eevee.taa_render_samples = 8; sc.eevee.use_raytracing = False; r.dither_intensity = 1.0

# ---------------------------------------------------------------- finish, only if asked: any of these moves the picture away from the drawing
F = SP.get("finish", {})
if F.get("glow") or F.get("vignette"):
    g = bpy.data.node_groups.new("Finish", "CompositorNodeTree"); sc.compositing_node_group = g; r.use_compositing = True; g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); k = Nodes(g); c = k.add("CompositorNodeRLayers").outputs["Image"]; o = k.add("NodeGroupOutput")
    if F.get("glow"):
        b = k.add("CompositorNodeGlare"); k.L(c, b.inputs["Image"]); c = b.outputs["Image"]
        for n, v in dict(Type="Bloom", Quality="High", Threshold=F.get("threshold", .85), Size=.6).items(): b.inputs[n].default_value = v
        k.put(b.inputs["Strength"], k.value("glow", F["glow"]))
    if F.get("vignette"):
        e = k.add("CompositorNodeEllipseMask"); e.inputs["Size"].default_value = (1.0, 1.0); b = k.add("CompositorNodeBlur"); b.inputs["Size"].default_value = (W * .3, W * .3); k.L(e.outputs[0], b.inputs["Image"]); mr = k.add("ShaderNodeMapRange"); k.L(b.outputs[0], mr.inputs[0]); k.put(mr.inputs[3], k.m("SUBTRACT", 1.0, k.value("vignette", F["vignette"])))
        mr.inputs[4].default_value = 1.0; mu = k.add("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); mu.inputs[0].default_value = 1; k.L(c, mu.inputs[6]); k.L(mr.outputs[0], mu.inputs[7]); c = mu.outputs[2]
    k.L(c, o.inputs[0])

if a.bare: r.image_settings.file_format = "PNG"; r.filepath = os.path.abspath(a.bare); sc.frame_set(1); bpy.ops.render.render(write_still=True); print("BARE", a.bare); sys.exit()

# ---------------------------------------------------------------- save, and tell the other tools what is inside
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); bpy.context.preferences.filepaths.save_version = 0
for im in bpy.data.images:
    if im.source == "FILE" and not im.packed_file: im.pack()
sc.frame_set(1); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=True); rel = lambda f: os.path.relpath(here(f), os.path.dirname(os.path.abspath(a.out)))
info = {"name": SP.get("name", "portrait"), "frames": N, "fps": FPS, "seconds": M.T, "loop": LOOP, "size": [W, H], "blinks": [[round(x, 2) for x in t] for _, _, t in eyelids], "breaths": [round(float(x), 2) for x in M.breaths], "music": {"file": rel(SP["music"]["file"]), "start": SP["music"].get("start", 0)} if AN else None, "reference": rel(SP["reference"]) if "reference" in SP else None}
if SP.get("sound"):                                                      # the score for sound.py: its files seen from the output folder, the length and the loop of the portrait, and the song in it
    base = ROOT if isinstance(SP["sound"], dict) else os.path.dirname(here(SP["sound"])); Q = SP["sound"] if isinstance(SP["sound"], dict) else json.load(open(here(SP["sound"]), encoding="utf-8"))
    def seen(o, key=None):
        if isinstance(o, dict): return {k: seen(v, k) for k, v in o.items()}
        if key == "at" and o in ("blinks", "breaths"): return sorted({t for ts in info["blinks"] for t in ts}) if o == "blinks" else [t for t in info["breaths"] if t < M.T]
        if isinstance(o, list): return [seen(v) for v in o]
        return os.path.relpath(os.path.join(base, o), os.path.dirname(os.path.abspath(a.out))) if key in ("file", "hits", "beat", "signal", "follow", "with") and isinstance(o, str) else o
    Q = {"unit": "seconds", "fps": FPS, **seen(Q), "seconds": M.T, "loop": LOOP}
    if AN: Q = {"loudness": -15, "with": {**info["music"], "level": 10}, **Q}      # the song well over the room
    info["sound"] = {"file": os.path.basename(os.path.splitext(a.out)[0]) + "_sound.wav", "score": os.path.basename(os.path.splitext(a.out)[0]) + "_sound.json"}; json.dump(Q, open(os.path.splitext(a.out)[0] + "_sound.json", "w"), indent=1, ensure_ascii=False)
json.dump(info, open(os.path.splitext(a.out)[0] + ".json", "w"), indent=1, ensure_ascii=False)
print(f"PORTRAIT {a.out}  {M.T:.2f} s, {N} frames{', loop' if LOOP else ''}  {len(OBS)} layers and elements, {len(B) - 1} bones, {len(info['breaths']) - 1} breaths, blinks at {info['blinks'][0] if info['blinks'] else 'none'}" + (f"  springs settle to {moved:.3f} degrees" if LINK and LOOP else ""))
