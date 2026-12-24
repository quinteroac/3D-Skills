#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Edits a small area with the full resolution of the edit model, and puts it back in its place:

  zoom.py cut   ref/face.png ref/face_zoom.png --box .28,.12,.75,.44 --size 1536x1536      enlarge that area (keep the proportions of --size)
  zoom.py paste ref/face.png drafts/smile.png ref/face_smile.png --box .28,.12,.75,.44     the edited area back into the whole drawing

--box: x0,y0,x1,y1 as fractions. cut widens the box where needed to match the shape of --size and prints the exact box to use for paste."""
import argparse
from PIL import Image
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
c = s.add_parser("cut"); c.add_argument("src"); c.add_argument("out"); c.add_argument("--box", required=True); c.add_argument("--size", default="1536x1536")
c = s.add_parser("paste"); c.add_argument("src"); c.add_argument("piece"); c.add_argument("out"); c.add_argument("--box", required=True); a = p.parse_args()
im = Image.open(a.src).convert("RGB"); W, H = im.size; x0, y0, x1, y1 = [float(q) * k for q, k in zip(a.box.split(","), (W, H, W, H))]
if a.do == "cut":
    w, h = map(int, a.size.split("x")); bw, bh = x1 - x0, y1 - y0; g = max(bw / w, bh / h); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; bw, bh = round(w * g), round(h * g)
    x0, y0 = round(min(max(0, cx - bw / 2), W - bw)), round(min(max(0, cy - bh / 2), H - bh)); im.crop((x0, y0, x0 + bw, y0 + bh)).resize((w, h), Image.LANCZOS).save(a.out)
    print(a.out, f"--box {x0 / W:.6f},{y0 / H:.6f},{(x0 + bw) / W:.6f},{(y0 + bh) / H:.6f}")
else:
    x0, y0, x1, y1 = map(round, (x0, y0, x1, y1)); im.paste(Image.open(a.piece).convert("RGB").resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0)); im.save(a.out); print(a.out)
