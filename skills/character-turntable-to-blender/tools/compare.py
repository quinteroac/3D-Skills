#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Compare Blender renders with the turntable views: compare.py VIEWS_DIR RENDER_PREFIX OUT.png [front=0,left=90,...]

Renders come from shots.py (PREFIX_000.png ...). Both are scaled to the same height, feet and turn axis aligned.
Per view: reference | render | overlay (red = only in the reference, blue = only in the render). Prints the silhouette
IoU and, per tenth of the height, how much wider (+) or narrower (-) the render is, in % of the total height.
"""
import sys
import numpy as np
from PIL import Image
if len(sys.argv) < 4 or sys.argv[1] in ("-h", "--help"): raise SystemExit(__doc__)
views, prefix, out = sys.argv[1:4]; M = dict(p.split("=") for p in (sys.argv[4] if len(sys.argv) > 4 else "front=0,a045=45,left=90,back=180,right=270").split(","))
H, S = 900, 1000; cols = []


def norm(p):
    im = Image.open(p).convert("RGBA"); a = np.asarray(im)[..., 3] > 128; r = np.where(a.sum(1) > 2)[0]; t, b = r[0], r[-1]; k = (b - t) / H; w = 760 * k; cx = im.width / 2
    return im.transform((760, S), Image.AFFINE, (k, 0, cx - w / 2, 0, k, t - 50 * k), Image.BICUBIC)


for v, g in M.items():
    try: a, b = norm(f"{views}/{v}.png"), norm(f"{prefix}_{int(g):03d}.png")
    except FileNotFoundError: continue
    A, B = (np.asarray(x)[..., 3] > 128 for x in (a, b)); best = max(range(-25, 26), key=lambda d: (A & np.roll(B, d, 1)).sum()); B = np.roll(B, best, 1); b = Image.fromarray(np.roll(np.asarray(b), best, 1))
    iou = (A & B).sum() / (A | B).sum(); w = lambda m, i: np.mean([np.ptp(np.where(r)[0]) if r.any() else 0 for r in m[50 + i * 90:50 + (i + 1) * 90]])
    print(f"{v:6s} IoU {iou:.3f}  shift {best:+d}px  width diff top->feet:", " ".join(f"{(w(B, i) - w(A, i)) / H * 100:+.1f}" for i in range(10)))
    o = np.full((S, 760, 3), 255, np.uint8); o[A & B] = (205, 205, 210); o[A & ~B] = (230, 60, 60); o[B & ~A] = (60, 90, 230)
    for im in (a, b): bg = Image.new("RGBA", im.size, (207, 207, 206, 255)); bg.alpha_composite(im); cols.append(np.asarray(bg.convert("RGB")))
    cols.append(o)
Image.fromarray(np.hstack(cols)).save(out)
