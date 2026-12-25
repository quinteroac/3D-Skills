"""Render a .blend or .glb from several turntable angles, framed like the calibrated views.

  blender -b [scene.blend] --python-exit-code 1 --python shots.py -- --out renders/v [--glb ref.glb] [--angles 0,90,180,270]
          [--frame N] [--size 1024] [--clay] [--center x,y,z --scale S] [--height H]

Angle 0 = front (camera on -Y), 90 = the character's left side, 180 = back, 270 = her right side.
The camera is orthographic. Writes OUT_000.png, OUT_090.png...  Transparent background.
"""
import argparse, math, sys
import bpy
from mathutils import Vector
p = argparse.ArgumentParser(); A = p.add_argument
A("--out", required=True); A("--glb"); A("--angles", default="0,90,180,270"); A("--frame", type=int); A("--size", type=int, default=1024)
A("--res", help="WxH"); A("--clay", action="store_true"); A("--center"); A("--scale", type=float); A("--bg")
A("--exclude", default="", help="object name prefixes to hide, comma separated")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
if a.glb:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=a.glb)
sc = bpy.context.scene
if a.frame is not None: sc.frame_set(a.frame)
for o in bpy.data.objects:
    if a.exclude and o.name.startswith(tuple(a.exclude.split(","))): o.hide_render = True
obs = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
if a.glb or a.clay:
    m = bpy.data.materials.new("_preview"); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .9
    if not a.clay and obs[0].data.color_attributes:
        v = t.nodes.new("ShaderNodeVertexColor"); v.layer_name = obs[0].data.color_attributes[0].name; e = t.nodes.new("ShaderNodeEmission")
        t.links.new(v.outputs[0], e.inputs[0]); t.links.new(e.outputs[0], t.nodes["Material Output"].inputs[0])
    for o in obs:
        o.data.materials.clear(); o.data.materials.append(m)
if a.center: c = Vector([float(x) for x in a.center.split(",")]); s = a.scale
else:
    dg = bpy.context.evaluated_depsgraph_get(); P = [o.matrix_world @ Vector(q) for o in obs for q in o.evaluated_get(dg).bound_box]
    lo = Vector([min(q[i] for q in P) for i in range(3)]); hi = Vector([max(q[i] for q in P) for i in range(3)])
    c = (lo + hi) / 2; c.x = c.y = 0; s = a.scale or max(hi.z - lo.z, 2 * max(abs(v) for v in (*lo[:2], *hi[:2]))) * 1.1
print("FRAMING center", tuple(round(x, 4) for x in c), "scale", round(s, 4))
if not any(o.type == "LIGHT" for o in sc.objects):
    L = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN")); L.data.energy = 3; L.rotation_euler = (math.radians(50), 0, math.radians(-30)); sc.collection.objects.link(L)
    w = bpy.data.worlds.new("_w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.6, .6, .65, 1)
suns = [(o, o.rotation_euler.z) for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN"]
cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = s; cam.data.clip_end = 100 * s
if a.glb: sc.render.engine = "BLENDER_EEVEE"
W, H = map(int, a.res.split("x")) if a.res else (a.size, a.size)
r = sc.render; r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100; r.film_transparent = not a.bg; r.image_settings.file_format = "PNG"
if a.glb: sc.view_settings.view_transform = "Standard"
for g in a.angles.split(","):
    t = math.radians(float(g)); d = Vector((math.sin(t), -math.cos(t), 0)); cam.location = c + d * 5 * s; cam.rotation_euler = (math.pi / 2, 0, t)
    for o, z in suns: o.rotation_euler.z = z + t
    r.filepath = f"{a.out}_{int(float(g)):03d}.png"; bpy.ops.render.render(write_still=True)
