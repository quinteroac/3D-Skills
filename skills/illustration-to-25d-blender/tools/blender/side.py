"""The scene seen from the side, to show (and check) that the layers really are at different depths:
blender -b scene.blend --python-exit-code 1 --python side.py -- --out side.png --frame 48 [--angle 38] [--back 2.5] [--up .5] [--res 1600x1200]
Turns around the point in focus, --angle degrees to the side, --back metres further away."""
import argparse, math, sys
import bpy
from mathutils import Matrix, Vector
p = argparse.ArgumentParser(); A = p.add_argument; A("--out", required=True); A("--frame", type=int, default=1); A("--angle", type=float, default=38); A("--back", type=float, default=2.5); A("--up", type=float, default=.5); A("--fov", type=float, default=60); A("--res", default="1600x1200")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); sc = bpy.context.scene; sc.frame_set(a.frame); cam = sc.camera; M = cam.matrix_world.copy(); d = cam.data.dof.focus_distance if cam.data.dof.use_dof else 3; P = M @ Vector((0, 0, -d))
for n in ("FondoCierre", "BajoSuelo"):                                        # helpers that only make sense from the front
    if n in bpy.data.objects: bpy.data.objects[n].hide_render = True
c = bpy.data.cameras.new("Lado"); o = bpy.data.objects.new("Lado", c); sc.collection.objects.link(o); c.angle = math.radians(a.fov); c.clip_start = .05
pos = P + Matrix.Rotation(math.radians(a.angle), 3, "Z") @ (M.translation - P).normalized() * (d + a.back) + Vector((0, 0, a.up)); o.location = pos; o.rotation_euler = (P - pos).to_track_quat("-Z", "Y").to_euler(); sc.camera = o
# the original camera and what it sees, as thin lines
f = [M @ (Vector(v) * (d * .9 / -v[2])) for v in cam.data.view_frame(scene=sc)]; e = M.translation; w = bpy.data.materials.new("Linea"); w.use_nodes = True; t = w.node_tree; t.nodes.clear(); em = t.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (1, .75, .2, 1); em.inputs[1].default_value = 1.2; t.links.new(em.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs[0])
cu = bpy.data.curves.new("Camara_ve", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .006
for q in [(e, v) for v in f] + [(f[i], f[(i + 1) % 4]) for i in range(4)]: s = cu.splines.new("POLY"); s.points.add(1); s.points[0].co = (*q[0], 1); s.points[1].co = (*q[1], 1)
cu.materials.append(w); sc.collection.objects.link(bpy.data.objects.new("Camara_ve", cu)); r = sc.render; r.resolution_x, r.resolution_y = map(int, a.res.split("x")); r.resolution_percentage = 100; r.use_motion_blur = False; r.filepath = a.out; bpy.ops.render.render(write_still=True); print(a.out)
