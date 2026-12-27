"""puppet.json + cut-out layers -> rigged, animated character:  blender -b --python-exit-code 1 --python puppet.py -- puppet.json --out export/name [--blend name.blend] [--tex 2048] [--images webp|png]

Writes <out>.glb (meshes, bones, blend shapes, clips), <out>.json (what the game code needs: draw order, parameters, clips) and the
.blend, which stays editable. The format of puppet.json is described in references/puppet.md.

Conventions
  - All positions are pixels of the master drawing, y down. px_per_m turns them into metres; `ground` is the pixel that becomes the origin.
  - z is depth in pixels, positive towards the viewer. In Blender the viewer is at -Y; in the .glb (Y up) at +Z.
  - Every bone rests with its axes on the world axes, so "rotate 5 degrees" means the same for every bone and in every engine.
"""
import argparse, json, math, os, sys
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("spec"); p.add_argument("--out", required=True); p.add_argument("--blend"); p.add_argument("--tex", type=int, default=0, help="largest texture side, 0 = as drawn"); p.add_argument("--quality", type=int, default=90); p.add_argument("--images", choices=("webp", "png"), default="webp", help="png for importers that do not read EXT_texture_webp; about 7 times larger")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
SP = json.load(open(a.spec, encoding="utf-8")); ROOT = os.path.dirname(os.path.abspath(a.spec)); PPM = SP["px_per_m"]; GX, GY = SP["ground"]; FPS = SP.get("fps", 30)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = FPS
sc.view_settings.view_transform = "Standard"


LAYER = "layer_"                                                         # layers and bones may share a name in puppet.json, but not in the file: engines rename repeated names


def V(x, y, z=0): return Vector(((x - GX) / PPM, -z / PPM, (GY - y) / PPM))


# ---------------------------------------------------------------- bones
B = SP["bones"]
for n, b in B.items(): b.setdefault("z", B[b["parent"]].get("z", 0) if b.get("parent") else 0); b.setdefault("to", b["at"])
arm = bpy.data.armatures.new(SP["name"]); rig = bpy.data.objects.new(SP["name"], arm); sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for n, b in B.items():
    e = arm.edit_bones.new(n); e.head = V(*b["at"], b["z"]); L = max(20, math.dist(b["at"], b["to"])) / PPM; e.tail = e.head + Vector((0, 0, L)); e.roll = 0; e.use_deform = True
for n, b in B.items():
    if b.get("parent"): arm.edit_bones[n].parent = arm.edit_bones[b["parent"]]
bpy.ops.object.mode_set(mode="OBJECT"); arm.display_type = "STICK"; rig.show_in_front = True
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"


# ---------------------------------------------------------------- materials: unlit picture with alpha
def material(name, png):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = t.nodes; L = t.links.new
    m.surface_render_method = "BLENDED"; m.use_backface_culling = False
    im = bpy.data.images.load(png, check_existing=True); im.alpha_mode = "CHANNEL_PACKED"
    if a.tex and max(im.size) > a.tex: k = a.tex / max(im.size); im.scale(max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k)))
    x = n.new("ShaderNodeTexImage"); x.image = im; x.extension = "EXTEND"; e = n.new("ShaderNodeEmission"); tr = n.new("ShaderNodeBsdfTransparent"); mx = n.new("ShaderNodeMixShader"); o = n.new("ShaderNodeOutputMaterial")
    L(x.outputs["Color"], e.inputs["Color"]); L(x.outputs["Alpha"], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(e.outputs[0], mx.inputs[2]); L(mx.outputs[0], o.inputs["Surface"]); return m


# ---------------------------------------------------------------- geometry of a layer
def alpha(png):
    im = bpy.data.images.load(png, check_existing=True); w, h = im.size; q = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(q); return q.reshape(h, w, 4)[::-1, :, 3]


def curve(c, x):                                                         # polyline [[x, y], ...] -> y at every x, flat outside
    c = np.asarray(sorted(c), float); return np.interp(x, c[:, 0], c[:, 1])


def warp(P, src, dst):
    """Moves every point the way the guide curves move: src and dst are lists of polylines from top to bottom."""
    x, y = P[:, 0], P[:, 1]; S = np.stack([curve(c, x) for c in src]); D = np.stack([curve(c, x) for c in dst]); out = y + D[0] - S[0]
    for i in range(len(src) - 1):
        t = (y - S[i]) / np.maximum(S[i + 1] - S[i], 1e-3); out = np.where(y >= S[i], D[i] + np.clip(t, 0, 1) * (D[i + 1] - D[i]) + np.maximum(y - S[i + 1], 0), out)
    return np.stack([x, out], -1)


def depth(part, P):
    z = np.full(len(P), float(part.get("z", 0)))
    for d in part.get("relief", []):                                      # {"at":[x,y],"size":[rx,ry],"height":px}: ellipsoid; negative height = hollow
        r = ((P[:, 0] - d["at"][0]) / d["size"][0]) ** 2 + ((P[:, 1] - d["at"][1]) / d["size"][1]) ** 2; z += d["height"] * np.sqrt(np.maximum(0, 1 - r))
    return z


def weights(part, P):
    names = part["bones"]; W = np.zeros((len(P), len(names))); pw = part.get("sharp", 4)
    if len(names) == 1: W[:] = 1; return names, W
    for i, n in enumerate(names):
        s, e = np.asarray(B[n]["at"], float), np.asarray(B[n]["to"], float); d = e - s; L = d @ d
        t = np.clip((P - s) @ d / L, 0, 1) if L > 1 else np.zeros(len(P)); W[:, i] = 1 / (np.linalg.norm(P - (s + t[:, None] * d), axis=1) + 8) ** pw
        W[:, i] *= part.get("pull", {}).get(n, 1) ** pw                   # >1: this bone reaches further
    k = min(4, len(names)); cut = np.sort(W, 1)[:, -k][:, None]; W = np.where(W >= cut, W, 0); W /= W.sum(1, keepdims=True); W[W < .01] = 0; return names, W / W.sum(1, keepdims=True)


def build(order, part):
    png = os.path.join(ROOT, part["image"]); d = json.load(open(os.path.splitext(png)[0] + ".json")); sx = SP["canvas"][0] / d["src"][0]; x0, y0, x1, y1 = [q * sx for q in d["box"]]
    dx, dy = part.get("move", [0, 0]); A = alpha(png); h, w = A.shape; c = part.get("cell", 40); nx, ny = max(1, round((x1 - x0) / c)), max(1, round((y1 - y0) / c))
    gx, gy = np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1); keep = np.zeros((ny, nx), bool)
    for j in range(ny):
        for i in range(nx): keep[j, i] = A[max(0, int(gy[j] * h) - 2):int(gy[j + 1] * h) + 3, max(0, int(gx[i] * w) - 2):int(gx[i + 1] * w) + 3].max() > .02
    U, Vv = np.meshgrid(gx, gy); idx = -np.ones(U.size, int); quads = [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(ny) for i in range(nx) if keep[j, i]]
    used = np.unique(np.asarray(quads)); idx[used] = np.arange(len(used)); uv = np.stack([U.ravel()[used], Vv.ravel()[used]], -1); P = np.stack([x0 + uv[:, 0] * (x1 - x0) + dx, y0 + uv[:, 1] * (y1 - y0) + dy], -1)
    G = d.get("grid"); at = lambda q: np.asarray(q, float).reshape(-1, 2) * sx + [dx, dy]
    if G:                                                                # the picture brings its own mesh (mouth.py): rows x columns of points in the drawing, at rest and in each shape
        ny, nx = np.asarray(G["drawn"]).shape[:2]; uv = (at(G["drawn"]) - [x0 + dx, y0 + dy]) / [x1 - x0, y1 - y0]; P = at(G["rest"]); idx = np.arange(ny * nx); quads = [(j * nx + i, (j + 1) * nx + i, (j + 1) * nx + i + 1, j * nx + i + 1) for j in range(ny - 1) for i in range(nx - 1)]
    z = depth(part, P); shape = lambda Q: np.stack([(Q[:, 0] - GX) / PPM, -z / PPM, (GY - Q[:, 1]) / PPM], -1).astype(np.float32); rest = P; keys = {k: at(q) for k, q in G["shapes"].items()} if G else {}
    for k, m in part.get("shapes", {}).items():                           # {"from": curves, "to": curves, "drawn": 0|1}: which end is the drawing
        q = warp(P, m["from"], m["to"]) if m.get("drawn", 0) == 0 else warp(P, m["to"], m["from"])
        if m.get("drawn", 0): rest, keys[k] = q, P
        else: keys[k] = q
    me = bpy.data.meshes.new(part["name"]); me.from_pydata([tuple(v) for v in shape(rest).tolist()], [], [[int(idx[i]) for i in q] for q in quads]); lay = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    lay.data.foreach_set("uv", np.stack([uv[li, 0], 1 - uv[li, 1]], -1).astype(np.float32).ravel()); me.materials.append(material(part["name"], png))
    ob = bpy.data.objects.new(LAYER + part["name"], me); sc.collection.objects.link(ob); ob["order"] = order; ob.parent = rig
    if keys:
        ob.shape_key_add(name="Basis")
        for k, q in keys.items(): sk = ob.shape_key_add(name=k); sk.data.foreach_set("co", shape(q).ravel()); sk.value = 0      # Blender adds them at 1
    names, W = weights(part, P)
    for i, n in enumerate(names):
        g = ob.vertex_groups.new(name=n)
        for v in np.flatnonzero(W[:, i] > 0): g.add([int(v)], float(W[v, i]), "REPLACE")
    ob.modifiers.new("rig", "ARMATURE").object = rig; ob.rotation_mode = "XYZ"; return ob


obs = {q["name"]: build(i, q) for i, q in enumerate(SP["parts"])}


# ---------------------------------------------------------------- clips
def ease(t): return t * t * (3 - 2 * t)


def value(tr, t, T):
    """number | {"wave": [[amplitude, whole cycles, phase 0..1], ...]} | {"keys": [[second, value], ...], "ease": true} ; both can be combined, "base" is added"""
    if isinstance(tr, (int, float)): return np.full_like(t, tr)
    v = np.full_like(t, tr.get("base", 0.))
    for w in tr.get("wave", []):
        if w[1] != int(w[1]): raise SystemExit(f"wave {w}: the number of cycles must be whole, or the loop will jump")
        v += w[0] * np.sin(2 * np.pi * (w[1] * t / T + (w[2] if len(w) > 2 else 0)))
    if "keys" in tr:
        K = np.asarray(tr["keys"], float); i = np.clip(np.searchsorted(K[:, 0], t, "right") - 1, 0, len(K) - 2); u = np.clip((t - K[i, 0]) / np.maximum(K[i + 1, 0] - K[i, 0], 1e-6), 0, 1)
        v += np.where(tr.get("step", False), K[i, 1] * (t < K[-1, 0]) + K[-1, 1] * (t >= K[-1, 0]), K[i, 1] + (K[i + 1, 1] - K[i, 1]) * (ease(u) if tr.get("ease", True) else u))
    return v


VAR = SP.get("runtime", {}).get("variants", {})                           # {"mouth": {"neutral": bone, "smile": bone}}: only one bone of the group is shown (scale 1), the first one at rest
HIDE = 1e-3


def fcurve(act, slot, block, path, index, frames, vals, group=None):
    fc = act.fcurve_ensure_for_datablock(block, path, index=index); fc.keyframe_points.add(len(frames)); co = np.empty(2 * len(frames), np.float32); co[::2] = frames; co[1::2] = vals; fc.keyframe_points.foreach_set("co", co)
    for k in fc.keyframe_points: k.interpolation = "LINEAR"
    fc.update()


for grp in VAR.values():
    for i, n in enumerate(grp.values()):
        if i: rig.pose.bones[n].scale = (HIDE,) * 3
for cn, C in SP["clips"].items():
    T = C["seconds"]; N = round(T * FPS); t = np.arange(N + 1) / FPS; fr = np.arange(N + 1) + 0.; act = bpy.data.actions.new(cn); act.use_fake_user = True; rig.animation_data_create().action = act
    tracks = {}
    for tr in C.get("tracks", []):
        for n in [tr["bone"]] if isinstance(tr["bone"], str) else tr["bone"]: tracks.setdefault(n, []).append(tr)
    for grp, keys in C.get("variants", {}).items():                       # [[second, "smile"], ...]
        for n, bone in VAR[grp].items():
            on = np.array([[k for s, k in keys if s <= q + 1e-6][-1] == n for q in t]); tracks.setdefault(bone, []).append({"_scale": np.where(on, 1, HIDE)})
    for n, trs in tracks.items():
        if n not in B: raise SystemExit(f"clip {cn}: there is no bone {n}")
        g = {k: sum((value(tr[k], t, T) for tr in trs if k in tr), np.zeros_like(t)) for k in ("x", "y", "z", "roll", "yaw", "pitch")}; S = [np.ones_like(t), np.ones_like(t)]
        for tr in trs:
            for i, k in enumerate(("sx", "sy")): S[i] = S[i] * (value(tr[k], t, T) if k in tr else 1)
            if "_scale" in tr: S = [q * tr["_scale"] for q in S]
        moved = lambda *k: any(np.abs(g[q]).max() > 1e-9 for q in k); pt = f'pose.bones["{n}"].'
        if moved("x", "y", "z"):
            for i, v in enumerate((g["x"], -g["y"], g["z"])): fcurve(act, None, rig, pt + "location", i, fr, v / PPM)      # bone axes: x right, y up, z to the viewer
        if moved("roll", "yaw", "pitch"):
            q = [Euler((math.radians(b), math.radians(c), math.radians(-r)), "ZYX").to_quaternion() for r, c, b in zip(g["roll"], g["yaw"], g["pitch"])]      # roll + = clockwise on screen, yaw + = turns to the right of the picture, pitch + = nods down
            for i in range(4): fcurve(act, None, rig, pt + "rotation_quaternion", i, fr, [k[i] for k in q])
        if any(np.abs(s - 1).max() > 1e-9 for s in S):
            for i, v in enumerate((S[0], S[1], np.maximum(S[0], S[1]))): fcurve(act, None, rig, pt + "scale", i, fr, v)
    for k, tr in C.get("shapes", {}).items():
        for ob in obs.values():
            sk = ob.data.shape_keys
            if sk and k in sk.key_blocks: sk.animation_data_create().action = act; fcurve(act, None, sk, f'key_blocks["{k}"].value', -1, fr, value(tr, t, T))
    for ow in [rig] + [q.data.shape_keys for q in obs.values() if q.data.shape_keys]:      # one muted NLA track per clip: it ties the bones and the blend shapes of a clip together in the exporter
        for sl in act.slots:
            if sl.target_id_type == ow.id_type and (ow == rig or sl.identifier[2:] == ow.name): ad = ow.animation_data_create(); tk = ad.nla_tracks.new(); tk.name = cn; st = tk.strips.new(cn, 0, act); st.action_slot = sl; tk.mute = True
    act.use_frame_range = True; act.frame_start, act.frame_end = 0, N; act.use_cyclic = bool(C.get("loop"))
rest = next((n for n, C in SP["clips"].items() if C.get("loop")), None)
if rest:
    act = bpy.data.actions[rest]; rig.animation_data.action = act; rig.animation_data.action_slot = next(s for s in act.slots if s.target_id_type == "OBJECT"); sc.frame_start, sc.frame_end = 0, round(SP["clips"][rest]["seconds"] * FPS)

# ---------------------------------------------------------------- camera that sees the drawing as drawn, for checks and thumbnails
W, H = SP["canvas"]; cd = bpy.data.cameras.new("Camara"); cam = bpy.data.objects.new("Camara", cd); sc.collection.objects.link(cam); sc.camera = cam; D = SP.get("camera_distance", 6.0); C0 = V(W / 2, H / 2)
cam.location = (C0.x, -D, C0.z); cam.rotation_euler = (math.pi / 2, 0, 0); cd.sensor_fit = "VERTICAL"; cd.angle_y = 2 * math.atan(H / PPM / 2 / D); cd.clip_start = .1; sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.film_transparent = True; sc.render.engine = "BLENDER_EEVEE"

os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
if a.blend: bpy.context.preferences.filepaths.save_version = 0; bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend), compress=True)
raw = a.out + ".glb"
bpy.ops.export_scene.gltf(filepath=os.path.abspath(raw), export_format="GLB", export_image_format="WEBP" if a.images == "webp" else "AUTO", export_image_quality=a.quality, export_extras=True, export_yup=True, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=False,
                          export_morph=True, export_morph_normal=False, export_normals=False, export_tangents=False, export_skins=True, export_cameras=False, export_lights=False, export_def_bones=False, export_optimize_animation_size=True)

# ---------------------------------------------------------------- finish the file: what the exporter cannot say
import struct
D = open(raw, "rb").read(); n = struct.unpack("<I", D[12:16])[0]; J = json.loads(D[20:20 + n]); rest_ = D[20 + n:]
for m in J["materials"]:
    tex = m.pop("emissiveTexture", None) or m["pbrMetallicRoughness"]["baseColorTexture"]; m.pop("emissiveFactor", None); m.update(alphaMode="BLEND", doubleSided=True, extensions={"KHR_materials_unlit": {}}, pbrMetallicRoughness={"baseColorTexture": tex, "metallicFactor": 0, "roughnessFactor": 1})
J["extensionsUsed"] = sorted(set(J.get("extensionsUsed", [])) | {"KHR_materials_unlit"})
for nd in J["nodes"]:                                                      # hidden variants are hidden in the file too, for engines that open it without our code
    if any(nd.get("name") == b for g in VAR.values() for b in list(g.values())[1:]): nd["scale"] = [HIDE] * 3
for m in J["meshes"]:
    if "weights" in m: m["weights"] = [0] * len(m["weights"])
s = json.dumps(J, separators=(",", ":"), ensure_ascii=False).encode(); s += b" " * (-len(s) % 4)
open(raw, "wb").write(D[:8] + struct.pack("<I", 20 + len(s) + len(rest_)) + struct.pack("<I", len(s)) + D[16:20] + s + rest_)
rt = {**SP.get("runtime", {}), "name": SP["name"], "px_per_m": PPM, "canvas": SP["canvas"], "ground": SP["ground"], "order": [LAYER + q["name"] for q in SP["parts"]],
      "clips": {k: {"seconds": C["seconds"], "loop": bool(C.get("loop")), "quiet": bool(C.get("quiet")), "variants": sorted(C.get("variants", {}))} for k, C in SP["clips"].items()}}
json.dump(rt, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
tri = sum(len(q.data.polygons) * 2 for q in obs.values()); px = sum(q.data.materials[0].node_tree.nodes[0].image.size[0] * q.data.materials[0].node_tree.nodes[0].image.size[1] for q in obs.values())
print(f"PUPPET {raw}  {os.path.getsize(raw) / 2**20:.1f} MB   {len(obs)} layers  {len(B)} bones  {tri} triangles  {px * 4 * 4 / 3 / 2**20:.0f} MB of textures in memory (uncompressed)  clips: {', '.join(a_['name'] for a_ in J.get('animations', []))}")
