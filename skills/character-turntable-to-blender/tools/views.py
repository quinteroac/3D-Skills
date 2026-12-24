#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Turn a turntable video into calibrated views.

  views.py VIDEO --out vistas/ [--every 15] [--frames front=0,left=33,back=62,right=92] [--no-birefnet]

1. Extracts every frame and cuts the character out (BiRefNet in ComfyUI; flat-background key as fallback).
2. Estimates the turn angle of every frame. An A-posed body is widest at 0/180 degrees and narrowest at 90/270, and the
   frames next to 180 look like a mirrored front silhouette. In between, the angle follows from the measured width.
   --frames overrides the four cardinal frames when you can see a better one in the contact sheet.
3. Writes front/left/back/right.png and one view every --every degrees as square RGBA, all with ONE shared scale and the
   same rotation axis, plus views.json (frame, angle, scale) and a contact sheet.

"left" is the character's own left side: her nose points to the left edge of the picture.
Needs: ffmpeg, numpy, pillow, scipy.
"""
import argparse, glob, json, os, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from scipy import ndimage as ni
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def flat_key(rgb, tol=16):
    """Background = pixels close to the border colour and connected to the border."""
    a = rgb.astype(float); b = np.concatenate([a[:6].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
    near = np.abs(a - np.median(b, 0)).max(2) < tol
    lab, _ = ni.label(near)
    ids = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])); ids = ids[ids > 0]
    return ~np.isin(lab, ids)


def birefnet(files, tmp):
    import comfy as c
    g = c.Graph()
    g.add("m", "LoadBackgroundRemovalModel", bg_removal_name=c.pick("LoadBackgroundRemovalModel", "bg_removal_name", "birefnet"))
    for i, f in enumerate(files):
        g.add(f"i{i}", "LoadImage", image=c.upload(f, "ttv_" + os.path.basename(f)))
        g.add(f"r{i}", "RemoveBackground", bg_removal_model=["m", 0], image=[f"i{i}", 0])
        g.add(f"t{i}", "MaskToImage", mask=[f"r{i}", 0])
        g.add(f"p{i}", "PreviewImage", images=[f"t{i}", 0])
    o = c.run(g)
    return [np.asarray(Image.open(c.fetch(c.files(o, f"p{i}")[0], f"{tmp}/mask_{i:04d}.png")).convert("L")) / 255. for i in range(len(files))]


def clean(m):
    lab, n = ni.label(m > .5)
    if n > 1:
        m = m * (lab == 1 + np.argmax(ni.sum(m > .5, lab, range(1, n + 1))))
    return m


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video"); p.add_argument("--out", required=True); p.add_argument("--every", type=float, default=30)
    p.add_argument("--frames"); p.add_argument("--no-birefnet", action="store_true"); p.add_argument("--size", type=int, default=1024)
    p.add_argument("--pad", type=float, default=1.1, help="frame side / largest body extent (Pixal3D expects 1.1)")
    a = p.parse_args(); os.makedirs(a.out, exist_ok=True); tmp = tempfile.mkdtemp()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, tmp + "/f_%04d.png"], check=True)
    files = sorted(glob.glob(tmp + "/f_*.png")); rgb = [np.asarray(Image.open(f).convert("RGB")) for f in files]; n = len(files)
    keys = [clean(flat_key(x).astype(float)) for x in rgb]
    # width of the arm band (35-60 % of the height): the angle signal
    box = [np.argwhere(k > .5) for k in keys]; top = np.median([b[:, 0].min() for b in box]); bot = np.median([b[:, 0].max() for b in box]); H = bot - top
    band = [k[int(top + .35 * H):int(top + .60 * H)] > .5 for k in keys]
    w = np.array([np.ptp(np.where(b.any(0))[0]) for b in band], float); w = ni.gaussian_filter1d(w, 1.2)
    if a.frames:
        card = {k: int(v) for k, v in (s.split("=") for s in a.frames.split(","))}
    else:
        q = n // 4
        l = int(np.argmin(w[: n // 2])); r = int(n // 2 + np.argmin(w[n // 2:]))
        f0 = keys[0][:, ::-1] > .5
        cand = range(l + q // 3, r - q // 3)
        iou = [(f0 & (keys[i] > .5)).sum() / (f0 | (keys[i] > .5)).sum() for i in cand]
        card = {"front": 0, "left": l, "back": int(cand[int(np.argmax(iou))]), "right": r}
    xs = [card["front"], card["left"], card["back"], card["right"], n - 1]
    # Generated turns ease in and out, so the angle between cardinals comes from the measured width, not from time:
    # an arm band of width A seen from the front and D from the side measures sqrt(A^2 cos^2 + D^2 sin^2).
    ang = np.empty(n)
    for q, (i, j) in enumerate(zip(xs[:-1], xs[1:])):
        d, f = (j, i) if q % 2 == 0 else (i, j); s2 = np.clip((w[f] ** 2 - w[i:j + 1] ** 2) / max(w[f] ** 2 - w[d] ** 2, 1), 0, 1)
        t = np.degrees(np.arcsin(np.sqrt(s2))); ang[i:j + 1] = np.maximum.accumulate(90 * q + (t if q % 2 == 0 else 90 - t))
    want = {k: v for k, v in card.items()}
    if a.every:
        for d in np.arange(a.every, 360, a.every):
            if d % 90: want[f"a{int(d):03d}"] = int(np.argmin(np.abs(ang - d)))
    names = list(want); idx = [want[k] for k in names]
    if a.no_birefnet:
        masks = [keys[i] for i in idx]
    else:
        masks = [clean(m) * np.maximum(ni.binary_dilation(keys[i] > .5, iterations=2), m > .9) for m, i in zip(birefnet([files[i] for i in idx], tmp), idx)]
    # one scale and one axis for all: feet/top from the median box, axis from the frame centre of the front box
    bb = [np.argwhere(m > .5) for m in masks]; t = min(b[:, 0].min() for b in bb); bo = max(b[:, 0].max() for b in bb)
    fb = bb[names.index("front")]; axis = (fb[:, 1].min() + fb[:, 1].max()) / 2
    ext = max(bo - t, 2 * max(max(axis - b[:, 1].min(), b[:, 1].max() - axis) for b in bb)); side = ext * a.pad
    x0, y0 = axis - side / 2, (t + bo) / 2 - side / 2; meta = {}
    for k, i, m in zip(names, idx, masks):
        im = Image.fromarray(np.dstack([rgb[i], (m * 255).astype(np.uint8)]))
        im = im.transform((a.size, a.size), Image.AFFINE, (side / a.size, 0, x0, 0, side / a.size, y0), Image.BICUBIC)
        im.save(f"{a.out}/{k}.png"); meta[k] = {"frame": int(i), "angle": round(float(ang[i]), 1)}
    json.dump({"video": os.path.basename(a.video), "size": a.size, "px_per_height": a.size / side * (bo - t), "crop": [x0, y0, side], "views": meta, "arm_width": w.round(1).tolist(), "angle_per_frame": ang.round(1).tolist()},
              open(a.out + "/views.json", "w"), indent=1)
    order = sorted(names, key=lambda k: meta[k]["angle"])
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sheet.py"), a.out + "/_sheet.png", "520"] + [f"{a.out}/{k}.png" for k in order], check=True)
    print({k: meta[k] for k in order}); shutil.rmtree(tmp)


main()
