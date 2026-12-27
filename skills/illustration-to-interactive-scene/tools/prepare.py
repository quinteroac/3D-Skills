"""Make masks, rig-ready cut-outs and clean plates. Only segment, plate and edit contact ComfyUI."""

import argparse
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from local_comfy import Local


def upload(client, image):
    f = BytesIO()
    image.save(f, format="PNG")
    return client.upload(f.getvalue())


def points(items, size):
    result = []
    for item in items:
        x, y = map(int, item.split(","))
        if not (0 <= x < size[0] and 0 <= y < size[1]):
            raise ValueError(f"Point {item} outside {size}")
        result.append({"x": x, "y": y})
    return json.dumps(result)


def read(path, size, mode):
    img = Image.open(path).convert(mode)
    if img.size != size:
        raise ValueError(f"{path} should be {size}")
    return img


def prepare(a):
    image = Image.open(a.image).convert("RGBA")
    size = image.size
    if a.out.resolve() in {p.resolve() for p in (a.image, a.mask, a.plate) if p}:
        raise ValueError("Use a separate output PNG")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    sidecar = a.out.with_suffix(".json")
    mask = read(a.mask, size, "L") if a.mask else None
    if a.grow:
        if mask is None or not -32 <= a.grow <= 32:
            raise ValueError("grow needs an input mask and a radius in -32..32 px")
        op = ImageFilter.MaxFilter if a.grow > 0 else ImageFilter.MinFilter
        mask = mask.filter(op(2 * abs(a.grow) + 1))
    if a.mode == "cut":
        if mask is not None:
            image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
        bounds = image.getbbox()
        if not bounds:
            raise ValueError("Empty cut-out")
        x, y, r, b = bounds
        box = [max(0, x - 2), max(0, y - 2), min(r + 2, size[0]), min(b + 2, size[1])]
        image.crop(box).save(a.out)
        sidecar.write_text(json.dumps({"src": size, "box": box}))
        return
    if a.mode == "polygon":
        if len(a.keep) < 3:
            raise ValueError("Use --keep with at least three x,y pairs")
        result = Image.new("L", size)
        poly = [(p["x"], p["y"]) for p in json.loads(points(a.keep, size))]
        ImageDraw.Draw(result).polygon(poly, 255)
    else:
        client = Local()
        graph = client.graph(a.mode)
        rgb = image.convert("RGB")
        params = {}
        if a.mode == "segment":
            if not a.keep:
                raise ValueError("Supply at least one --keep x,y")
            params.update(positive=points(a.keep, size), negative=points(a.drop, size))
        elif a.mode == "plate":
            if not a.plate or mask is None:
                raise ValueError("plate needs --plate and --mask")
            plate = read(a.plate, size, "RGB")
            params.update(mask=upload(client, mask.convert("RGB")), plate=upload(client, plate))
        elif a.mode == "edit":
            if not a.prompt or not 1 <= a.steps <= 100:
                raise ValueError("edit needs --prompt and 1-100 steps")
            w, h = [max(64, (v + 15) // 16 * 16) for v in size]
            rgb = ImageOps.expand(rgb, (0, 0, w - size[0], h - size[1]))
            params.update(width=w, height=h, prompt=a.prompt, seed=a.seed, steps=a.steps)
        params["image"] = upload(client, rgb)
        result = Image.open(BytesIO(client.run(graph, params)))
        if result.size != rgb.size:
            raise ValueError(f"Unexpected ComfyUI result size {result.size}")
        result = result.crop((0, 0, *size))
        if a.mode == "segment":
            result = result.convert("L")
            if not result.getbbox():
                raise ValueError("SAM returned an empty mask, adjust the points")
        elif mask is not None:
            # Never re-encode the reference outside the mask, even for soft edges.
            if a.mode == "plate":
                mask = mask.point(lambda p: 255 if p else 0)  # already blended on server
            result = Image.composite(result.convert("RGB"), image.convert("RGB"), mask)
    result.save(a.out, format="PNG")


def recipe(root, steps):
    """Replay an ordered asset recipe. Never overwrite hand-edited outputs silently."""
    from argparse import Namespace
    import hashlib
    from local_comfy import WORKFLOWS

    def project_file(raw):
        path = (root / raw).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Expected project-local path: {raw}")
        return path

    cache = root / "build/assets.json"
    cache.parent.mkdir(exist_ok=True)
    records = json.loads(cache.read_text()) if cache.exists() else {}
    for step in steps:
        mode = step["mode"]
        if mode not in ("segment", "polygon", "edit", "cut", "plate"):
            raise ValueError(f"Unknown preparation mode: {mode}")
        out = project_file(step["out"])
        if out.suffix.lower() != ".png":
            raise ValueError("Use a .png extension")
        outputs = [out, out.with_suffix(".json")] if mode == "cut" else [out]
        inputs = {k: project_file(step[k]) if step.get(k) else None for k in ("image", "mask", "plate")}
        data = hashlib.sha256(json.dumps(step, sort_keys=True).encode())
        for file in [Path(__file__), *inputs.values(), WORKFLOWS / (mode + ".json")]:
            if file is not None and (file.parent != WORKFLOWS or file.exists()):
                data.update(hashlib.sha256(file.read_bytes()).digest())
        name = str(out.relative_to(root))
        prev = records.get(name, {})

        def hashes():
            return [hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None for f in outputs]

        current = hashes()
        if any(current) and prev.get("outputs") != current:
            raise ValueError(
                f"Preserving existing {name}. Choose a fresh out or remove this recipe step to keep manual edits."
            )
        if all(current) and prev.get("input") == data.hexdigest():
            print("cached", name)
            continue
        params = dict(keep=[], drop=[], steps=20, seed=42, prompt=None, grow=0)
        params.update(step)
        params.update(inputs, out=out)
        print("prepare", mode, name, flush=True)
        prepare(Namespace(**params))
        records[name] = {"input": data.hexdigest(), "outputs": hashes()}
        cache.write_text(json.dumps(records, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["segment", "polygon", "cut", "plate", "edit"])
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--mask", type=Path)
    p.add_argument("--plate", type=Path)
    p.add_argument("--grow", type=int, default=0, help="dilate input mask in pixels, negative to erode")
    p.add_argument("--keep", nargs="+", default=[])
    p.add_argument("--drop", nargs="+", default=[])
    p.add_argument("--prompt")
    p.add_argument("--steps", type=int, default=20)
    p.add_argument("--seed", type=int, default=42)
    try:
        prepare(p.parse_args())
    except (ValueError, OSError) as exc:
        p.error(str(exc))
