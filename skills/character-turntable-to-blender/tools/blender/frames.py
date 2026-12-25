"""Render frames of a baked scene with its own camera.
  blender -b scene.blend --python-exit-code 1 --python frames.py -- --out DIR --start 1 --end 264 [--step 1] [--res 720x1280] [--orbit 360] [--hold N]
--orbit DEG turns the camera around the origin by DEG over the range (a turntable of the simulated character).
--orbit-keys vistas/views.json (or 1=0,35=90,...) follows the uneven turn of a generated video, for side-by-side checks.
--zoom F multiplies the lens.
The sun turns with the camera, as if the character were on the turntable.  --hold N freezes the character at frame N while the camera orbits.  Files: DIR/0001.png ...  render.sh splits the range.
--resume leaves the frames that are already there. A frame of one flat colour is rendered again, and stops the render if it stays so (safe.py);
--blank-ok if the shot has them on purpose.
"""
import argparse, json, math, os, sys
import bpy, numpy as np
from mathutils import Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import safe
p = argparse.ArgumentParser(); A = p.add_argument; A("--out", required=True); A("--start", type=int, default=1); A("--end", type=int); A("--step", type=int, default=1); A("--res"); A("--orbit", type=float, default=0); A("--orbit-keys"); A("--zoom", type=float, default=1); A("--hold", type=int); A("--total", type=int); A("--first", type=int, default=1); A("--resume", action="store_true"); A("--blank-ok", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); sc = bpy.context.scene; r = sc.render
if a.res: r.resolution_x, r.resolution_y = map(int, a.res.split("x"))
r.resolution_percentage = 100; r.image_settings.file_format = "PNG"; r.film_transparent = False; cam = sc.camera; M = cam.matrix_world.copy(); end = a.end or sc.frame_end; total = a.total or end - a.first + 1
k = a.orbit_keys; cam.data.lens *= a.zoom
K = None if not k else np.array([(i + 1, g) for i, g in enumerate(json.load(open(k))["angle_per_frame"])]) if k.endswith(".json") else np.array([[float(x) for x in q.split("=")] for q in k.split(",")])
suns = [(o, o.matrix_world.copy()) for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN"]
for f in range(a.start, end + 1, a.step):
    if a.resume and os.path.exists(f"{a.out}/{f:04d}.png"): continue
    sc.frame_set(a.hold or f)
    if a.orbit or K is not None:
        R = Matrix.Rotation(math.radians(a.orbit * (f - a.first) / total if K is None else np.interp(f, K[:, 0], K[:, 1])), 4, "Z"); cam.matrix_world = R @ M
        for o, m in suns: o.matrix_world = R @ m
    safe.still(f"{a.out}/{f:04d}.png", a.blank_ok)
