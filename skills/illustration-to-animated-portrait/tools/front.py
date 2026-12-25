#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""The part of a drawing that lies in front:  front.py full.png head.png body.png out.png [--alt other.png out2.png] [--drop "x,y x,y ..."]

full = the whole character; head = only head and hair; body = only the costume (all from key.py --like the same JSON). The result keeps the
pixels of `full` that look like `head` and not like `body`: face, horns, and the strands that fall over the clothes. Stacked as
head (behind) + body + result, it gives back the original drawing, and every piece can move on its own. --alt cuts other expressions
with the same mask, for example the hair alone, which has no face behind its thin strands. --drop removes a region (fractions of the canvas): hair
that hangs beside the body and belongs to the back layer."""
import argparse, json, os, shutil
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
for x in ("full", "head", "body", "out"): p.add_argument(x)
p.add_argument("--alt", nargs=2, action="append", default=[]); p.add_argument("--drop", action="append", default=[]); p.add_argument("--min", type=int, default=1500); a = p.parse_args()
R = lambda f: np.asarray(Image.open(f).convert("RGBA")).astype(np.float32) / 255
F, Hd, B = R(a.full), R(a.head), R(a.body); blur = lambda x, s: nd.gaussian_filter(x, (s, s, 0) if x.ndim == 3 else s)


def miss(X):                                                             # how badly X explains the drawing, forgiving shifts of a few pixels
    f, x = blur(F[..., :3], 1), blur(X[..., :3], 1); best = np.full(f.shape[:2], 9., np.float32)
    for dy in (-3, 0, 3):
        for dx in (-3, 0, 3): best = np.minimum(best, np.abs(f - np.roll(x, (dy, dx), (0, 1))).mean(-1))
    return blur(best, 2.5)


m = (F[..., 3] > .1) & (Hd[..., 3] > .3) & ((B[..., 3] < .3) | (miss(Hd) < miss(B))); m = nd.binary_opening(nd.binary_closing(m, iterations=4), iterations=2)
def drop(m, n): l, c = nd.label(m); s = nd.sum_labels(m, l, range(c + 1)); return m & (s[l] >= n)
m = drop(m, a.min); m = ~drop(~m, a.min); soft = np.clip(nd.gaussian_filter(nd.binary_dilation(m, iterations=2).astype(np.float32), 1.3), 0, 1)
for d in a.drop:
    D = Image.new('L', m.shape[::-1], 0); J = json.load(open(os.path.splitext(a.full)[0] + '.json')); ImageDraw.Draw(D).polygon([(float(q.split(',')[0]) * J['src'][0] - J['box'][0], float(q.split(',')[1]) * J['src'][1] - J['box'][1]) for q in d.split()], fill=255)
    soft = soft * (1 - nd.gaussian_filter(np.asarray(D).astype(np.float32) / 255, 14))
for src, dst in [(a.full, a.out)] + a.alt:
    X = R(src); X[..., 3] *= soft; Image.fromarray((X * 255 + .5).astype(np.uint8)).save(dst); shutil.copy(os.path.splitext(a.full)[0] + ".json", os.path.splitext(dst)[0] + ".json"); print(dst, f"{(soft > .5).mean():.1%} of the box")
