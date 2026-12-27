#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Picture with a labelled grid, to read landmark positions as fractions u,v:  grid.py in.png out.jpg [--crop u0,v0,u1,v1] [--step .05] [--width 1000] [--px]
For a cut-out from key.py the grid is that of its SOURCE picture (read from the JSON next to it), so the numbers can go straight into mask.py, patch.py and zoom.py. --px writes pixels instead: those are the positions that puppet.json uses."""
import argparse, json, os
from PIL import Image, ImageDraw, ImageFont
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("src"); p.add_argument("out"); p.add_argument("--crop", default="0,0,1,1"); p.add_argument("--step", type=float, default=.05); p.add_argument("--width", type=int, default=1000); p.add_argument("--px", action="store_true"); a = p.parse_args()
im = Image.open(a.src).convert("RGBA"); j = os.path.splitext(a.src)[0] + ".json"
if os.path.exists(j): d = json.load(open(j)); c = Image.new("RGBA", tuple(d["src"])); c.paste(im, tuple(round(x) for x in d["box"][:2])); im = c
W, H = im.size; u0, v0, u1, v1 = map(float, a.crop.split(",")); bg = Image.new("RGBA", im.size, (110, 125, 140, 255)); bg.alpha_composite(im)
im = bg.convert("RGB").crop((int(u0 * W), int(v0 * H), int(u1 * W), int(v1 * H))); k = a.width / im.width; im = im.resize((a.width, round(im.height * k)), Image.LANCZOS)
g = ImageDraw.Draw(im); f = ImageFont.load_default(18); s = a.step
for i in range(int(1 / s) + 1):
    x, y = (i * s - u0) * W * k, (i * s - v0) * H * k
    if 0 <= x < im.width: g.line([(x, 0), (x, im.height)], fill=(255, 230, 0), width=1); g.text((x + 2, 2), f"{i * s * W:.0f}" if a.px else f"{i * s:.3g}", fill=(255, 255, 0), font=f)
    if 0 <= y < im.height: g.line([(0, y), (im.width, y)], fill=(0, 255, 255), width=1); g.text((2, y + 2), f"{i * s * H:.0f}" if a.px else f"{i * s:.3g}", fill=(0, 255, 255), font=f)
im.save(a.out); print(a.out)
