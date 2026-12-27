"""Compile a scene project and build offline runtime artifacts with Blender 5."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from compile_scene import compile_project

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path, help="project folder or scene.json")
    p.add_argument("--samples", type=int, default=4, help="Blender stills per state (0 skips rendering)")
    p.add_argument("--check-only", action="store_true", help="validate rigs and bake IK in memory")
    p.add_argument(
        "--prepare", action="store_true", help="execute the ordered local assets list before compiling"
    )
    a = p.parse_args()
    if not 0 <= a.samples <= 32:
        p.error("--samples must be in 0..32")
    path = a.project.resolve()
    if path.is_dir():
        path /= "scene.json"
    root = path.parent
    try:
        if a.prepare:
            from prepare import recipe

            recipe(root, json.loads(path.read_text())["assets"])
        spec, game, errors = compile_project(path)
    except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
        p.error(f"{path}: {exc}")
    print("Maximum locked contact residuals (px):", errors, flush=True)
    if a.check_only:
        return
    for d in ("build", "validation", "export"):
        (root / d).mkdir(exist_ok=True)
    for key, obj in [("puppet", spec), ("game", game)]:
        (root / "build" / (key + ".json")).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)
        )
    command = [
        os.environ.get("BLENDER", "blender"),
        "-b",
        "--factory-startup",
        "--offline-mode",
        "--disable-autoexec",
        "--python-exit-code",
        "1",
        "--python",
        str(HERE / "blender/build_scene.py"),
        "--",
        str(root),
        str(a.samples),
    ]
    subprocess.run(command, check=True)
    subprocess.run(
        [sys.executable, str(HERE / "check.py"), str(root), "--samples", str(a.samples)], check=True
    )
    subprocess.run([sys.executable, str(HERE / "package_scene.py"), str(root)], check=True)


if __name__ == "__main__":
    main()
