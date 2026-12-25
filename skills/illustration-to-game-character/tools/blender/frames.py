"""A clip as transparent pictures, for engines that only show pictures or video:

  blender -b export/name.blend --python-exit-code 1 --python frames.py -- --clip idle --out frames/idle [--size 1200] [--fps 15] [--set eyes=shut] [--shape mouth_smile=1] [--blink 1.2,4.1] [--only 0,30] [--webm]

Reads export/name.json next to the .blend. Writes <out>_0000.png... (straight alpha, the framing of the master drawing); --webm also writes <out>.webm (VP9 with
transparency; not every engine reads its transparency). A loop leaves out its last frame, which equals the first. --blink closes the eyes at those seconds: in the
game the code does it, in pictures it has to be drawn. --shape does the same with the mouth: a smile, or an open mouth for the talking pictures. --only renders just those frame numbers."""
import argparse, json, os, subprocess, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import safe
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
A("--clip", required=True); A("--out", required=True); A("--size", type=int, default=1200, help="height in pixels"); A("--fps", type=float, default=15); A("--set", action="append", default=[]); A("--shape", action="append", default=[], help="blend shape held in every picture, name=value"); A("--blink", default=""); A("--only"); A("--webm", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []); R = json.load(open(os.path.splitext(bpy.data.filepath)[0] + ".json", encoding="utf-8")); sc = bpy.context.scene
if a.clip not in R["clips"]: raise SystemExit(f"there is no clip {a.clip}: {', '.join(R['clips'])}")
C = R["clips"][a.clip]; rig = next(o for o in sc.objects if o.type == "ARMATURE"); keys = [o.data.shape_keys for o in sc.objects if o.type == "MESH" and o.data.shape_keys]; act = bpy.data.actions[a.clip]
for ow in [rig, *keys]:
    ad = ow.animation_data_create(); ad.action = None; slot = next((s for s in act.slots if s.target_id_type == ow.id_type and (ow == rig or s.identifier[2:] == ow.name)), None)
    if slot: ad.action = act; ad.action_slot = slot
for b in rig.pose.bones: b.location = (0, 0, 0); b.rotation_quaternion = (1, 0, 0, 0); b.scale = (1, 1, 1)
chosen = {g: next(iter(v)) for g, v in R.get("variants", {}).items()}; chosen.update(q.split("=") for q in a.set)
for g, v in R.get("variants", {}).items():
    if chosen[g] not in v: raise SystemExit(f"there is no {g}={chosen[g]}: {', '.join(v)}")
    for k, bone in v.items(): rig.pose.bones[bone].scale = (1 if k == chosen[g] else 1e-3,) * 3
W, H = R["canvas"]; sc.render.resolution_y = a.size; sc.render.resolution_x = round(a.size * W / H / 2) * 2; sc.render.resolution_percentage = 100; sc.render.film_transparent = True; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
n = round(C["seconds"] * a.fps) + (0 if C["loop"] else 1); blinks = [float(q) for q in a.blink.split(",") if q]; os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); shape = next((b["shape"] for b in R.get("blinks", []) if "shape" in b), None)
for q in a.shape:
    s, v = q.split("="); hit = [k for k in keys if s in k.key_blocks]
    if not hit: raise SystemExit(f"there is no blend shape {s}")
    for k in hit: k.key_blocks[s].value = float(v)
for i in [int(q) for q in a.only.split(",")] if a.only else range(n):
    t = i / a.fps; f = t * sc.render.fps; sc.frame_set(int(f), subframe=f % 1)
    if blinks and shape:
        v = max(max(0, 1 - max(0, abs(t - b) - .03) / .09) for b in blinks)
        for k in keys:
            if shape in k.key_blocks and not (k.animation_data and k.animation_data.action): k.key_blocks[shape].value = v
    safe.still(f"{a.out}_{i:04d}.png")
if a.webm: subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-i", a.out + "_%04d.png", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "24", "-b:v", "0", "-row-mt", "1", a.out + ".webm"], check=True)
print(f"FRAMES {a.out}: {n} at {a.fps:g} per second" + (f", rendered only {a.only}" if a.only else ""))
