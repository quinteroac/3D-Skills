#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Green screen -> clean transparent PNG. Exact un-mixing, so hair tips keep soft edges with no green fringe.

  key.py in.png out.png [--split] [--min-area .0005] [--pad 16] [--low .06] [--high .92] [--like other.json] [--full] [--holes mask.png]

--split      writes every separate object as out_00.png, out_01.png... (left to right, top to bottom).
--place      the picture is an enlarged area made with zoom.py: --place x0,y0,x1,y1 --canvas WxH put the cut-out back where it belongs.
--like       crops to the box of another cut-out: for expressions and layers that must line up pixel by pixel with it.
--full       does not crop: front.py compares pictures of the same size.
A JSON next to each output keeps its box in the source picture: {"src":[W,H],"box":[x0,y0,x1,y1]}.
The colour under transparent pixels is filled from the nearest opaque ones, so texture filtering never pulls in green or black.
"""
import argparse, json, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("src"); p.add_argument("out"); p.add_argument("--split", action="store_true"); p.add_argument("--min-area", type=float, default=.0005)
p.add_argument("--pad", type=int, default=16); p.add_argument("--low", type=float, default=.06); p.add_argument("--high", type=float, default=.92)
p.add_argument("--like"); p.add_argument("--full", action="store_true"); p.add_argument("--place", help="the source is an enlarged area: its box x0,y0,x1,y1 in the master, printed by zoom.py"); p.add_argument("--canvas", help="WxH of the master, with --place"); p.add_argument("--holes", help="picture of the same size as the source: white = cut out (eye openings from eyes.py)"); a = p.parse_args()
im = np.asarray(Image.open(a.src).convert("RGB")).astype(np.float32) / 255
border = np.concatenate([im[:6].reshape(-1, 3), im[-6:].reshape(-1, 3), im[:, :6].reshape(-1, 3), im[:, -6:].reshape(-1, 3)])
bg = np.median(border, 0); ex = lambda c: c[..., 1] - np.maximum(c[..., 0], c[..., 2])
if ex(bg) < .25: raise SystemExit(f"The border is not green (median {bg.round(2)}). Generate the picture again on #00FF00.")
E = ex(im); sure = (E > .55 * ex(bg)) & (im[..., 1] > 1.8 * np.maximum(im[..., 0], im[..., 2]))      # generated greens are never flat: measure it area by area
sure = nd.binary_erosion(sure, iterations=3, border_value=1); r = max(im.shape[:2]) / 90; k = nd.gaussian_filter(sure.astype(np.float32), r)
fld = np.stack([nd.gaussian_filter(im[..., i] * sure, r) / np.maximum(k, 1e-4) for i in range(3)], -1); i = nd.distance_transform_edt(k < .02, return_distances=False, return_indices=True)
bg = fld[i[0], i[1]]; t = np.clip(E / np.maximum(ex(bg), .1), 0, 1)     # share of background in every pixel
al = np.clip((1 - t - a.low) / (a.high - a.low), 0, 1)
rgb = np.clip((im - bg * t[..., None]) / np.maximum(1 - t, .05)[..., None], 0, 1)
rgb[..., 1] = np.minimum(rgb[..., 1], np.maximum(rgb[..., 0], rgb[..., 2]))      # what is left of the green spill
edge = nd.gaussian_filter((al < .97).astype(np.float32), 1.5) > .02; rgb[..., 1] = np.where(edge, np.minimum(rgb[..., 1], (rgb[..., 0] + rgb[..., 2]) / 2), rgb[..., 1])      # red over green turns olive
if a.holes: al = al * (1 - np.asarray(Image.open(a.holes).convert('L')).astype(np.float32) / 255)
lab, n = nd.label(al > .15); area = nd.sum_labels(np.ones_like(al), lab, range(1, n + 1)) if n else np.zeros(0)
keep = np.flatnonzero(area > a.min_area * al.size) + 1
if not len(keep): raise SystemExit("Nothing left after keying")
dist, own = nd.distance_transform_edt(lab == 0, return_indices=True); near = np.where(dist < 10, lab[own[0], own[1]], 0)      # the soft edge belongs to the nearest object


def save(mask, path):
    A = al * mask; ys, xs = np.where(A > .02); H, W = A.shape
    x0, y0, x1, y1 = max(xs.min() - a.pad, 0), max(ys.min() - a.pad, 0), min(xs.max() + 1 + a.pad, W), min(ys.max() + 1 + a.pad, H)
    if a.full: x0, y0, x1, y1 = 0, 0, W, H
    if a.like: x0, y0, x1, y1 = json.load(open(a.like))["box"]
    A, C = A[y0:y1, x0:x1], rgb[y0:y1, x0:x1]
    i = nd.distance_transform_edt(A < .85, return_distances=False, return_indices=True)
    C = np.where((A < .85)[..., None], C[i[0], i[1]] * (1 - A[..., None]) + C * A[..., None], C)
    Image.fromarray((np.dstack([C, A]) * 255 + .5).astype(np.uint8)).save(path)
    src, box = [W, H], [int(x0), int(y0), int(x1), int(y1)]
    if a.place: src = [int(q) for q in a.canvas.split("x")]; P = [float(q) for q in a.place.split(",")]; f = lambda x, y: [round((P[0] + x / W * (P[2] - P[0])) * src[0], 3), round((P[1] + y / H * (P[3] - P[1])) * src[1], 3)]; box = f(x0, y0) + f(x1, y1)
    json.dump({"src": src, "box": box}, open(os.path.splitext(path)[0] + ".json", "w"))
    print(path, f"{x1 - x0}x{y1 - y0} at {x0},{y0}")


if not a.split: save(np.isin(near, keep), a.out)
else:
    c = {k: nd.center_of_mass(lab == k) for k in keep}; row = al.shape[0] / 2
    root, e = os.path.splitext(a.out)
    for i, k in enumerate(sorted(keep, key=lambda k: (int(c[k][0] // row) if len(keep) > 3 else 0, c[k][1]))): save(near == k, f"{root}_{i:02d}{e}")
