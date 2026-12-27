"""Inspect the local toolchain without uploading, queuing, installing or downloading."""

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
from local_comfy import Local

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--require", nargs="+", choices=["segment", "plate", "edit", "face", "track", "godot"], default=[])
args = p.parse_args()
missing = set()


def check(name, value):
    print(f"{name}: {value or 'unavailable'}")
    if not value:
        missing.add(name)


check("python", sys.version.split()[0] if sys.version_info >= (3, 10) else None)
check("PIL", importlib.util.find_spec("PIL") and "installed")
check("face", "numpy + scipy" if all(importlib.util.find_spec(m) for m in ["scipy", "numpy"]) else None)
check("track", "OpenCV" if importlib.util.find_spec("cv2") else None)
check("godot", shutil.which("godot") or shutil.which("godot4"))
check("ffmpeg", shutil.which("ffmpeg"))
blender = shutil.which(os.environ.get("BLENDER", "blender"))
version = subprocess.check_output([blender, "--version"], text=True).splitlines()[0] if blender else ""
check("blender", version if version.startswith("Blender 5.") else None)
try:
    c = Local()
    system = c.request("/system_stats")["system"]
    print(f"127.0.0.1:{c.port} ComfyUI {system.get('comfyui_version', '?')}")
    for name in ["plate", "segment", "edit"]:
        try:
            c.graph(name)
            check(name, "core nodes and model names found")
        except (ValueError, OSError, KeyError) as e:
            print(e)
            check(name, None)
except (ValueError, OSError, KeyError) as e:
    print(e)
    missing.update(["plate", "segment", "edit"])
sys.exit(int(bool(missing.intersection({"python", "PIL", "blender", *args.require}))))
