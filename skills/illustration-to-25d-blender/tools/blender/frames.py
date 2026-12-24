"""Render frames of a scene with its own camera:  blender -b scene.blend --python frames.py -- --out DIR --start 1 --end 124 [--step 1] [--only 1,40,80] [--res 540x968] [--samples 16] [--no-blur]
Files: DIR/0001.png ...   tools/render.sh splits the range over several processes."""
import argparse, sys
import bpy
p = argparse.ArgumentParser(); A = p.add_argument; A("--out", required=True); A("--start", type=int, default=1); A("--end", type=int); A("--step", type=int, default=1); A("--only"); A("--res"); A("--samples", type=int); A("--no-blur", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:]); sc = bpy.context.scene; r = sc.render
if a.res: r.resolution_x, r.resolution_y = map(int, a.res.split("x"))
if a.samples: sc.eevee.taa_render_samples = a.samples
if a.no_blur: r.use_motion_blur = False
r.resolution_percentage = 100; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"
for f in ([int(x) for x in a.only.split(",")] if a.only else range(a.start, (a.end or sc.frame_end) + 1, a.step)):
    sc.frame_set(f); r.filepath = f"{a.out}/{f:04d}.png"; bpy.ops.render.render(write_still=True)
