#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Gives a character that was redrawn from a video frame the light of that frame, area by area, and keeps the new line work.

  relight.py frame.png cutout.png out.png [--radius .03] [--amount 1]

frame    the same picture that was given to h3.py edit.
cutout   key.py output; the JSON next to it says where it sits. The JSON is copied next to out.
radius   size of the areas, in heights of the frame. Image models draw a backlit character much too bright; at the next change of
         drawing that shows as a flash."""
import argparse, json, os, shutil
import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, gaussian_filter as g
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = ap.add_argument
A("frame"); A("cutout"); A("out"); A("--radius", type=float, default=.03); A("--amount", type=float, default=1); a = ap.parse_args()
js = lambda p: os.path.splitext(p)[0] + ".json"; j = json.load(open(js(a.cutout))); x0, y0, x1, y1 = j["box"]; im = np.asarray(Image.open(a.cutout).convert("RGBA"), np.float32) / 255
fr = np.asarray(Image.open(a.frame).convert("RGB").resize(j["src"], Image.LANCZOS), np.float32)[y0:y1, x0:x1] / 255; al = im[..., 3]; r = a.radius * j["src"][1]; s = 4      # quarter size is plenty for the light
low = lambda c: (c[::s, ::s, :3] ** 2.2) @ (.2126, .7152, .0722); w = binary_erosion(al > .9, iterations=max(2, int(r / 6)))[::s, ::s] + .02 * (al[::s, ::s] > .5); f, d = low(fr), low(im); top = np.quantile(d[w > .5], .985)
w = w * (d < top); blur = lambda q: g(q * w, r / s) / np.maximum(g(w.astype(float), r / s), 1e-6); k = np.clip((blur(f) + 2e-3) / (blur(d) + 2e-3), .25, 1.5) ** a.amount
k = g(np.where(g((w > 0).astype(float), r / s) > .01, k, np.median(k[w > .5])), r / s / 2); K = np.asarray(Image.fromarray(k.astype(np.float32)).resize((im.shape[1], im.shape[0]), Image.BICUBIC))
hi = np.clip((im[..., :3] ** 2.2) @ (.2126, .7152, .0722) / max(top, 1e-3) - .6, 0, 1) * .6; hi = np.maximum(hi, np.clip((im[..., :3].max(-1) ** 2.2 - .5) / .3, 0, 1) * .9)[..., None]      # rim light, teeth and, above all, glowing eyes and horns keep their own
K = K[..., None] * (1 - hi) + hi
out = np.concatenate([np.clip(im[..., :3] * K ** (1 / 2.2), 0, 1), al[..., None]], -1); Image.fromarray((out * 255 + .5).astype(np.uint8)).save(a.out)
if js(a.out) != js(a.cutout): shutil.copy(js(a.cutout), js(a.out))
print(f"{a.out}   light x{np.quantile(k[w > .5], .05):.2f} .. x{np.quantile(k[w > .5], .95):.2f}   middle x{np.median(k[w > .5]):.2f}")
