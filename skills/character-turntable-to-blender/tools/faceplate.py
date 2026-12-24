#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Face plates -> face textures: faceplate.py OUT_DIR base.png [expression.png ...]

A face plate is a front view of the bald head with the whole face visible. This removes the outline, ears, neck and
background and extends the skin outwards, so the picture can be projected on the head from the front without dark borders.
All the plates use the mask of the first one, so expressions line up. Prints the chin row and the face centre, which the
Blender script needs to place the texture.
"""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ni
if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"): raise SystemExit(__doc__)
out, files = sys.argv[1], sys.argv[2:]; os.makedirs(out, exist_ok=True)
a = np.asarray(Image.open(files[0]).convert("RGB")).astype(float); H, W = a.shape[:2]; lum = a.mean(2)
skin = np.median(a[int(H * .3):int(H * .45), int(W * .42):int(W * .58)].reshape(-1, 3), 0)
wall = ni.binary_dilation(lum < 110, iterations=2); lab, _ = ni.label(~wall); face = ni.binary_fill_holes(lab == lab[int(H * .4), W // 2])
# the neck shadow and ears are outside the outline; keep only what is enclosed by it
face = ni.binary_opening(face, iterations=6); inner = ni.binary_erosion(face, iterations=max(6, H // 220))
ys, xs = np.where(face); chin = ys.max(); cx = (xs[ys > chin - H // 60].min() + xs[ys > chin - H // 60].max()) / 2
d = ni.distance_transform_edt(~inner)
for f in files:
    b = np.asarray(Image.open(f).convert("RGB").resize((W, H), Image.LANCZOS)).astype(float)
    ink = ni.binary_dilation(b.min(2) < 150, iterations=4)                       # lashes must not bleed outwards
    idx = ni.distance_transform_edt(~(inner & ~ink), return_distances=False, return_indices=True); e = b[idx[0], idx[1]]
    k = np.clip(d / (H * .03), 0, 1)[..., None]; e = np.where(inner[..., None], b, e * (1 - k) + skin * k)
    soft = ni.gaussian_filter(e, (3, 3, 0)); w = np.clip(d / 3, 0, 1)[..., None]; e = e * (1 - w) + soft * w
    p = f"{out}/{os.path.splitext(os.path.basename(f))[0]}.png"; Image.fromarray(e.round().clip(0, 255).astype(np.uint8)).save(p); print(p)
print("size", W, H, "chin_row", int(chin), "centre_x", round(float(cx), 1), "skin #%02X%02X%02X" % tuple(int(v) for v in skin))
