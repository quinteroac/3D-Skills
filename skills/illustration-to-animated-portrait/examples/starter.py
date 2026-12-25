#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""A fox by a candle on a snowy night, drawn with code, with every kind of movement a portrait can have, and a short song made with numbers.
No AI model needed. Use it to check the computer and as a template of portrait.json:

  uv run -q --script examples/starter.py /tmp/fox                                                       drawings, plan.json, portrait.json, song.wav
  tools/plan.py /tmp/fox/plan.json --out /tmp/fox/plan                                                  the plan the user would approve
  blender -b --factory-startup --python-exit-code 1 --python tools/blender/portrait.py -- /tmp/fox/portrait.json --out /tmp/fox/renders/fox.blend
  python3 tools/render.py /tmp/fox/renders/fox.blend --out /tmp/fox/renders/fox.mp4 --height 640
  tools/check.py /tmp/fox/renders/fox.mp4 --plan /tmp/fox/plan.json

With music:
  tools/music.py listen /tmp/fox/song.wav --out /tmp/fox/song
  blender -b --factory-startup --python-exit-code 1 --python tools/blender/portrait.py -- /tmp/fox/portrait_music.json --out /tmp/fox/renders/fox_music.blend
  python3 tools/render.py /tmp/fox/renders/fox_music.blend --out /tmp/fox/renders/fox_music.mp4 --height 640"""
import json, os, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
if len(sys.argv) != 2 or sys.argv[1].startswith("-"): raise SystemExit(__doc__)
OUT = sys.argv[1]; os.makedirs(OUT + "/layers", exist_ok=True); W, H, S = 1000, 1250, 2
INK, FUR, DARK, CREAM, RED = "#2b1c33", "#e98440", "#b9562a", "#fdeeda", "#b93a4a"
master = Image.new("RGBA", (W, H))


def layer(name, draw, box=None, show=True):                              # what key.py leaves: a cropped transparent PNG, and a JSON with its box in the drawing
    im = Image.new("RGBA", (W * S, H * S)); draw(im, ImageDraw.Draw(im)); im = im.resize((W, H), Image.LANCZOS); b = im.getbbox(); b = [max(0, b[0] - 6), max(0, b[1] - 6), min(W, b[2] + 6), min(H, b[3] + 6)]
    im.crop(b).save(f"{OUT}/layers/{name}.png"); json.dump({"src": [W, H], "box": b}, open(f"{OUT}/layers/{name}.json", "w"))
    if show: master.alpha_composite(im)


oval = lambda d, x, y, rx, ry, fill, ink=INK, w=7: d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=ink, width=w * S if ink else 0)
poly = lambda d, pts, fill, ink=INK: (d.polygon([(x * S, y * S) for x, y in pts], fill=fill), d.line([(x * S, y * S) for x, y in pts + pts[:2]], fill=ink, width=7 * S, joint="curve") if ink else None)
arc = lambda d, x, y, rx, ry, a, b, w=8: d.arc([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], a, b, fill=INK, width=w * S)
box = lambda d, x0, y0, x1, y1, fill, r=0, ink=INK: d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill, outline=ink, width=7 * S if ink else 0)
EYES = {"l": (405, 470), "r": (595, 470)}; RX, RY = 48, 56


def night(im, d):
    top, low = np.array([24, 26, 58]), np.array([86, 82, 128]); g = np.linspace(0, 1, H * S)[:, None] ** 1.2; im.paste(Image.fromarray(np.repeat((top + (low - top) * g)[:, None].astype(np.uint8), W * S, 1)).convert("RGBA")); d = ImageDraw.Draw(im)
    oval(d, 810, 190, 74, 74, "#f4ecd2", None)
    for x, y, rx, ry, c in ((250, 1050, 560, 300, "#565a8c"), (800, 1110, 600, 330, "#6a6d9e")): oval(d, x, y, rx, ry, c, None)


def trees(im, d):
    for x, y, h in ((90, 900, 420), (930, 920, 470), (235, 850, 270)):
        for k in range(4): a = h * (.30 + .23 * k); w = h * (.13 + .07 * k); d.polygon([(x * S, (y - h + a - h * .30) * S), ((x - w) * S, (y - h + a) * S), ((x + w) * S, (y - h + a) * S)], fill="#2e3563")


def tail(im, d):
    pts = [(690 + i * 22, 1050 - i * i * 4.4, 50 + i * 5 - max(0, i - 6) * 27) for i in range(9)]
    for x, y, r in pts: oval(d, x, y, r + 7, r + 7, INK, None)
    for i, (x, y, r) in enumerate(pts): oval(d, x, y, r, r, CREAM if i > 6 else FUR, None)


def head(im, d):
    oval(d, 500, 470, 235, 200, FUR); oval(d, 500, 560, 150, 95, CREAM, None); oval(d, 500, 530, 18, 13, INK, None)
    for x, y in EYES.values(): d.ellipse([(x - RX) * S, (y - RY) * S, (x + RX) * S, (y + RY) * S], fill=(0, 0, 0, 0))      # holes: the eyes are behind


layer("night", night); layer("trees", trees); layer("tail", tail)
layer("body", lambda im, d: (oval(d, 500, 960, 190, 290, FUR), oval(d, 500, 980, 110, 220, CREAM, None)))
layer("scarf_end", lambda im, d: (poly(d, [(395, 700), (465, 712), (445, 930), (372, 915)], RED), [d.line([(q * S, 918 * S), ((q - 4) * S, 960 * S)], fill=RED, width=9 * S) for q in range(380, 446, 13)]))
layer("scarf", lambda im, d: box(d, 345, 640, 655, 735, RED, 44))
for s, k in (("l", -1), ("r", 1)):
    x, y = EYES[s]
    layer(f"ear_{s}", lambda im, d: (poly(d, [(500 + k * 95, 330), (500 + k * 190, 150), (500 + k * 235, 400)], FUR), d.polygon([((500 + k * a) * S, b * S) for a, b in ((130, 330), (185, 210), (212, 370))], fill=INK)))
    layer(f"white_{s}", lambda im, d: oval(d, x, y, RX + 10, RY + 10, "#ffffff", None)); layer(f"iris_{s}", lambda im, d: (oval(d, x, y, 31, 39, "#d79a2b"), oval(d, x, y, 14, 21, INK, None), oval(d, x - 11, y - 16, 9, 9, "#ffffff", None)))
    layer(f"lid_{s}", lambda im, d: (oval(d, x, y, RX + 5, RY + 5, FUR, None), arc(d, x, y - 10, RX, RY, 20, 160, 9)), show=False)      # drawn closed; the blend shape rolls it up
layer("head", head)
layer("mouth", lambda im, d: (arc(d, 480, 572, 20, 14, 10, 170), arc(d, 520, 572, 20, 14, 10, 170))); layer("tuft", lambda im, d: poly(d, [(410, 300), (440, 210), (480, 262), (520, 190), (545, 262), (600, 225), (590, 305), (500, 340)], DARK))
layer("table", lambda im, d: (box(d, -20, 1110, 1020, 1290, "#6d3f34"), d.line([(0, 1165 * S), (W * S, 1180 * S)], fill="#552e2a", width=6 * S)))
layer("mug", lambda im, d: (d.arc([640 * S, 1010 * S, 730 * S, 1110 * S], -90, 90, fill=INK, width=26 * S), d.arc([646 * S, 1016 * S, 724 * S, 1104 * S], -90, 90, fill="#e9e4da", width=13 * S), box(d, 560, 985, 690, 1135, "#e9e4da", 16), oval(d, 625, 988, 62, 14, "#54301f")))
layer("candle", lambda im, d: (oval(d, 250, 1140, 92, 24, "#c9a24e"), box(d, 212, 970, 288, 1140, "#f6e8c8", 10), d.line([(250 * S, 972 * S), (250 * S, 942 * S)], fill=INK, width=6 * S)))
master.convert("RGB").save(OUT + "/original.png")

HEAD = {"at": [500, 470], "size": [250, 215], "height": 150}; face = lambda n, bone="head", **k: {"name": n, "image": f"layers/{n}.png", "bones": [bone], "relief": [HEAD], "cell": 24, **k}; plain = lambda n, *bones, **k: {"name": n, "image": f"layers/{n}.png", "bones": list(bones), **k}
line = lambda x, y: [[x - RX - 8, y], [x + RX + 8, y]]; shape = lambda x, y: {"blink": {"drawn": 1, "from": [line(x, y - RY - 8), line(x, y - RY - 5)], "to": [line(x, y - RY - 6), line(x, y + RY - 8)]}}
bones = {"body": {"at": [500, 1180], "to": [500, 760]}, "neck": {"parent": "body", "at": [500, 730]}, "head": {"parent": "neck", "at": [500, 660], "to": [500, 420], "z": 30}, "ear_l": {"parent": "head", "at": [350, 350], "to": [310, 160]}, "ear_r": {"parent": "head", "at": [650, 350], "to": [690, 160]},
         "iris_l": {"parent": "head", "at": list(EYES["l"])}, "iris_r": {"parent": "head", "at": list(EYES["r"])}, "mouth": {"parent": "head", "at": [500, 580]}, "tuft": {"parent": "head", "at": [505, 325], "to": [505, 200]}, "scarf_1": {"parent": "neck", "at": [432, 706]}, "scarf_2": {"parent": "scarf_1", "at": [418, 830], "to": [405, 950]},
         "tail_1": {"parent": "body", "at": [670, 1070]}, "tail_2": {"parent": "tail_1", "at": [780, 970]}, "tail_3": {"parent": "tail_2", "at": [850, 820], "to": [870, 740]}}
follow = lambda *q: {"follow": [list(x) for x in q]}
portrait = {
    "name": "fox", "canvas": [W, H], "fps": 30, "seconds": 12, "loop": True, "seed": 4, "reference": "original.png",
    "scenery": [{"name": "night", "image": "layers/night.png", "z": -1500}, {"name": "trees", "image": "layers/trees.png", "z": -900}], "bones": bones,
    "parts": [plain("tail", "tail_1", "tail_2", "tail_3", z=-60, cell=30, sharp=3), plain("body", "body", cell=50, relief=[{"at": [500, 960], "size": [195, 295], "height": 60}]), plain("scarf_end", "scarf_1", "scarf_2", z=60, cell=20, sharp=3), plain("scarf", "neck", z=60, cell=30),
              *[plain(f"ear_{s}", f"ear_{s}", z=10) for s in "lr"], *[face(f"white_{s}", z=-12) for s in "lr"], *[face(f"iris_{s}", f"iris_{s}", z=-6) for s in "lr"], *[face(f"lid_{s}", z=-3, cell=10, shapes=shape(*EYES[s])) for s in "lr"], face("head"), face("mouth", "mouth"), face("tuft", "tuft", z=20),
              plain("table", z=120), plain("mug", z=140), plain("candle", z=140)],
    "breath": {"period": 4}, "blinks": [{"shape": "blink", "every": [2.2, 4.8]}], "gaze": {"bones": ["iris_l", "iris_r"], "x": 7, "y": 4, "every": [2.4, 4]},
    "tracks": [{"bone": "body", "y": follow(["breath", -4]), "sx": {"base": 1, "follow": [["breath", .014]]}, "sy": {"base": 1, "follow": [["breath", .010]]}}, {"bone": "head", "y": follow(["breath", 2, .25]), "pitch": follow(["breath", -.8, .2]), "roll": {"swing": [[.35, 12, .1]]}},
               {"bone": "ear_l", "roll": {"twitch": [[-11, 5, .45, 1]]}}, {"bone": "ear_r", "roll": {"twitch": [[10, 7, .45, 2]]}}, {"bone": "tail_1", "roll": {"swing": [[2, 6]]}}, {"bone": "tail_2", "roll": {"swing": [[4, 6, .9]]}}, {"bone": "tail_3", "roll": {"swing": [[7, 6, .8], [2, 3, .2]]}}],
    "springs": [{"bones": ["tuft"], "tip": [0, -120], "stiffness": 90, "drag": 4, "limit": 14, "wind": 2}, {"bones": ["scarf_1", "scarf_2"], "tip": [-10, 120], "stiffness": 40, "drag": 4, "limit": 16, "wind": 2.6}], "wind": {"strength": 1, "seconds": 3},
    "elements": [
        {"type": "wind", "part": "trees", "from": [500, 900], "to": [500, 480], "amount": 9, "seconds": 5, "waves": .4}, {"type": "particles", "shape": "star", "after": "night", "area": [30, 30, 700, 430], "z": [-1480, -1450], "count": 26, "size": [10, 26]},
        {"type": "glow", "after": "night", "at": [810, 190], "size": 420, "color": "#cfd6ff", "strength": {"base": .22, "swing": [[.05, 6]]}},
        {"type": "particles", "shape": "snow", "area": [-60, -400, 1060, 900], "z": [-850, -300], "count": 90, "size": [7, 16]}, {"type": "particles", "shape": "snow", "area": [-60, -500, 1060, 700], "z": [250, 500], "count": 14, "size": [16, 30], "opacity": .7},
        {"type": "steam", "after": "mug", "at": [625, 986], "size": [260, 330], "strength": .55}, {"type": "flame", "after": "candle", "at": [250, 962], "size": [70, 128], "strength": {"base": .95, "noise": [[.07, .5, 1]]}},
        {"type": "glow", "after": "candle", "at": [250, 900], "size": 520, "color": "#ffb25a", "strength": {"base": .34, "noise": [[.05, .4, 1]]}}, {"type": "light", "at": [250, 900], "radius": 620, "color": "#ffb56b", "strength": {"base": .55, "noise": [[.09, .4, 1]]}, "not": ["night", "trees"]}],
    "camera": {"x": {"swing": [[14, 12]]}, "y": {"swing": [[5, 12, .25]]}},
    "sound": {"space": "room", "loudness": -24, "sounds": [{"sound": "wind", "level": 0}, {"sound": "fire", "level": -5, "pan": -.4}, {"sound": "cloth", "level": -9, "at": "breaths"}]}}      # made by code, tools/sound.py: snow wind, the candle, the scarf
json.dump(portrait, open(OUT + "/portrait.json", "w"), indent=1)
song = {**portrait, "name": "fox_music", "music": {"file": "song.wav", "analysis": "song.json"}}; del song["seconds"], song["loop"]; song["sound"] = {**portrait["sound"], "loudness": -15}
song["tracks"] = [{"bone": "body", "y": follow(["breath", -4], ["beat", 3]), "roll": follow(["sway", .5]), "sx": {"base": 1, "follow": [["breath", .014]]}, "sy": {"base": 1, "follow": [["breath", .010], ["beat", -.006]]}}, {"bone": "head", "y": follow(["breath", 2, .25], ["beat", 3, .04]), "roll": follow(["sway", .7, .06]), "pitch": follow(["breath", -.8, .2])}, *portrait["tracks"][2:4],
                  {"bone": "tail_1", "roll": follow(["sway", 2])}, {"bone": "tail_2", "roll": follow(["sway", 4, .1])}, {"bone": "tail_3", "roll": follow(["sway", 8, .2])}]
song["springs"] = [{**q, "kick": [["bar", 5]]} for q in portrait["springs"]]
song["elements"] = [{**e, "strength": {**e["strength"], "follow": [["low", .35 if e["type"] == "light" else .2]]}} if e["type"] in ("glow", "light", "flame") and e["at"][0] == 250 else {**e, "opacity": {"base": .55, "follow": [["section", .5]]}} if e.get("shape") == "snow" else e for e in portrait["elements"]]
json.dump(song, open(OUT + "/portrait_music.json", "w"), indent=1)

f = lambda x0, y0, x1, y1: [round(q, 3) for q in (x0 / W, y0 / H, x1 / W, y1 / H)]
json.dump({"title": "Fox by the candle", "image": "original.png", "settings": [["Length", "12 s, loop"], ["Format", "1000x1250, 30 fps"], ["Music", "none"], ["Sound", "soft wind, the candle, the scarf"]], "columns": ["#", "What", "Movement", "Strength", "With music"], "rows": [
    {"box": f(310, 740, 690, 1100), "cells": ["Body", "breathes, 4 s", "medium", "a small bounce on every beat"]}, {"box": f(345, 405, 655, 535), "cells": ["Eyes", "blinks now and then, small looks", "normal", "the same"]}, {"box": f(260, 140, 740, 340), "cells": ["Ears and tuft", "a twitch from time to time, wind", "soft", "moves on every bar"]},
    {"box": f(690, 690, 960, 1100), "cells": ["Tail", "slow swing, 6 s", "medium", "side to side with the beat"]}, {"box": f(365, 700, 470, 965), "cells": ["Scarf", "wind", "soft", "pushed on every bar"]}, {"box": f(170, 830, 330, 1000), "cells": ["Candle", "flame, and its light on the fox", "soft", "grows with the bass"]},
    {"box": f(540, 700, 720, 1000), "cells": ["Mug", "steam", "soft", "the same"]}, {"box": f(20, 20, 720, 320), "cells": ["Sky", "stars twinkle, snow falls", "soft", "more snow in the loud part"]}, {"box": f(30, 430, 200, 900), "cells": ["Trees", "wind", "very soft", "the same"]}],
    "invented": ["The scarf behind its loose end and the closed eyes were not in the drawing."]}, open(OUT + "/plan.json", "w"), indent=1)

# a song: 100 beats per minute, 4 quiet bars, 6 loud ones. Kick, hat, bass, chords and a bell
SR, BPM = 44100, 100; beat = 60 / BPM; n = int(SR * beat * 40 + SR); y = np.zeros(n); r = np.random.default_rng(1); note = lambda m: 440 * 2 ** ((m - 69) / 12)


def play(at, v): i = int(at * SR); v = v[:max(0, n - i)]; y[i:i + len(v)] += v


for b in range(40):
    t = np.arange(int(SR * beat * 4)) / SR; chord = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)][b // 4 % 4]; loud = b >= 16
    if b % 4 == 0: play(b * beat, sum(np.sin(2 * np.pi * note(m) * t) for m in chord) * .05 * np.minimum(1, t * 6) * np.exp(-t * .5))
    if loud or b % 4 == 0: k = t[:SR // 3]; play(b * beat, .7 * np.sin(2 * np.pi * (45 * k + 6 * (1 - np.exp(-k * 28)))) * np.exp(-k * 13))
    if loud: k = t[:SR // 14]; [play((b + h) * beat, .10 * r.normal(size=len(k)) * np.exp(-k * 90)) for h in (0, .5)]; k = t[:int(SR * beat)]; play(b * beat, .16 * np.sin(2 * np.pi * note(chord[0] - 24) * k) * np.exp(-k * 3))
    k = t[:SR]; play((b + (.5 if b % 3 == 2 else 0)) * beat, .10 * np.sin(2 * np.pi * note(chord[b % 3] + 24) * k) * np.exp(-k * 5))
with wave.open(OUT + "/song.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y / np.abs(y).max() * .9, -1, 1) * 32767).astype(np.int16).tobytes())
print(OUT, len(portrait["parts"]) + 2, "layers,", len(bones), "bones, song of", round(n / SR, 1), "s at", BPM, "BPM")
