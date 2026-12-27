"""Run under Blender. Keep the shared puppet builder unchanged, then measure its evaluated poses."""

import json
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from contacts import sample  # noqa: E402
import safe  # noqa: E402

project, count = sys.argv[sys.argv.index("--") + 1 :]
project, count = Path(project), int(count)
out = project / "export" / "scene"
validation = project / "validation"
game = json.loads((project / "build/game.json").read_text())
sys.argv = ["blender", "--", str(project / "build/puppet.json"), "--out", str(out), "--images", "png"]
g = runpy.run_path(str(HERE / "puppet.py"), run_name="__main__")
sc, rig, spec, ppm = g["sc"], g["rig"], g["SP"], g["PPM"]
w, h = spec["canvas"]
cam = sc.camera.data
cam.type = "ORTHO"
cam.sensor_fit = "HORIZONTAL"
cam.ortho_scale = w / ppm
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
bpy.context.preferences.filepaths.save_version = 0
shapes = [o.data.shape_keys for o in g["obs"].values() if o.data.shape_keys]


def select(key):
    action = bpy.data.actions[key]
    for owner in [rig, *shapes]:
        ad = owner.animation_data_create()
        ad.action = None
        slot = next(
            (
                s
                for s in action.slots
                if s.target_id_type == owner.id_type and (owner == rig or s.identifier[2:] == owner.name)
            ),
            None,
        )
        if slot:
            ad.action = action
            ad.action_slot = slot
    for bone in rig.pose.bones:
        bone.location = (0, 0, 0)
        bone.rotation_quaternion = (1, 0, 0, 0)
        bone.scale = (1, 1, 1)
    for group in spec["runtime"].get("variants", {}).values():
        for n in list(group.values())[1:]:
            rig.pose.bones[n].scale = (0.001,) * 3
    for block in shapes:
        for sk in block.key_blocks:
            sk.value = 0
    sc.frame_start = 0
    sc.frame_end = round(game["states"][key]["seconds"] * sc.render.fps)
    sc.frame_set(0)


def check_clip(key, state):
    select(key)
    last = sc.frame_end
    errors = {}
    for i in range(last + 1):
        sc.frame_set(i)
        if i in (0, last):
            values = [np.asarray(b.matrix).ravel() for b in rig.pose.bones]
            values.append([sk.value for block in shapes for sk in block.key_blocks])
            pose = np.concatenate(values)
            if not np.isfinite(pose).all():
                raise ValueError(f"{key}: invalid pose")
            if i == 0:
                first = pose
            elif state.get("loop") and not np.allclose(pose, first, atol=1e-5):
                raise ValueError(f"{key}: Blender endpoints do not match")
        for c in state["contacts"]:
            if sample(c.get("influence", 1), i / sc.render.fps, state["seconds"]) < 1:
                continue
            tip, target = (rig.pose.bones[c[k]] for k in ("source", "target"))
            dx, dy = c.get("offset", [0, 0])
            if c.get("maintain_offset"):
                dx += (tip.bone.head_local.x - target.bone.head_local.x) * ppm
                dy -= (tip.bone.head_local.z - target.bone.head_local.z) * ppm
            expected = target.matrix @ g["Vector"]((dx / ppm, -dy / ppm, 0))
            error = (tip.head - expected).xz.length * ppm
            errors[tip.name] = max(error, errors.get(tip.name, 0))
            if error > c.get("tolerance", 0.5):
                raise ValueError(f"{key} {i}: {tip.name} drifts by {error:.3f}px in Blender")
    return {"max_contact_px": errors, "frames_checked": last + 1, "loop": state.get("loop", False)}


results = {k: check_clip(k, s) for k, s in game["states"].items()}
select(game["initial"])
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out.with_suffix(".blend")), compress=True)
(validation / "blender.json").write_text(json.dumps(results, indent=2))
if count:
    sc.render.resolution_percentage = min(100, max(1, round(54000 / h)))
    if hasattr(sc, "eevee"):
        sc.eevee.taa_render_samples = 8
    for key, state in game["states"].items():
        select(key)
        for i in range(count):
            sc.frame_set(round(sc.frame_end * i / (count if state.get("loop") else max(1, count - 1))))
            safe.still(str(validation / f"{key}_{i:03d}.png"))
