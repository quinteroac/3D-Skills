#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Replace a nearly plain background with one exact colour: flatten.py IN OUT [--color CFCFCE] [--scale 1.0]
--scale 0.92 also shrinks the figure inside the same canvas, to leave room for the turn."""
import argparse, numpy as np
from PIL import Image
from scipy import ndimage as ni
p = argparse.ArgumentParser(description=__doc__); p.add_argument("inp"); p.add_argument("out"); p.add_argument("--color", default="CFCFCE")
p.add_argument("--scale", type=float, default=1.0); p.add_argument("--tol", type=float, default=16); a = p.parse_args()
im = np.asarray(Image.open(a.inp).convert("RGB")).astype(float); c = np.array([int(a.color[i:i + 2], 16) for i in (0, 2, 4)], float)
b = np.concatenate([im[:6].reshape(-1, 3), im[:, :6].reshape(-1, 3), im[:, -6:].reshape(-1, 3)]); near = np.abs(im - np.median(b, 0)).max(2) < a.tol
lab, n = ni.label(near); size = ni.sum(near, lab, range(1, n + 1)); edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
keep = [i for i in range(1, n + 1) if i in edge or size[i - 1] > 400]     # outside, plus see-through gaps between hair and body
m = ni.gaussian_filter(np.isin(lab, keep).astype(float), .8)[..., None]; o = im * (1 - m) + c * m
o = Image.fromarray(o.round().clip(0, 255).astype(np.uint8)); W, H = o.size
if a.scale != 1:
    s = o.resize((round(W * a.scale), round(H * a.scale)), Image.LANCZOS); o = Image.new("RGB", (W, H), tuple(int(x) for x in c)); o.paste(s, ((W - s.width) // 2, (H - s.height) // 2))
o.save(a.out)
