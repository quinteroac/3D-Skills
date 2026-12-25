"""Render frames of a scene with its own camera:  blender -b scene.blend --python-exit-code 1 --python frames.py -- --out DIR --start 1 --end 124 [--step 1] [--only 1,40,80] [--res 540x968] [--samples 16] [--no-blur] [--resume]
Files: DIR/0001.png ...   tools/render.sh splits the range over several processes. --resume leaves the frames that are already there.
A frame of one flat colour is rendered again, and stops the render if it stays so (safe.py); --blank-ok if the shot has them on purpose."""
import argparse, os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import safe
p = argparse.ArgumentParser(); A = p.add_argument; A("--out", required=True); A("--start", type=int, default=1); A("--end", type=int); A("--step", type=int, default=1); A("--only"); A("--res"); A("--samples", type=int); A("--no-blur", action="store_true"); A("--resume", action="store_true"); A("--blank-ok", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); sc = bpy.context.scene; r = sc.render
if a.res: r.resolution_x, r.resolution_y = map(int, a.res.split("x"))
if a.samples: sc.eevee.taa_render_samples = a.samples
if a.no_blur: r.use_motion_blur = False
r.resolution_percentage = 100; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"
for f in ([int(x) for x in a.only.split(",")] if a.only else range(a.start, (a.end or sc.frame_end) + 1, a.step)):
    if a.resume and os.path.exists(f"{a.out}/{f:04d}.png"): continue
    sc.frame_set(f); safe.still(f"{a.out}/{f:04d}.png", a.blank_ok)
