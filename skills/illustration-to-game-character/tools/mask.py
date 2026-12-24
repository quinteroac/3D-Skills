#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Keeps only a hand-drawn region of a picture and paints the rest flat green, so that the edit model cannot guess wrong which piece you mean:

  mask.py ref/master.png ref/arm_rough.png --keep ".24,.39 .30,.40 .31,.53 .25,.79 .10,.70" [--keep "..."] [--drop "..."]
  mask.py capas/back_hair.png capas/back_hair.png --drop "0,0 1,0 1,.2 0,.2" [--soft 20]      a cut-out from key.py: erases a region with a soft edge, and trims what is left empty

Points are fractions x,y of the picture (read them with grid.py). Draw it a little loose: the edit cleans the edge and completes what was hidden. For a cut-out the fractions are
those of the master, read from the JSON next to it."""
import argparse, json, os
from PIL import Image, ImageChops, ImageDraw, ImageFilter
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("src"); p.add_argument("out"); p.add_argument("--keep", action="append", default=[]); p.add_argument("--soft", type=float, default=20); p.add_argument("--drop", action="append", default=[]); a = p.parse_args()
im = Image.open(a.src); j = os.path.splitext(a.src)[0] + ".json"; cut = im.mode == "RGBA" and os.path.exists(j); J = json.load(open(j)) if cut else {"src": im.size, "box": [0, 0, *im.size]}
(W, H), (x0, y0, x1, y1) = J["src"], J["box"]; k = im.width / (x1 - x0); m = Image.new("L", im.size, 0 if a.keep else 255); d = ImageDraw.Draw(m); P = lambda s: [((float(q.split(",")[0]) * W - x0) * k, (float(q.split(",")[1]) * H - y0) * k) for q in s.split()]
for s in a.keep: d.polygon(P(s), fill=255)
for s in a.drop: d.polygon(P(s), fill=0)
if cut:
    im.putalpha(ImageChops.multiply(im.getchannel("A"), m.filter(ImageFilter.GaussianBlur(a.soft)))); b = im.getchannel("A").point(lambda v: 255 * (v > 4)).getbbox()
    if not b: raise SystemExit("Nothing left after the drop")
    b = [max(0, b[0] - 8), max(0, b[1] - 8), min(im.width, b[2] + 8), min(im.height, b[3] + 8)]; im.crop(b).save(a.out)
    json.dump({"src": J["src"], "box": [x0 + b[0] / k, y0 + b[1] / k, x0 + b[2] / k, y0 + b[3] / k]}, open(os.path.splitext(a.out)[0] + ".json", "w"))
else: im = im.convert("RGB"); o = Image.new("RGB", im.size, (0, 255, 0)); o.paste(im, mask=m); o.save(a.out)
print(a.out)
