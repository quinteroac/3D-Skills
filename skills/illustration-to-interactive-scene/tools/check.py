"""Read the actual embedded glTF data, sample contact chains and make a review sheet."""

import argparse
import bisect
import cmath
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageStat, ImageChops
from contacts import sample, goal


def inspect_glb(data, spec, game, report):
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", data)
    if (magic, version, length, kind) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Invalid GLB")
    doc = json.loads(data[20 : 20 + size])
    if any("uri" in item for key in ("buffers", "images") for item in doc[key]):
        raise ValueError("GLB has external resources")
    nodes = doc["nodes"]
    names = {n.get("name"): i for i, n in enumerate(nodes)}
    if set(spec["bones"]) - names.keys() or not doc["skins"]:
        raise ValueError("Missing rig bones or skin")
    parents = {j: i for i, n in enumerate(nodes) for j in n.get("children", [])}
    clips = {c["name"]: c for c in doc["animations"]}
    if clips.keys() != game["states"].keys():
        raise ValueError(f"Unexpected GLB clips: {list(clips)}")

    def read(index):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        start = 28 + size + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        fmt = struct.Struct("<" + "f" * {"VEC4": 4, "VEC3": 3, "SCALAR": 1}[a["type"]])
        if a["componentType"] != 5126:
            raise ValueError("Expected FLOAT animation data")
        return [
            fmt.unpack_from(data, start + i * view.get("byteStride", fmt.size)) for i in range(a["count"])
        ]

    ppm = spec["px_per_m"]
    for key, clip in clips.items():
        state = game["states"][key]
        curves = {}
        duration = 0
        for ch in clip["channels"]:
            sampler = clip["samplers"][ch["sampler"]]
            times = [v[0] for v in read(sampler["input"])]
            duration = max(duration, times[-1])
            prop = ch["target"]["path"]
            if prop in ("rotation", "translation"):
                curves[ch["target"]["node"], prop] = (times, read(sampler["output"]))
        T = state["seconds"]
        if abs(duration - T) > 0.0001:
            raise ValueError(f"{key}: exported length {duration} != {T}")

        def get(i, attr, default):
            if (i, attr) not in curves:
                return nodes[i].get(attr, default)
            times, values = curves[i, attr]
            j = bisect.bisect_right(times, t)
            if not j or j == len(times):
                return values[0 if not j else -1]
            u = (t - times[j - 1]) / (times[j] - times[j - 1])
            a, b = values[j - 1 : j + 1]
            sign = -1 if attr == "rotation" and sum(x * y for x, y in zip(a, b)) < 0 else 1
            return [x * (1 - u) + sign * y * u for x, y in zip(a, b)]

        def world(i):
            pos, angle = world(parents[i]) if i in parents else (0j, 0)
            x, y, _ = get(i, "translation", (0, 0, 0))
            _, _, z, w = get(i, "rotation", (0, 0, 0, 1))
            return pos + complex(x, -y) * ppm * cmath.exp(1j * angle), angle - 2 * math.atan2(z, w)

        errors = {}
        for frame in range(round(T * game["fps"]) + 1):
            t = frame / game["fps"]
            for c in state["contacts"]:
                if sample(c.get("influence", 1), t, T) < 1:
                    continue
                a, b = c["source"], c["target"]
                err = abs(world(names[a])[0] - goal(c, {b: world(names[b])}, spec["bones"]))
                errors[a] = max(errors.get(a, 0), err)
                if err > c.get("tolerance", 0.5):
                    raise ValueError(f"{key}: GLB {a} contact error {err:.3f}px at frame {frame}")
        report[key]["glb_max_contact_px"] = errors


def sheet(root, game, report, count):
    dest = root / "validation"
    width = 320
    h = Image.open(dest / f"{game['initial']}_000.png").height
    w = Image.open(dest / f"{game['initial']}_000.png").width
    height = round(width * h / w)
    sheet = Image.new("RGB", (width * count, (height + 24) * len(game["states"])), "#181727")
    draw = ImageDraw.Draw(sheet)
    for row, key in enumerate(game["states"]):
        y = row * (height + 24)
        draw.text((6, y + 4), key, fill="#f6c788")
        for i in range(count):
            im = Image.open(dest / f"{key}_{i:03d}.png").convert("RGBA")
            if not im.getbbox() or max(ImageStat.Stat(im).stddev) < 1:
                raise ValueError(f"Blank render {key} frame {i}")
            thumb = im.resize((width, height), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (i * width, y + 24), thumb)
            master = root / "source/master.png"
            if i == 0 and key == game["initial"] and master.is_file():
                original = Image.open(master).convert("RGB").resize(im.size)
                diff = ImageChops.difference(original, im.convert("RGB"))
                report[key]["mean_rgb_difference_0_255"] = sum(ImageStat.Stat(diff).mean) / 3
                diff.save(dest / "difference.png")
    sheet.save(dest / "contact_sheet.png")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--samples", type=int, default=0)
    a = p.parse_args()
    report = json.loads((a.root / "validation/blender.json").read_text())
    game = json.loads((a.root / "build/game.json").read_text())
    spec = json.loads((a.root / "build/puppet.json").read_text())
    inspect_glb((a.root / "export/scene.glb").read_bytes(), spec, game, report)
    if a.samples:
        sheet(a.root, game, report, a.samples)
    (a.root / "validation/report.json").write_text(json.dumps(report, indent=2))
    print("Validated", ", ".join(report))
