#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""What changes between two versions of the same drawing, as a small transparent patch (mouth shapes, closed eyes, brows):

  patch.py base.png variant.png out.png --box .42,.34,.62,.39 [--thr .06] [--grow 6] [--feather 4] [--all] [--biggest] [--place x0,y0,x1,y1 --canvas 1792x2688]

base    = the drawing that will be underneath, for example the face without a mouth
variant = the same drawing with the new mouth, from h3.py edit
The variant is first shifted and tinted until it agrees with the base around the change, so the patch has no visible edge. --all keeps the whole
box instead of only what changed; --biggest keeps only the largest change, for a brow whose box also touches the tip of a lash. When both pictures are an enlarged area from zoom.py, --place is the box it printed and --canvas the size of the master: the patch keeps the extra
resolution and still lands in its place. If base has transparency (a cut-out from key.py), its JSON gives the position in the master."""
import argparse, json, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("base"); p.add_argument("variant"); p.add_argument("out"); p.add_argument("--box", required=True); p.add_argument("--thr", type=float, default=.06); p.add_argument("--grow", type=int, default=6)
p.add_argument("--feather", type=float, default=4); p.add_argument("--all", action="store_true"); p.add_argument("--biggest", action="store_true"); p.add_argument("--place"); p.add_argument("--canvas"); a = p.parse_args()


def full(f):
    im = Image.open(f).convert("RGBA"); j = os.path.splitext(f)[0] + ".json"
    if os.path.exists(j): d = json.load(open(j)); c = Image.new("RGBA", tuple(d["src"])); c.paste(im, tuple(round(x) for x in d["box"][:2])); im = c
    return np.asarray(im).astype(np.float32)[..., :3] / 255


A, Bv = full(a.base), full(a.variant); H, W = A.shape[:2]
if Bv.shape != A.shape: raise SystemExit(f"different sizes: {A.shape} and {Bv.shape}")
u0, v0, u1, v1 = map(float, a.box.split(",")); m = 60; x0, y0, x1, y1 = [int(round(q)) for q in (u0 * W, v0 * H, u1 * W, v1 * H)]; X0, Y0, X1, Y1 = max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m)
A, Bv = A[Y0:Y1, X0:X1], Bv[Y0:Y1, X0:X1]; ins = np.zeros(A.shape[:2], bool); ins[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = True
best = (9, 0, 0)                                                         # shift that makes the unchanged pixels agree
for s, r in ((1., 4), (.25, 3)):
    c = best[1:]
    for dy in np.arange(-r, r + 1) * s + c[0]:
        for dx in np.arange(-r, r + 1) * s + c[1]:
            e = np.abs(nd.shift(Bv.mean(-1), (dy, dx), order=1, mode="nearest") - A.mean(-1)); q = np.sort(e.ravel())[:int(e.size * .8)].mean()
            if q < best[0] - 1e-6: best = (q, dy, dx)
Bv = nd.shift(Bv, (*best[1:], 0), order=1 if best[1:] != (0, 0) else 0, mode="nearest"); d = A - Bv; same = np.abs(d).max(-1) < a.thr; same = (same & ~nd.binary_dilation(nd.binary_opening(~same, iterations=2), iterations=14)).astype(np.float32)      # the tint is measured away from the change, or a white eye would colour the skin that replaces it
blur = lambda q: nd.gaussian_filter(q, 18) + 1e-3 * nd.gaussian_filter(q, 70); k = blur(same); off = np.stack([blur(d[..., i] * same) / np.maximum(k, 1e-7) for i in range(3)], -1) * np.clip(k / 1e-5, 0, 1)[..., None]
Bv = np.clip(Bv + off, 0, 1); ch = (nd.gaussian_filter(np.abs(A - Bv).max(-1), 1) > a.thr) & ins
if a.all: ch = ins.copy()
else:
    lab, n = nd.label(nd.binary_closing(ch, iterations=4)); area = nd.sum_labels(ch, lab, range(1, n + 1)); ch = nd.binary_fill_holes(np.isin(lab, np.flatnonzero(area > max(30, (.99 if a.biggest else .02) * area.max(initial=0))) + 1))
al = np.clip(nd.gaussian_filter(nd.binary_dilation(ch, iterations=a.grow).astype(np.float32), a.feather) * 1.15 - .05, 0, 1)
ys, xs = np.where(al > .01)
if not len(ys): raise SystemExit("nothing changes inside the box")
s = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; Image.fromarray((np.dstack([Bv, al])[s] * 255 + .5).astype(np.uint8)).save(a.out)
box = [int(X0 + xs.min()), int(Y0 + ys.min()), int(X0 + xs.max() + 1), int(Y0 + ys.max() + 1)]; src = [W, H]
if a.place: src = [int(q) for q in a.canvas.split("x")]; P = [float(q) for q in a.place.split(",")]; at = lambda x, y: [(P[0] + x / W * (P[2] - P[0])) * src[0], (P[1] + y / H * (P[3] - P[1])) * src[1]]; box = [round(q, 3) for q in at(*box[:2]) + at(*box[2:])]
json.dump({"src": src, "box": box}, open(os.path.splitext(a.out)[0] + ".json", "w")); print(a.out, f"{box[2] - box[0]:.0f}x{box[3] - box[1]:.0f} at {box[0]:.0f},{box[1]:.0f}   shift {best[2]:+.2f},{best[1]:+.2f} px")
