#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""A chick with a scarf that walks through a meadow, the snow and the moon: 15 seconds, drawn with code, with music made of numbers. No AI model needed.
Use it to check the computer and as a template of film.json:

  uv run -q --script examples/starter.py /tmp/chick                         the drawings and film.json
  tools/loop.py /tmp/chick/cuadros /tmp/chick/capas/pollo --halo 9          the walk, measured
  python3 tools/film.py build /tmp/chick
  tools/score.py make /tmp/chick
  cd /tmp/chick && npx -y openfilm@latest open .                            to watch it; and then
  cd /tmp/chick && npx -y openfilm@latest film render --fps 24 --out renders/chick.mp4
  tools/check.py /tmp/chick/renders/chick.mp4 --film /tmp/chick"""
import json, math, os, sys
from PIL import Image, ImageDraw
if len(sys.argv) != 2 or sys.argv[1].startswith("-"): raise SystemExit(__doc__)
OUT = sys.argv[1]; [os.makedirs(f"{OUT}/{d}", exist_ok=True) for d in ("cuadros", "capas", "renders")]
S, INK, W = 2, "#3b3644", 9


class Pen:                                                               # draws at double size and reduces: soft edges
    def __init__(s, w, h, bg=None): s.im = Image.new("RGBA", (w * S, h * S), bg or (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im); s.size = (w, h)
    def oval(s, x, y, rx, ry, fill=None, ink=INK, w=W): s.d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=ink, width=int(w * S) if ink else 0)
    def poly(s, p, fill, ink=INK, w=W): q = [(x * S, y * S) for x, y in p]; s.d.polygon(q, fill=fill); ink and s.d.line(q + q[:2], fill=ink, width=int(w * S), joint="curve")
    def line(s, p, ink=INK, w=W): q = [(x * S, y * S) for x, y in p]; s.d.line(q, fill=ink, width=int(w * S), joint="curve"); [s.d.ellipse([x - w * S / 2, y - w * S / 2, x + w * S / 2, y + w * S / 2], fill=ink) for x, y in (q[0], q[-1])]
    def save(s, path): s.im.resize(s.size, Image.LANCZOS).save(path)


# ---------------------------------------------------------------- the walk: 30 frames, two steps, so 96 beats per minute at 24 frames per second
N, STRIDE, FLOOR = 30, 132, 604


def leg(p, u, back):
    """u = where this leg is in the cycle: on the ground from 0 to .54, in the air the rest"""
    hip = (300 - (8 if back else -8), 470 + BOB); on = .54
    if u < on: x, y = STRIDE * (.5 - u / on), 0
    else: v = (u - on) / (1 - on); x, y = STRIDE * (-.5 + v * v * (3 - 2 * v)), -52 * math.sin(math.pi * v)
    a = (300 + x, FLOOR - 14 + y); k = ((hip[0] + a[0]) / 2 + 20, (hip[1] + a[1]) / 2 - 4); ink = "#d9813a" if not back else "#b96a30"; p.line([hip, k, a], INK, 26); p.line([hip, k, a], ink, 11); p.poly([(a[0] - 16, a[1] + 12), (a[0] - 8, a[1] - 9), (a[0] + 48, a[1] + 12)], ink, w=8)


for i in range(N):
    t = i / N; BOB = -9 * abs(math.sin(2 * math.pi * t)) + 4; p = Pen(620, 640); q = 7 * math.sin(4 * math.pi * t); leg(p, (t + .5) % 1, True); wag = 10 * math.sin(4 * math.pi * t + 1)
    p.poly([(160, 330 + BOB), (84, 282 + BOB + wag), (104, 352 + BOB + wag), (172, 392 + BOB)], "#ffd35c"); p.oval(300, 340 + BOB, 158, 150 - q / 3, "#ffdc6e"); p.oval(330, 392 + BOB, 104, 86, "#ffeeb0", None); leg(p, t, False)
    p.poly([(262, 372 + BOB), (180, 352 + BOB + q * 2), (196, 420 + BOB + q * 2), (270, 424 + BOB)], "#f7bd3e"); p.oval(322, 188 + BOB * 1.3, 112, 106, "#ffdc6e"); p.poly([(428, 178 + BOB), (498, 200 + BOB), (426, 224 + BOB)], "#f08b3c"); p.oval(372, 172 + BOB, 11, 15, INK, None); p.oval(376, 166 + BOB, 4, 5, "#fff", None); p.oval(352, 214 + BOB, 20, 11, "#ffb08f", None)
    p.line([(300, 92 + BOB), (286, 46 + BOB + q / 2), (318, 40 + BOB)], INK, 9); p.poly([(226, 268 + BOB), (420, 268 + BOB), (412, 306 + BOB), (234, 306 + BOB)], "#e8597a"); p.poly([(236, 288 + BOB), (136, 250 + BOB + wag * 1.6), (120, 292 + BOB + wag * 1.6), (232, 306 + BOB)], "#d8456a"); p.save(f"{OUT}/cuadros/{i:03d}.png")

# ---------------------------------------------------------------- the scenery: far landscapes on white, and things that stand on the ground
p = Pen(1500, 700); [p.oval(x, 700, r, r * .62, c, None) for x, r, c in ((150, 420, "#e3f0dc"), (760, 520, "#d6ead2"), (1330, 430, "#e3f0dc"))]; [p.oval(x + d, 130 + e, r, r * .7, "#eaf3fb", None) for x in (260, 980) for d, e, r in ((0, 20, 70), (70, 0, 90), (150, 24, 64))]; p.save(OUT + "/capas/lomas.png")
p = Pen(1500, 700); [p.poly([(x - w, 700), (x, 700 - h), (x + w, 700)], c, None) for x, w, h, c in ((200, 330, 420, "#e2eaf6"), (620, 420, 560, "#d5e0f1"), (1120, 380, 470, "#e2eaf6"), (1430, 300, 380, "#d5e0f1"))]; p.save(OUT + "/capas/montes.png")
p = Pen(420, 620); p.line([(210, 604), (210, 380)], INK, 44); p.line([(210, 600), (210, 380)], "#c98d5e", 27); [p.oval(x, y, r, r, "#a9d696") for x, y, r in ((120, 300, 96), (300, 296, 98), (210, 190, 120))]; [p.oval(x, y, 15, 15, "#f2697f", w=6) for x, y in ((130, 280), (240, 160), (300, 310), (200, 300))]; p.save(OUT + "/capas/arbol.png")
p = Pen(520, 470); p.poly([(70, 456), (70, 210), (450, 210), (450, 456)], "#fff1dc"); p.poly([(26, 226), (260, 26), (494, 226)], "#f08a7a"); p.poly([(214, 456), (214, 310), (306, 310), (306, 456)], "#a87bc9"); p.oval(150, 290, 34, 34, "#bfe3fa"); p.oval(376, 290, 34, 34, "#bfe3fa"); p.save(OUT + "/capas/casa.png")
p = Pen(400, 640); p.line([(200, 626), (200, 500)], INK, 40); p.line([(200, 624), (200, 500)], "#b98560", 24); [p.poly([(200 - w, y), (200, y - 190), (200 + w, y)], "#9cc6b4") for w, y in ((176, 530), (146, 400), (110, 276))]; [p.poly([(200 - w * .5, y - 98), (200, y - 190), (200 + w * .5, y - 98), (200 + w * .2, y - 116), (200, y - 92), (200 - w * .24, y - 114)], "#ffffff") for w, y in ((176, 530), (146, 400), (110, 276))]; p.save(OUT + "/capas/pino.png")
p = Pen(360, 520); p.oval(180, 384, 122, 122, "#ffffff"); p.oval(180, 176, 88, 88, "#ffffff"); p.poly([(184, 168), (262, 190), (184, 200)], "#f08b3c", w=6); [p.oval(x, y, 9, 9, INK, None) for x, y in ((150, 150), (208, 150), (180, 340), (180, 390))]; p.poly([(98, 104), (262, 104), (262, 86), (98, 86)], "#5e7fb8"); p.poly([(124, 88), (124, 20), (236, 20), (236, 88)], "#7f9fd6"); p.save(OUT + "/capas/muneco.png")
p = Pen(300, 620); p.poly([(62, 500), (20, 604), (96, 560)], "#e8597a"); p.poly([(238, 500), (280, 604), (204, 560)], "#e8597a"); p.poly([(70, 560), (60, 300), (100, 130), (150, 30), (200, 130), (240, 300), (230, 560)], "#fdf6ff"); p.poly([(100, 130), (150, 30), (200, 130)], "#e8597a"); p.oval(150, 260, 50, 50, "#9ad2f2"); p.save(OUT + "/capas/cohete.png")
p = Pen(460, 460); p.oval(230, 230, 210, 210, "#cfe6f8"); [p.oval(x, y, a, b, "#b7dcae", None) for x, y, a, b in ((160, 170, 86, 52), (300, 290, 74, 60), (180, 340, 50, 26))]; p.oval(230, 230, 210, 210); p.save(OUT + "/capas/tierra.png")

soft = lambda c: {"shadow": c}
film = {"title": "Pollito", "size": [1080, 1920], "fps": 24, "seconds": 15, "bpm": 96, "look": "paper", "actor": {"sprite": "pollo", "ground": 1640, "scale": 1.05}, "tune": {"chords": "F Dm Bb C", "beats": 4},
        "scenes": [
            {"id": "prado", "from": 0, "step": "grass", "play": ["pluck", "bass", "snaps"], "ambience": [{"sound": "wind", "level": -9, "pitch": 1.4, "howl": 0}], "layers": [
                {"fill": ["#dff1fd", "#fffdf6"]}, {"rays": [830, 330], "r": 120, "full": True, "count": 12, "disc": "#ffe39b", "line": "#f0b04d"}, {"image": "lomas", "y": 640, "depth": .12, "repeat": True, "blend": "multiply"}, {"birds": 2, "y": 520}, {"fill": "#dcefc9", "y": 1230, "wave": 14}, {"marks": "strokes", "y": [1320, 1480, 1640, 1800], "color": ["rgba(255,255,255,.5)", "rgba(190,222,168,.6)"], "scatter": 60},
                {"thing": "arbol", "x": 40, "y": 1300}, {"thing": "casa", "x": 700, "y": 1290}, {"thing": "arbol", "x": 1500, "y": 1300, "scale": 1.2, "flip": True}, {"marks": "flowers", "y": [1420, 1540]}, soft("rgba(170,205,150,.9)"), "actor", {"marks": "tufts", "y": [1800, 1890], "width": 7}]},
            {"id": "nieve", "from": "b8", "enter": "pencil", "step": "snow", "play": ["musicbox", "bass", "sleigh"], "ambience": [{"sound": "wind", "level": -3}], "layers": [
                {"fill": ["#e8effb", "#ffffff"]}, {"image": "montes", "y": 620, "depth": .1, "repeat": True, "blend": "multiply"}, {"fill": "#fbfcff", "y": 1240, "wave": 12, "line": "rgba(142,160,204,.8)"}, {"thing": "pino", "x": 60, "y": 1310}, {"thing": "muneco", "x": 640, "y": 1330, "move": "sway"}, {"thing": "pino", "x": 1240, "y": 1310, "scale": 1.15}, {"marks": "mounds", "y": 1380}, {"footprints": "rgba(196,212,240,.75)"}, soft("rgba(204,214,242,.95)"), {"weather": "snow"}, "actor", {"weather": "snow", "size": 15, "count": 14, "fall": 170, "depth": .9, "seed": 50}]},
            {"id": "luna", "from": "b16", "enter": "jump", "step": "moon", "play": ["pad", "musicbox", "bass"], "look": [{"name": "night", "tint": "#8f93d6", "amount": .5}, "paper"], "layers": [
                {"fill": ["#e6ddfb", "#fdf2fb"]}, {"stars": 36, "clear": [[770, 420, 260]]}, {"thing": "tierra", "x": 540, "y": 640, "depth": .03, "bop": 0}, {"comet": "b18"}, {"fill": "#efe9f5", "y": 1240, "wave": 8, "line": "rgba(92,88,106,.7)"}, {"thing": "cohete", "x": 1130, "y": 1330, "move": [{"do": "launch", "at": "b20"}]}, {"marks": "craters", "y": [1420, 1560, 1780]}, {"footprints": True}, soft("rgba(206,196,216,.95)"), "actor"]}],
        "bursts": [{"at": "b4", "x": 760, "y": 760, "shape": "heart"}, {"at": "b12", "x": 380, "y": 800, "shape": "star"}, {"at": "b17", "x": 560, "y": 1560, "count": 9}], "notes": ["b2", "b6", "b11", "b15", "b19"], "sounds": [{"sound": "notes", "notes": "F3 C4 F4 A4 C5 F5", "at": ["b22"], "level": 4}], "ending": {"how": "circle", "from": "b22", "shape": "heart"}}
json.dump(film, open(OUT + "/film.json", "w"), indent=1); print(f"{OUT}/film.json and its drawings are ready. The next steps are at the top of this file")
