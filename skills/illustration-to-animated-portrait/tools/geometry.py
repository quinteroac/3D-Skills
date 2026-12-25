#!/usr/bin/env python3
"""Real 3D geometry of a painted background with MoGe-2 (ComfyUI):  geometry.py plate.png --out capas/fondo [--decimation 2] [--edge .04, 0 = no holes]

Writes <out>.glb (textured mesh seen from the camera at the origin, holes at depth jumps), <out>_depth.png, <out>_normal.png and
<out>_cam.json with the field of view. portrait.json takes the depth as "depth", with "near" and "far".
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("plate"); p.add_argument("--out", required=True); p.add_argument("--decimation", type=int, default=2); p.add_argument("--edge", type=float, default=.04)
p.add_argument("--fov", type=float, default=0, help="horizontal field of view in degrees, 0 = estimate it"); a = p.parse_args()
g = c.Graph()
g.add("i", "LoadImage", image=c.upload(a.plate))
g.add("m", "LoadMoGeModel", model_name=c.pick("LoadMoGeModel", "model_name", "moge"))
g.add("n", "MoGeInference", moge_model=["m", 0], image=["i", 0], resolution_level=9, fov_x_degrees=a.fov, batch_size=1, force_projection=True, apply_mask=False, refine_steps=3)
g.add("me", "MoGePointMapToMesh", moge_geometry=["n", 0], batch_index=0, decimation=a.decimation, discontinuity_threshold=a.edge, texture=True)
g.add("glb", "SaveGLB", mesh=["me", 0], filename_prefix="25d/geo")
for k, o in (("depth", "depth"), ("normal", "normal_opengl")):
    g.add("r" + k, "MoGeRender", moge_geometry=["n", 0], output=o); g.add("s" + k, "SaveImage", images=["r" + k, 0], filename_prefix="25d/geo_" + k)
for ax in ("vertical", "horizontal"):
    g.add("f" + ax, "MoGeGeometryToFOV", moge_geometry=["n", 0], axis=ax, unit="degrees"); g.add("p" + ax, "PreviewAny", source=["f" + ax, 0])
o = c.run(g)
fov = {ax: float(o["p" + ax]["text"][0]) for ax in ("vertical", "horizontal")}
c.fetch(c.files(o, "glb")[0], a.out + ".glb")
for k in ("depth", "normal"): c.fetch(c.files(o, "s" + k)[0], f"{a.out}_{k}.png")
json.dump({"fov_deg": fov}, open(a.out + "_cam.json", "w")); print(a.out + ".glb", fov)
