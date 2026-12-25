"""Frames of a portrait, as render.py asks for them:  blender -b name.blend --python-exit-code 1 --python frames.py -- --out DIR --size 1080x1620 [--start 1 --end 360 --step 3] [--only 1,40] [--samples 8] [--resume]
--resume leaves the frames that are already there. A frame of one flat colour is rendered again, and stops the render if it stays so (safe.py)."""
import argparse, os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import safe
p = argparse.ArgumentParser(); A = p.add_argument; A("--out", required=True); A("--size", required=True); A("--start", type=int, default=1); A("--end", type=int); A("--step", type=int, default=1); A("--only"); A("--samples", type=int); A("--resume", action="store_true"); A("--blank-ok", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); sc = bpy.context.scene; r = sc.render; r.resolution_x, r.resolution_y = map(int, a.size.split("x")); r.resolution_percentage = 100; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"; r.image_settings.compression = 15
if a.samples: sc.eevee.taa_render_samples = a.samples
for f in [int(x) for x in a.only.split(",")] if a.only else range(a.start, (a.end or sc.frame_end) + 1, a.step):
    if a.resume and os.path.exists(f"{a.out}/{f:05d}.png"): continue
    sc.frame_set(f); safe.still(f"{a.out}/{f:05d}.png", a.blank_ok)
