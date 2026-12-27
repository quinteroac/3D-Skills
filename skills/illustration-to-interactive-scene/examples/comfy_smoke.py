"""Create a small offline test for the three Comfy workflows. The build runs inference only with --prepare."""

from pathlib import Path
import argparse
import json

from PIL import Image, ImageDraw

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("folder", type=Path)
root = p.parse_args().folder.resolve()
if (root / "scene.json").exists():
    p.error("Choose a new folder")
(root / "source").mkdir(parents=True, exist_ok=True)
source = "source/master.png"
sky = Image.new("RGB", (256, 192), "#10274d")
sky.save(root / "source/sky.png")
draw = ImageDraw.Draw(sky)
draw.ellipse((30, 18, 185, 173), fill="#e8c671")
draw.ellipse((95, 32, 210, 147), fill="#10274d")
sky.save(root / source)

mask = "masks/moon.png"
scene = {
    "version": 1,
    "title": "La luna",
    "resolution": [256, 192],
    "fps": 24,
    "initial": "float",
    "assets": [
        {"mode": "segment", "image": source, "out": mask, "keep": ["65,90", "92,140"], "drop": ["170,110"]},
        {
            "mode": "edit",
            "image": source,
            "mask": mask,
            "out": "poses/blue.png",
            "steps": 12,
            "prompt": "Change the golden crescent moon to an icy blue crescent moon on a plain navy background, simple flat graphic design.",
        },
        {
            "mode": "plate",
            "image": source,
            "mask": mask,
            "plate": "source/sky.png",
            "grow": 3,
            "out": "poses/clean.png",
        },
        {"mode": "cut", "image": "poses/clean.png", "out": "layers/sky.png"},
        {"mode": "cut", "image": "poses/blue.png", "mask": mask, "out": "layers/moon.png"},
    ],
    "characters": [
        {
            "id": "sky",
            "bones": {"base": {"at": [128, 96]}, "moon": {"at": [106, 95]}},
            "parts": [
                {"name": "sky", "image": "layers/sky.png", "bones": ["base"], "z": -1},
                {"name": "moon", "image": "layers/moon.png", "bones": ["moon"], "z": 1},
            ],
        }
    ],
    "states": {
        "float": {"seconds": 2, "loop": True, "tracks": [{"bone": "sky.moon", "y": {"wave": [[8, 1, 0]]}}]}
    },
}
(root / "scene.json").write_text(json.dumps(scene, indent=2))
print(root / "scene.json")
