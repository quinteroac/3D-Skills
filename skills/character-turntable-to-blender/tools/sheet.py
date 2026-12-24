#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Contact sheet: sheet.py OUT.png HEIGHT img1 img2 ...   (images side by side, labelled with their file name)"""
import sys, os
from PIL import Image, ImageDraw
if len(sys.argv) < 4 or sys.argv[1] in ("-h", "--help"): raise SystemExit(__doc__)
out, h = sys.argv[1], int(sys.argv[2])
ims = []
for p in sys.argv[3:]:
    im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, (200, 200, 200, 255)); bg.alpha_composite(im)
    im = bg.convert("RGB").resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
    ImageDraw.Draw(im).text((6, 4), os.path.splitext(os.path.basename(p))[0], fill=(200, 0, 80)); ims.append(im)
s = Image.new("RGB", (sum(i.width for i in ims) + 6 * (len(ims) - 1), h), "white"); x = 0
for i in ims: s.paste(i, (x, 0)); x += i.width + 6
s.save(out)
