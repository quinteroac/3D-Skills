#!/usr/bin/env python3
"""Escribe retrato.json (bucle sin música) y retrato_musica.json (con la canción):  python3 scripts/crear_retrato.py
Todo está en píxeles del dibujo (1792 x 2688). El personaje, con sus huesos y capas, viene de puppet.json, hecho con illustration-to-game-character.
Los números de cada comentario son los de las filas de plan.json. El formato se explica en references/portrait.md de la skill."""
import copy, json, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sigue = lambda *q: {"follow": [list(x) for x in q]}
base = {
    "name": "cafe-y-gato", "canvas": [1792, 2688], "fps": 30, "seconds": 12, "loop": True, "seed": 11, "puppet": "puppet.json", "reference": "ref/dibujo.jpg",
    "scenery": [{"name": "jardin", "image": "capas/jardin.png", "depth": "capas/jardin_depth.png", "near": -300, "far": -4200, "cell": 45}, {"name": "flores", "image": "capas/flores.png", "z": -900, "cell": 50}, {"name": "banco", "image": "capas/banco.png", "z": -260}],
    "breath": {"period": 4}, "show": {"ojos": "abiertos"}, "shapes": {"mouth_smile": .25},
    "blinks": [{"shape": "blink", "every": [2.4, 4.6]}, {"variant": "gato_ojos", "to": "cerrados", "every": [3.5, 6], "close": .06, "hold": .1, "open": .1}],
    "gaze": {"bones": ["iris_i", "iris_d"], "x": 7, "y": 4, "every": [2.8, 4.5]},
    "tracks": [
        # 1. respiración: el pecho sube y se ensancha, los hombros y la taza lo siguen, la cabeza apenas
        {"bone": "pecho", "y": sigue(["breath", -9]), "sx": {"base": 1, "follow": [["breath", .012]]}, "sy": {"base": 1, "follow": [["breath", .008]]}}, {"bone": "cuello", "y": sigue(["breath", 12])}, {"bone": "cabeza", "pitch": sigue(["breath", -.3, .25]), "roll": {"swing": [[.22, 12, .1]]}},
        {"bone": "hombro_t", "y": sigue(["breath", -2, .1])}, {"bone": "mano_t", "roll": {"swing": [[.35, 6, .2]]}}, {"bone": "hombro_g", "y": sigue(["breath", -4, .1])}, {"bone": "mano_g", "y": sigue(["breath", 9, .1])},
        # 5. gato: respira más deprisa, oreja y cola
        {"bone": "gato", "sy": {"base": 1, "swing": [[.007, 2.4]]}}, {"bone": "gato_lomo", "y": {"swing": [[-4, 2.4, .05]]}}, {"bone": "gato_cabeza", "y": {"swing": [[-2, 2.4, .1]]}, "roll": {"swing": [[.7, 12, .3]]}},
        {"bone": "oreja_i", "roll": {"twitch": [[-13, 5, .4, 1]]}}, {"bone": "oreja_d", "roll": {"twitch": [[10, 6.5, .4, 2]]}}, {"bone": "cola_2", "roll": {"swing": [[1.4, 6]]}}, {"bone": "cola_3", "roll": {"swing": [[5, 6, .9], [2.5, 3, .1]]}}],
    "wind": {"strength": 1.5, "seconds": 3.4},                           # 3. pelo: lo mueven los muelles de puppet.json
    "elements": [
        {"type": "wind", "part": "flores", "from": [300, 1890], "to": [250, 560], "amount": 20, "seconds": 4, "waves": .5},      # 6
        {"type": "steam", "after": "antebrazo", "bone": "mano_t", "at": [722, 1168], "size": [400, 440], "z": 160, "strength": .8, "color": "#ffffff"},      # 4
        {"type": "particles", "shape": "petal", "area": [-500, -300, 1500, 900], "z": [-800, -350], "count": 14, "size": [30, 48], "life": 9}, {"type": "particles", "shape": "petal", "area": [-700, 1100, 900, 2000], "z": [350, 700], "count": 5, "size": [44, 66], "life": 7},      # 7
        {"type": "particles", "shape": "dot", "area": [0, 200, 1792, 1500], "z": [-700, -200], "count": 30, "size": [6, 15], "life": 8, "opacity": {"base": .5, "swing": [[.12, 6]]}},
        {"type": "light", "at": [1500, 250], "radius": 1700, "color": "#ffe2a8", "strength": {"base": .06, "noise": [[.035, 4, 3]]}}],      # 8
    "camera": {"x": {"swing": [[34, 12]]}, "y": {"swing": [[8, 12, .25]]}}}
json.dump(base, open("retrato.json", "w"), indent=1, ensure_ascii=False)

m = copy.deepcopy(base); m.update(name="cafe-y-gato-musica", music={"file": "musica/cancion.mp3", "analysis": "musica/cancion.json"}, seconds=30); del m["loop"]
suma = lambda hueso, **k: m["tracks"].append({"bone": hueso, **k})
suma("pecho", roll=sigue(["lean", .35]), y=sigue(["beat", 2.5])); suma("cabeza", y=sigue(["beat", 4, .05]), roll=sigue(["lean", .6, .1])); suma("mano_t", roll=sigue(["bar", .8]))      # el compás se nota, pero manda la respiración
suma("gato_cabeza", y=sigue(["bar", 5, .05])); suma("cola_3", roll=sigue(["sway", 5, .1])); suma("cola_2", roll=sigue(["sway", 1.2]))
m["shapes"] = {"mouth_smile": {"base": .2, "follow": [["section", .25]]}}; m["wind"]["strength"] = {"base": 1.1, "follow": [["energy", .9]]}
m["elements"][0]["amount"] = {"base": 14, "follow": [["energy", 14]]}; m["elements"][-1]["strength"] = {"base": .04, "follow": [["energy", .07], ["bar", .02]]}; m["elements"][-2]["opacity"] = {"base": .3, "follow": [["high", .5]]}
fin = 28.5; m["shapes"]["blink"] = {"keys": [[0, 0], [fin, 0], [fin + .7, 1]]}      # al acabar la canción cierra los ojos
json.dump(m, open("retrato_musica.json", "w"), indent=1, ensure_ascii=False); print("retrato.json retrato_musica.json")
