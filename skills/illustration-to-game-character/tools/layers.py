#!/usr/bin/env python3
"""One drawing of a character -> separate layers with the hidden parts painted in (See-Through in ComfyUI).

  layers.py capas/pose_b.png --out capas/b [--resolution 1280] [--steps 30] [--seed 42]

Input: the character alone, cut out (key.py) or on a flat background. Output: <out>/<part>.png (front_hair, back_hair, face, topwear, bottomwear...),
cropped, with a JSON next to each one holding its box in the input picture, and <out>/_layers.json with the depth order (0 = nearest).
Needs the node pack github.com/jtydhr88/ComfyUI-See-through; it downloads its models on first use.
"""
import argparse, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("src"); p.add_argument("--out", required=True); p.add_argument("--resolution", type=int, default=1280); p.add_argument("--steps", type=int, default=30); p.add_argument("--seed", type=int, default=42)
a = p.parse_args(); w, h = struct.unpack(">II", open(a.src, "rb").read(24)[16:24])
g = c.Graph(); local = lambda node, word: next((x for x in c.options(node, "model") if word in x and "/" not in x), None) or next(x for x in c.options(node, "model") if word in x and "nf4" not in x)
g.add("i", "LoadImage", image=c.upload(a.src))
g.add("flat", "EmptyImage", width=w, height=h, batch_size=1, color=0x808080); g.add("inv", "InvertMask", mask=["i", 1])
g.add("im", "ImageCompositeMasked", destination=["flat", 0], source=["i", 0], x=0, y=0, resize_source=False, mask=["inv", 0])
g.add("l", "SeeThrough_LoadLayerDiffModel", model=local("SeeThrough_LoadLayerDiffModel", "layerdiff3d")); g.add("d", "SeeThrough_LoadDepthModel", model=local("SeeThrough_LoadDepthModel", "marigold"))
g.add("gl", "SeeThrough_GenerateLayers", image=["im", 0], layerdiff_model=["l", 0], seed=a.seed, resolution=a.resolution, num_inference_steps=a.steps)
g.add("gd", "SeeThrough_GenerateDepth", layers=["gl", 0], depth_model=["d", 0], seed=a.seed, resolution_depth=768)
g.add("pp", "SeeThrough_PostProcess", layers_depth=["gd", 0], tblr_split=True, use_lama=True); g.add("s", "SeeThrough_SavePSD", parts=["pp", 0], filename_prefix="seethrough")
g.add("show", "PreviewAny", source=["s", 0]); g.add("pv", "SaveImage", images=["pp", 1], filename_prefix="25d/layers")
o = c.run(g); info = os.path.basename(o["show"]["text"][0]); os.makedirs(a.out, exist_ok=True)
d = json.load(open(c.fetch(dict(filename=info, subfolder="", type="output"), a.out + "/_raw.json"))); os.remove(a.out + "/_raw.json")
R = d["width"]; side = max(w, h); k = side / R; ox, oy = (side - w) / 2, (side - h) / 2; res = []      # the node pads the picture to a square
for L in sorted(d["layers"], key=lambda q: q["depth_median"]):
    n = L["name"].replace(" ", "_").replace("-", "_"); c.fetch(dict(filename=L["filename"], subfolder="", type="output"), f"{a.out}/{n}.png")
    box = [L["left"] * k - ox, L["top"] * k - oy, L["right"] * k - ox, L["bottom"] * k - oy]; json.dump({"src": [w, h], "box": box}, open(f"{a.out}/{n}.json", "w"))
    res.append({"name": n, "depth": round(L["depth_median"], 4), "box": [round(x, 1) for x in box]}); print(f"{n:14s} depth {L['depth_median']:.3f}  box {[round(x) for x in box]}")
json.dump(res, open(a.out + "/_layers.json", "w"), indent=1); c.fetch(c.files(o, "pv")[0], a.out + "/_preview.png")
