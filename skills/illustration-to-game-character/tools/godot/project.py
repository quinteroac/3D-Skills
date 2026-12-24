#!/usr/bin/env python3
"""Ready-to-open Godot 4 project with the puppet, its scenery and the small dialogue scene (standard library only).

  project.py scene.json --puppet export/name --out export/godot [--background export/scenery.glb] [--size 1280x720]

Open the folder with Godot 4.4 or newer, or from the terminal:  godot --path export/godot
In your own game copy puppet.gd, puppet.glb and puppet.json; demo.gd shows how they are used."""
import argparse, json, os, shutil
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("scene"); p.add_argument("--puppet", required=True); p.add_argument("--background"); p.add_argument("--out", required=True); p.add_argument("--size", default="1280x720"); a = p.parse_args()
here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(a.out, exist_ok=True); S = json.load(open(a.scene, encoding="utf-8")); W, H = a.size.split("x")
for f in ("puppet.gd", "demo.gd"): shutil.copy(os.path.join(here, f), a.out)
for e in ("glb", "json"): shutil.copy(f"{a.puppet}.{e}", f"{a.out}/puppet.{e}")
if a.background: shutil.copy(a.background, a.out + "/background.glb")
json.dump(S, open(a.out + "/scene.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
open(a.out + "/demo.tscn", "w").write('[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://demo.gd" id="1"]\n\n[node name="Demo" type="Node3D"]\nscript = ExtResource("1")\n')
open(a.out + "/project.godot", "w", encoding="utf-8").write(f'''config_version=5

[application]
config/name="{S.get("title", "Puppet").replace('"', "'")}"
run/main_scene="res://demo.tscn"
config/features=PackedStringArray("4.4", "GL Compatibility")

[display]
window/size/viewport_width={W}
window/size/viewport_height={H}
window/stretch/mode="canvas_items"
window/stretch/aspect="expand"

[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
anti_aliasing/quality/msaa_3d=2
''')
print(a.out, "ready. First time: godot --headless --path", a.out, "--import")
