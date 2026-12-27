"""Draw a complete two-person puppet show with Pillow only. Run with a new project folder."""

from pathlib import Path
import argparse
import json
import math
import random
from PIL import Image, ImageDraw

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("folder", type=Path)
root = p.parse_args().folder.resolve()
if (root / "scene.json").exists():
    p.error("Choose a new project folder")
for f in ("source", "layers", "rigs"):
    (root / f).mkdir(parents=True, exist_ok=True)

W, H, S = 960, 540, 3
ink, gold, ivory, wine = "#17172e", "#e8a453", "#ffe4ae", "#9d3246"
rng = random.Random(48)
scene = {
    "version": 1,
    "title": "El último vals",
    "resolution": [W, H],
    "fps": 24,
    "initial": "espera",
    "characters": [],
    "contacts": [],
    "states": {},
}
layers = []
master = Image.new("RGBA", (W, H))


def actor(aid, bones):
    global rig
    rig = {"id": aid, "bones": bones, "parts": []}
    scene["characters"].append({"id": aid, "rig": f"rigs/{aid}.json"})


def begin():
    global image, d
    image = Image.new("RGBA", (W * S, H * S))
    d = ImageDraw.Draw(image)


def points(coords):
    return [(round(x * S), round(y * S)) for x, y in coords]


def poly(color, *pts):
    d.polygon(points(pts), color)


def line(color, width, *pts):
    d.line(points(pts), color, round(width * S), joint="curve")


def oval(x, y, r, s, color):
    d.ellipse(points([(x - r, y - s), (x + r, y + s)]), color)


def save(label, bone, z):
    file = "layers/" + rig["id"] + "_" + label + ".png"
    layer = image.resize((W, H), Image.Resampling.LANCZOS)
    bounds = layer.getbbox()
    layer.crop(bounds).save(root / file)
    (root / file).with_suffix(".json").write_text(json.dumps({"src": [W, H], "box": bounds}))
    layers.append((z, layer))
    rig["parts"].append({"image": file, "name": label, "bones": [bone], "z": z, "cell": 24})
    (root / "rigs" / (rig["id"] + ".json")).write_text(json.dumps(rig, indent=2))


def joint(x, y, parent=None):
    return {"at": [x, y], **({"parent": parent} if parent else {})}


actor("hall", {"base": joint(480, 480), "guide": joint(480, 251)})
begin()
poly(ink, (0, 0), (960, 0), (960, 540), (0, 540))
for x in [145, 480, 815]:
    for radius, col in [(147, "#754042"), (142, gold), (139, ink), (131, "#443350"), (126, "#346783")]:
        oval(x, 180, radius, radius, col)
        poly(col, (x - radius, 180), (x + radius, 180), (x + radius, 435), (x - radius, 435))
    for y in range(180, 436):
        t = (y - 180) / 256
        line(
            tuple(round(a + (b - a) * t) for a, b in zip((52, 103, 131), (251, 158, 101))),
            1,
            (x - 125, y),
            (x + 125, y),
        )
    for _ in range(65):
        xx, yy = rng.randint(-117, 117), rng.randint(62, 323)
        if yy > 180 or math.hypot(xx, yy - 180) < 119:
            oval(x + xx, yy, 0.8, 0.8, ivory)
    for i in range(-115, 120, 19):
        y = rng.randint(344, 410)
        poly("#523956", (x + i - 9, 435), (x + i - 9, y), (x + i, y - 17), (x + i + 9, y), (x + i + 9, 435))
        line(gold, 2, (x + i, y + 8), (x + i, y + 16))
    for i in [-77, 77]:
        line(ink, 5, (x + i, 81), (x + i, 435))
        line(gold, 1, (x + i + 3, 82), (x + i + 3, 435))
    for y in [180, 339, 427]:
        line(ink, 7, (x - 126, y), (x + 126, y))
        line(gold, 1, (x - 126, y + 4), (x + 126, y + 4))
    for j in range(-6, 7):
        line(ink, 5, (x + j * 20, 351), (x + j * 20, 428))
        oval(x + j * 20, 391, 5, 12, ink)
oval(480, 134, 37, 37, ivory)
for r in [43, 48]:
    d.ellipse(points([(480 - r, 134 - r), (480 + r, 134 + r)]), outline=gold, width=S)
for i in range(18):
    a = i * math.pi / 9
    line(gold, 1, *[(480 + math.cos(a) * r, 134 + math.sin(a) * r) for r in (52, 59 if i % 3 else 69)])
for x in [90, 232, 728, 870]:
    y = 92 if x in (90, 870) else 136
    line(gold, 2, (x, 0), (x, y))
    poly(ink, (x, y - 24), (x - 19, y), (x, y + 38), (x + 19, y))
    poly(gold, (x, y - 17), (x - 13, y), (x, y + 28), (x + 13, y))
    oval(x, y + 4, 6, 10, ivory)
    line(gold, 1, (x, y + 33), (x, y + 53))
    oval(x, y + 54, 2, 3, gold)
for x in [0, 960]:
    k = 1 if not x else -1
    for w, c in [(270, gold), (264, wine), (212, "#68203d"), (168, "#421c36"), (123, ink)]:
        poly(
            c,
            (x, 0),
            (x + w * k, 0),
            (x + w * k * 0.72, 82),
            (x + 62 * k, 234),
            (x + w * k * 0.61, 458),
            (x, 458),
        )
    line(gold, 8, (x, 210), (x + 77 * k, 231))
poly("#30203b", (0, 435), (960, 435), (960, 540), (0, 540))
for i in range(-10, 11):
    line("#704052", 1, (480 + i * 49, 435), (480 + i * 86, 540))
for y in [438, 452, 479, 524]:
    line("#a26053", 1, (0, y), (960, y))
oval(480, 482, 336, 34, "#17172e")
for x in [312, 648]:
    for w, c in [(25, ink), (21, gold), (19, "#543048"), (13, ink)]:
        poly(c, (x - w, 0), (x + w, 0), (x + w, 440), (x - w, 440))
    for y in [78, 88, 410, 419, 430]:
        line(gold, 4, (x - 30, y), (x + 30, y))
save("salon", "base", -8)

for left in (True, False):
    aid = "ines" if left else "leon"

    def x(n):
        return n if left else W - n

    def pts(*pairs):
        return [(x(a), b) for a, b in pairs]

    def pg(c, *pairs):
        poly(c, *pts(*pairs))

    def ln(c, w, *pairs):
        line(c, w, *pts(*pairs))

    def el(a, b, r, s, c):
        oval(x(a), b, r, s, c)

    actor(
        aid,
        {
            "root": joint(x(332), 478),
            "head": joint(x(356), 234, "root"),
            "upper": joint(x(352), 250, "root"),
            "elbow": joint(x(400), 307, "upper"),
            "hand": joint(480, 251, "elbow"),
            "earring": joint(x(338), 201, "head"),
        },
    )
    skin = "#eea573" if left else "#b5634c"
    cloth = wine if left else "#222339"
    accent = "#f36a51" if left else "#417276"
    begin()
    ln(cloth, 25, (315, 255), (261, 308), (312, 340))
    ln(gold, 2, (309, 244), (246, 309), (300, 347))
    el(306, 337, 14, 10, skin)
    pg(skin, (336, 195), (361, 190), (362, 229), (384, 245), (343, 267), (316, 244), (340, 224))
    if left:
        el(329, 478, 47, 7, ink)
        pg(
            cloth,
            (310, 240),
            (342, 258),
            (381, 240),
            (390, 266),
            (356, 328),
            (391, 413),
            (450, 470),
            (356, 480),
            (165, 467),
            (238, 423),
            (302, 324),
        )
        pg("#541d38", (310, 310), (344, 330), (283, 433), (350, 477), (169, 466), (242, 418))
        pg(accent, (327, 344), (319, 421), (360, 473), (395, 468), (344, 410))
        ln(gold, 3, (169, 466), (368, 478), (450, 470))
        ln(gold, 4, (300, 324), (359, 327))
        ln(ivory, 3, (315, 239), (348, 264), (383, 239))
    else:
        for a, b in [(340, 385), (305, 279)]:
            ln(ink, 36, (a, 322), (b, 467))
            pg(ink, (b - 20, 458), (b + 12, 458), (b + 48, 483), (b - 20, 483))
        pg(cloth, (292, 234), (330, 216), (355, 231), (386, 242), (357, 350), (270, 405))
        pg(accent, (325, 220), (358, 246), (376, 241), (351, 320))
        pg(ivory, (332, 216), (365, 228), (377, 246), (357, 280))
        pg(ink, (343, 225), (364, 233), (380, 226), (376, 245), (362, 237), (346, 242))
        ln(gold, 2, (296, 233), (314, 259), (306, 265), (351, 322))
        for y in (309, 326, 343):
            el(332, y, 3, 3, gold)
    save("costume", "root", 1)
    begin()
    el(345, 174, 46, 53, ink)
    if left:
        el(305, 148, 37, 34, ink)
        el(317, 139, 22, 19, "#5d2840")
        ln(gold, 4, (292, 174), (317, 126), (352, 116))
    pg(skin, (335, 157), (381, 147), (385, 182), (396, 194), (385, 197), (379, 218), (362, 222), (333, 199))
    pg(ink, (314, 157), (341, 117), (393, 132), (384, 155), (361, 166), (333, 203))
    el(337, 190, 8, 11, skin)
    pg("#13223a", (342, 164), (374, 171), (393, 160), (385, 184), (360, 192))
    ln(gold, 2, (342, 164), (374, 171), (393, 160))
    ln(ivory, 3, (368, 177), (379, 177))
    el(376, 177, 2, 2, ink)
    ln(wine, 2, (373, 204), (384, 203))
    if left:
        for i in range(3):
            pg(accent, (348, 170), (306 - i * 8, 113 + i * 17), (341, 143))
    else:
        pg(ink, (355, 210), (379, 215), (386, 206), (380, 224), (357, 223))
    save("profile", "head", 2)
    if left:
        begin()
        ln(gold, 2, (338, 199), (338, 222))
        el(338, 221, 4, 7, ivory)
        save("pearl", "earring", 3)
    begin()
    ln(cloth, 29, (352, 250), (400, 307))
    el(352, 250, 16, 16, cloth)
    ln(accent, 4, (341, 247), (392, 313))
    el(400, 307, 14, 14, cloth)
    save("sleeve", "upper", 4)
    begin()
    ln(cloth, 25, (400, 307), (464, 262))
    ln(gold, 2, (402, 318), (472, 268))
    ln(ivory, 10, (449, 259), (463, 279))
    el(400, 307, 12, 12, cloth)
    save("cuff", "elbow", 5)
    begin()
    el(475, 254, 16, 10, skin)
    ln(skin, 10, (469, 254), (487, 243))
    if left:
        el(480, 252, 4, 4, gold)
        el(480, 252, 2, 2, ivory)
    save("glove", "hand", 7 if left else 6)
    scene["contacts"].append({"source": aid + ".hand", "target": "hall.guide", "bend": -1 if left else 1})

scene["runtime"] = {"springs": [{"bones": ["ines__earring"], "tip": [0, -21], "limit": 16, "wind": 1.1}]}


def movement(amount):
    return [
        {"bone": "hall.guide", "x": {"wave": [[amount * 2, 1, 0]]}, "y": {"wave": [[-amount * 3, 2, 0]]}},
        {"bone": ["ines.root", "leon.root"], "roll": {"wave": [[amount * 0.5, 1, 0]]}},
        {"bone": "ines.head", "roll": {"wave": [[amount * 0.8, 1, 0.1]]}},
        {"bone": "leon.head", "roll": {"wave": [[-amount * 0.6, 1, 0.2]]}},
    ]


scene["states"] = {
    "espera": {
        "label": "Invitación",
        "seconds": 4,
        "loop": True,
        "tracks": movement(1),
        "text": "El reloj se detuvo a las doce. ¿Recuerda con quién bailaba?",
        "choices": [{"text": "Seguir el vals", "to": "vals"}],
    },
    "vals": {
        "label": "Vals",
        "seconds": 3,
        "loop": True,
        "tracks": movement(8),
        "text": "La luz de la luna se refleja en su anillo.",
        "choices": [{"text": "Examinar el anillo", "to": "pista"}, {"text": "Volver", "to": "espera"}],
    },
    "pista": {
        "label": "La pista",
        "seconds": 2,
        "next": "espera",
        "events": [{"at": 1, "id": "sello_familiar"}],
        "tracks": [
            {"bone": "hall.guide", "y": {"keys": [[0, 0], [1, -23], [2, 0]]}},
            {"bone": "ines.head", "roll": {"keys": [[0, 0], [1, 13], [2, 0]]}},
        ],
        "text": "El mismo sello que en la carta.",
    },
}
for _, layer in sorted(layers, key=lambda item: item[0]):
    master.alpha_composite(layer)
master.save(root / "source/master.png")
(root / "scene.json").write_text(json.dumps(scene, indent=2, ensure_ascii=False))
print(root / "scene.json")
