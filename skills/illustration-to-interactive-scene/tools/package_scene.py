"""Build self-contained HTML and an importable Godot 4 project. No npm or network at runtime."""

import argparse
import base64
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent


def package(root):
    export = root / "export"
    preview = root / "preview"
    preview.mkdir(exist_ok=True)
    game = json.loads((root / "build/game.json").read_text())
    spec = json.loads((export / "scene.json").read_text())
    glb = base64.b64encode((export / "scene.glb").read_bytes()).decode()
    data = json.dumps(dict(game=game, spec=spec, glb=glb)).replace("<", r"\u003c")
    web = HERE / "web"
    license = (web / "THREE-LICENSE.txt").read_text()
    script = "/* " + license + " */\n" + (web / "viewer.min.js").read_text()
    html = (web / "viewer.html").read_text().replace("{{RUNTIME}}", script.replace("</script", r"<\/script"))
    (preview / "index.html").write_text(html.replace("{{DATA}}", data))
    target = export / "godot"
    target.mkdir(exist_ok=True)
    for f in ("scene.json", "scene.glb"):
        shutil.copyfile(export / f, target / f)
    for f in ("InteractiveScene.gd", "puppet.gd"):
        shutil.copyfile(HERE / "godot" / f, target / f)
    shutil.copyfile(root / "build/game.json", target / "game.json")
    shutil.copyfile(root / "build/game.json", export / "game.json")
    w, h = spec["canvas"]
    (target / "project.godot").write_text(f"""config_version=5
[application]
config/name="Interactive Scene"
run/main_scene="res://stage.tscn"
config/features=PackedStringArray("4.4", "GL Compatibility")
[display]
window/size/viewport_width={w}
window/size/viewport_height={h}
window/stretch/mode="viewport"
window/stretch/aspect="keep"
[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
""")
    (target / "stage.tscn").write_text("""[gd_scene load_steps=2 format=3]
[ext_resource type="Script" path="res://InteractiveScene.gd" id="1"]
[node name="Stage" type="Node3D"]
script = ExtResource("1")
""")
    print(preview / "index.html", target / "project.godot", sep="\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    package(p.parse_args().root)
