#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Gives a repainted picture the colours of the original it came from (image models shift reds and greys a little).
  tint.py original.png repainted.png out.png [--apply other.png other_out.png ...]
Both show the same framing. Learns a smooth colour map from the pixels where the two agree in shape (new content is ignored) and applies it.
--apply uses the same map on more pictures from the same batch, keeping their alpha."""
import argparse, numpy as np
from PIL import Image
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("original"); ap.add_argument("repainted"); ap.add_argument("out"); ap.add_argument("--apply", nargs="*", default=[]); a = ap.parse_args()
small = lambda p: np.asarray(Image.open(p).convert("RGB").resize((384, round(384 * Image.open(a.repainted).height / Image.open(a.repainted).width)), Image.BOX), np.float32) / 255
def terms(c): r, g, b = c[..., 0], c[..., 1], c[..., 2]; return np.stack([r, g, b, r * r, g * g, b * b, r * g, r * b, g * b, r ** 3, g ** 3, b ** 3], -1)
o, p = small(a.original).reshape(-1, 3), small(a.repainted).reshape(-1, 3); X = terms(p); I = np.hstack([p, np.zeros((len(p), 9))]); w = np.ones(len(p)); M = None
sat = p.max(1) - p.min(1); w0 = 1 + 6 * sat                                                       # saturated colours are few: they count more
for _ in range(12):                                                                              # reweighted least squares: pixels that disagree drop out
    W = (w * w0)[:, None]; K = X.T @ (X * W); lam = 2e-3 * W.sum(); E = np.zeros((12, 3)); E[:3] = np.eye(3); M = np.linalg.solve(K + lam * np.eye(12), X.T @ (o * W) + lam * E)
    e = np.abs(X @ M - o).max(1); w = 1 / (1 + (e / .04) ** 4)
ok = w > .5; print(f"{ok.mean():.0%} of the picture used   error before {np.abs(p - o)[ok].mean() * 255:.1f}   after {np.abs(X @ M - o)[ok].mean() * 255:.1f} (of 255)")
def run(src, dst):
    im = Image.open(src); al = im.getchannel("A") if im.mode == "RGBA" else None; c = np.asarray(im.convert("RGB"), np.float32) / 255
    r = Image.fromarray((np.clip(np.concatenate([terms(q) @ M for q in np.array_split(c, 8)]), 0, 1) * 255 + .5).astype(np.uint8))
    if al: r.putalpha(al)
    r.save(dst); print(dst)
run(a.repainted, a.out)
for s, d in zip(a.apply[::2], a.apply[1::2]): run(s, d)
