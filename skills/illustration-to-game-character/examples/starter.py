#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""A small fox drawn with code, with every kind of part a puppet has: no AI model needed. Use it to check the computer and as a template.

  uv run -q --script examples/starter.py /tmp/fox
  blender -b --python-exit-code 1 --python tools/blender/puppet.py -- /tmp/fox/puppet.json --out /tmp/fox/export/fox --blend /tmp/fox/export/fox.blend
  tools/check.py /tmp/fox/export/fox
  python3 tools/web/page.py /tmp/fox/scene.json --puppet /tmp/fox/export/fox --out /tmp/fox/export/fox.html"""
import json, os, sys
from PIL import Image, ImageDraw
if len(sys.argv) != 2 or sys.argv[1].startswith("-"): raise SystemExit(__doc__)
OUT = sys.argv[1]; os.makedirs(OUT + "/layers", exist_ok=True); W, H, S = 1000, 1200, 2
INK, FUR, DARK, CREAM = "#3b2333", "#f08a3c", "#c9602a", "#fff1dd"


def layer(name, draw):                                                   # what key.py leaves: a cropped transparent PNG and a JSON with its box in the master
    im = Image.new("RGBA", (W * S, H * S)); draw(im, ImageDraw.Draw(im)); im = im.resize((W, H), Image.LANCZOS); b = im.getbbox(); b = [max(0, b[0] - 6), max(0, b[1] - 6), min(W, b[2] + 6), min(H, b[3] + 6)]
    im.crop(b).save(f"{OUT}/layers/{name}.png"); json.dump({"src": [W, H], "box": b}, open(f"{OUT}/layers/{name}.json", "w"))


oval = lambda d, x, y, rx, ry, fill, ink=INK, w=7: d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=ink, width=w * S if ink else 0)
poly = lambda d, pts, fill: (d.polygon([(x * S, y * S) for x, y in pts], fill=fill), d.line([(x * S, y * S) for x, y in pts + pts[:2]], fill=INK, width=7 * S, joint="curve"))
arc = lambda d, x, y, rx, ry, a, b, w=8: d.arc([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], a, b, fill=INK, width=w * S)
EYES = {"l": (405, 470), "r": (595, 470)}; RX, RY = 48, 58


def tail(im, d):
    for i in range(9): x, y, r = 640 + i * 24, 980 - i * i * 4.6, 46 + i * 5 - max(0, i - 6) * 26; oval(d, x, y, r + 7, r + 7, INK, None)
    for i in range(9): x, y, r = 640 + i * 24, 980 - i * i * 4.6, 46 + i * 5 - max(0, i - 6) * 26; oval(d, x, y, r, r, CREAM if i > 6 else FUR, None)


def head(im, d):
    oval(d, 500, 470, 235, 200, FUR); oval(d, 500, 560, 150, 95, CREAM, None); oval(d, 500, 530, 18, 13, INK, None)
    for x, y in EYES.values(): d.ellipse([(x - RX) * S, (y - RY) * S, (x + RX) * S, (y + RY) * S], fill=(0, 0, 0, 0))      # holes: the eyes are behind


layer("tail", tail)
layer("body", lambda im, d: (oval(d, 500, 890, 165, 235, FUR), oval(d, 500, 920, 95, 170, CREAM, None)))
for s, k in (("l", -1), ("r", 1)):
    x, y = EYES[s]
    layer(f"arm_{s}", lambda im, d: oval(d, 500 + k * 165, 880, 42, 120, DARK)); layer(f"ear_{s}", lambda im, d: (poly(d, [(500 + k * 95, 330), (500 + k * 190, 150), (500 + k * 235, 400)], FUR), d.polygon([((500 + k * a) * S, b * S) for a, b in ((130, 330), (185, 210), (212, 370))], fill=INK)))
    layer(f"white_{s}", lambda im, d: oval(d, x, y, RX + 10, RY + 10, "#ffffff", None)); layer(f"iris_{s}", lambda im, d: (oval(d, x, y, 30, 38, "#2f7f7a"), oval(d, x, y, 14, 20, INK, None), oval(d, x - 11, y - 16, 9, 9, "#ffffff", None)))
    layer(f"lid_{s}", lambda im, d: (oval(d, x, y, RX + 5, RY + 5, FUR, None), arc(d, x, y - 10, RX, RY, 20, 160, 9)))      # drawn closed; the blend shape rolls it up
layer("head", head)
layer("mouth_neutral", lambda im, d: (arc(d, 480, 572, 20, 14, 10, 170), arc(d, 520, 572, 20, 14, 10, 170))); layer("mouth_smile", lambda im, d: (arc(d, 470, 572, 30, 28, 0, 170), arc(d, 530, 572, 30, 28, 10, 180)))
layer("mouth_a", lambda im, d: oval(d, 500, 596, 36, 32, "#a83246")); layer("mouth_o", lambda im, d: oval(d, 500, 592, 18, 22, "#a83246")); layer("tuft", lambda im, d: poly(d, [(410, 300), (440, 210), (480, 262), (520, 190), (545, 262), (600, 225), (590, 305), (500, 340)], DARK))

HEAD = {"at": [500, 470], "size": [250, 215], "height": 150}; face = lambda n, bone="head", **k: {"name": n, "image": f"layers/{n}.png", "bones": [bone], "relief": [HEAD], "cell": 24, **k}
line = lambda x, y: [[x - RX - 8, y], [x + RX + 8, y]]; shape = lambda x, y: {"blink": {"drawn": 1, "from": [line(x, y - RY - 6), line(x, y - RY + 2)], "to": [line(x, y - RY - 6), line(x, y + RY - 8)]}}
bones = {"root": {"at": [500, 1125]}, "body": {"parent": "root", "at": [500, 1080], "to": [500, 720]}, "head": {"parent": "body", "at": [500, 660], "to": [500, 420], "z": 30}, "arm_l": {"parent": "body", "at": [345, 790], "to": [335, 990]}, "arm_r": {"parent": "body", "at": [655, 790], "to": [665, 990]},
         "ear_l": {"parent": "head", "at": [350, 350], "to": [310, 160]}, "ear_r": {"parent": "head", "at": [650, 350], "to": [690, 160]}, "iris_l": {"parent": "head", "at": list(EYES["l"])}, "iris_r": {"parent": "head", "at": list(EYES["r"])}, "tuft": {"parent": "head", "at": [505, 325], "to": [505, 200]},
         "tail_1": {"parent": "body", "at": [630, 1000]}, "tail_2": {"parent": "tail_1", "at": [730, 910]}, "tail_3": {"parent": "tail_2", "at": [800, 780], "to": [840, 690]}, **{f"mouth_{m}": {"parent": "head", "at": [500, 580]} for m in ("neutral", "smile", "a", "o")}}
parts = [{"name": "tail", "image": "layers/tail.png", "z": -60, "cell": 30, "bones": ["tail_1", "tail_2", "tail_3"]}, {"name": "body", "image": "layers/body.png", "cell": 50, "bones": ["body"], "relief": [{"at": [500, 890], "size": [170, 240], "height": 60}]},
         *[{"name": f"arm_{s}", "image": f"layers/arm_{s}.png", "z": 40, "bones": [f"arm_{s}"]} for s in "lr"], *[{"name": f"ear_{s}", "image": f"layers/ear_{s}.png", "z": 10, "bones": [f"ear_{s}"]} for s in "lr"], *[face(f"white_{s}", z=-12) for s in "lr"], *[face(f"iris_{s}", f"iris_{s}", z=-6) for s in "lr"],
         face("head"), *[face(f"lid_{s}", cell=10, shapes=shape(*EYES[s])) for s in "lr"], *[face(f"mouth_{m}", f"mouth_{m}") for m in ("neutral", "smile", "a", "o")], face("tuft", "tuft", z=20)]
wave = lambda *w: {"wave": [list(q) for q in w]}; keys = lambda *k: {"keys": [list(q) for q in k]}
clips = {"idle": {"seconds": 4, "loop": True, "tracks": [{"bone": "body", "sy": {"base": 1, "wave": [[.008, 1, 0]]}}, {"bone": "head", "roll": wave((1.5, 1, .1)), "y": wave((-3, 1, .05))}, {"bone": "tail_1", "roll": wave((3, 1, 0))}, {"bone": "tail_2", "roll": wave((5, 1, .9))}, {"bone": "tail_3", "roll": wave((7, 1, .8))}]},
         "hello": {"seconds": 2.4, "tracks": [{"bone": "arm_r", "roll": keys((0, 0), (.4, -140), (.75, -115), (1.1, -145), (1.45, -115), (1.8, -140), (2.4, 0))}, {"bone": "head", "roll": keys((0, 0), (.5, -6), (1.8, -6), (2.4, 0))}, {"bone": ["ear_l", "ear_r"], "y": keys((0, 0), (.3, -8), (.6, 0), (2.4, 0))}]}}
runtime = {"look": {"turn": [{"bone": "head", "yaw": 16, "pitch": 9, "roll": 2}, {"bone": "body", "yaw": 4}], "move": [{"bone": f"iris_{s}", "x": 13, "y": 11} for s in "lr"]}, "blinks": [{"shape": "blink", "every": [2, 5]}], "variants": {"mouth": {m: f"mouth_{m}" for m in ("neutral", "smile", "a", "o")}},
           "talk": {"variant": "mouth", "map": {"closed": "neutral", "a": "a", "e": "a", "i": "smile", "o": "o", "u": "o"}}, "faceBones": [{"value": "ears", "bone": "ear_l", "roll": -9}, {"value": "ears", "bone": "ear_r", "roll": 9}],
           "expressions": {"neutral": {"variants": {"mouth": "neutral"}}, "happy": {"values": {"ears": -.7}, "variants": {"mouth": "smile"}}, "surprised": {"values": {"ears": -1.4}, "variants": {"mouth": "o"}}, "sleepy": {"values": {"blink": .55, "ears": 2}, "variants": {"mouth": "neutral"}}}, "springs": [{"bones": ["tuft"], "tip": [0, -120], "stiffness": 90, "drag": 4, "limit": 14, "wind": 1.2}]}
json.dump({"name": "fox", "canvas": [W, H], "px_per_m": 1000, "ground": [500, 1125], "fps": 30, "bones": bones, "parts": parts, "clips": clips, "runtime": runtime}, open(OUT + "/puppet.json", "w"), indent=1)
json.dump({"title": "Fox", "lang": "en", "who": "Fox", "color": "#bfe0d2", "camera": {"fov": 24, "position": [0, .5, 3.2], "target": [0, .5, 0], "move": [.15, .05]}, "puppet": {"position": [0, 0, 0], "scale": 1}, "face": "head", "lookRange": 500, "text": {"hint": "It follows the pointer. Click the fox."}, "touch": [{"bone": "head", "radius": 230, "play": "hello", "expression": "happy"}], "first": "hi",
           "lines": {"hi": {"text": "Hello! Every part of me is a separate layer.", "expression": "happy", "play": "hello", "to": "ask"}, "ask": {"text": "Do you want to see how I look when I am tired?", "expression": "neutral", "choices": [{"text": "Yes", "to": "tired"}, {"text": "No, look surprised", "to": "wow"}]}, "tired": {"text": "Long day in the forest...", "expression": "sleepy", "to": "ask"}, "wow": {"text": "Oh! A visitor!", "expression": "surprised", "to": "ask"}}}, open(OUT + "/scene.json", "w"), indent=1)
print(OUT, len(parts), "layers,", len(bones), "bones")
